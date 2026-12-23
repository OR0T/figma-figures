# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp==2.3.0", "pillow==11.3.0"]
# ///
"""MCP server for figures drawn in Blender (figma-figures-3d skill).

Every call starts a fresh `blender -b` and ends it: no Blender keeps running, nothing listens on a
port, and nothing is sent anywhere. A figure is always a script file in the project, so the render
can be made again from it; this server never builds a scene from code it is handed.
"""
import io
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from PIL import Image as Picture

HERE = Path(__file__).resolve().parent
BLENDER = (os.environ.get("BLENDER") or shutil.which("blender")
           or "/Applications/Blender.app/Contents/MacOS/Blender")
TIMEOUT = 600
PREVIEW = 1200

server = MCPServer("blender")


def blender(script: Path, args: list[str], blend: Path | None = None) -> subprocess.CompletedProcess:
    """Run one script in a fresh background Blender; `args` come after '--'."""
    # Blender leaves PYTHONPATH alone, so figstyle's folder is put on the path before the script.
    path = f"import sys; sys.path.insert(0, {str(HERE)!r})"
    command = [BLENDER, "-b", "--factory-startup", "--offline-mode", *([str(blend)] if blend else []),
               "--python-exit-code", "1", "--python-expr", path, "--python", str(script), "--", *args]
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT)
    except FileNotFoundError:
        raise ToolError("Blender is not installed, or not on PATH: set BLENDER to its program file")


def tail(text: str, lines: int = 25) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def preview(png: Path) -> Image:
    picture = Picture.open(png)
    picture.thumbnail((PREVIEW, PREVIEW))
    # Transparent parts shown on white, as the figure will be printed.
    sheet = Picture.new("RGB", picture.size, "white")
    sheet.paste(picture, mask=picture.split()[-1] if picture.mode == "RGBA" else None)
    out = io.BytesIO()
    sheet.save(out, format="PNG")
    return Image(data=out.getvalue(), format="png")


@server.tool()
def render(script: str, width_px: int) -> list:
    """Run a figure script and return its render.

    script: path of the figure's .py in the project (fig3d/<name>.py). It imports figstyle and
      ends with figstyle.finish(); the render goes to the same path with .png and the scene to .blend.
    width_px: pixel width of the render: the print width at 600 dpi for a paper
      (252 pt column -> 2100), three times the frame width for a report or slides.
    """
    path = Path(script).expanduser().resolve()
    if path.suffix != ".py" or not path.is_file():
        raise ToolError(f"not a figure script: {path}")
    png = path.with_suffix(".png")
    png.unlink(missing_ok=True)
    done = blender(path, [str(png), str(width_px)])
    if done.returncode != 0 or not png.is_file():
        raise ToolError(f"blender exit {done.returncode}\n{tail(done.stdout + done.stderr, 40)}")
    size = Picture.open(png).size
    return [f"{png} ({size[0]}x{size[1]}), scene {path.with_suffix('.blend')}", preview(png)]


@server.tool()
def inspect(blend: str) -> str:
    """List the objects of a saved figure scene: name, type, material, location, dimensions (m)."""
    path = Path(blend).expanduser().resolve()
    if path.suffix != ".blend" or not path.is_file():
        raise ToolError(f"not a .blend file: {path}")
    with tempfile.NamedTemporaryFile("r", suffix=".json") as out:
        done = blender(HERE / "inspect_scene.py", [out.name], blend=path)
        if done.returncode != 0:
            raise ToolError(f"blender exit {done.returncode}\n{tail(done.stdout + done.stderr, 40)}")
        return json.dumps(json.load(open(out.name)), indent=1)


if __name__ == "__main__":
    server.run()
