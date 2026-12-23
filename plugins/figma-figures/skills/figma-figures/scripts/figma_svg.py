#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools[woff]==4.60.1", "pymupdf==1.26.5", "uharfbuzz==0.51.6"]
# ///
"""Turn a Figma frame export into a figure: inline SVG for HTML, or vector PDF for LaTeX.

The frame comes in two parts, so nothing long passes through hand copying:
  shapes  the frame's SVG from download_assets (curl), taken while its labels and math were
          hidden, so it holds every shape exactly and no text;
  labels  each visible TEXT node's own SVG_STRING export with its place, from the export
          script in SKILL.md; short, and checked by len and hash.
Math nodes are named "math[<px>]: <formula>" and are rendered again here with tex2svg.py.

JSON input: {"shapes": "<shapes.svg path>", "frame": {x,y,width,height} (absoluteRenderBounds),
             "labels": [{"x","y","svg"}], "math": [{"x","y","w","h","name"}],
             "len": N, "hash": H, "url": "https://www.figma.com/design/...?node-id=..."}

Usage:
  figma_svg.py export.json --html > figure.svg                 inline SVG, labels in their Figma font
  figma_svg.py export.json --html --inherit-font > figure.svg  labels in the page's font
  figma_svg.py export.json --pdf out.pdf                       vector PDF, fonts embedded (needs Chrome)

Fonts for the PDF are the system's, or the files the nearest .figma file above the current folder
names: "fonts": {"Libertinus Sans": "fonts/LibertinusSans-{style}.woff2"}, {style} being Regular,
Bold, Italic, BoldItalic, Medium or SemiBold. The same key in ~/.config/figma-figures/config.json
names the user's fonts for every project.
"""
import base64
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATH_NAME = re.compile(r"^math\[(\d+(?:\.\d+)?)\]:\s*(.+)$", re.S)
STYLES = ((400, "normal", "Regular"), (500, "normal", "Medium"), (600, "normal", "SemiBold"),
          (700, "normal", "Bold"), (400, "italic", "Italic"), (700, "italic", "BoldItalic"))
# With TeX Gyre installed (every full TeX Live), Times and Arial faces print as the TeX Gyre faces
# a paper's own text uses. Their advance widths are the same, so no label moves.
PDF_FACE = {"Tinos": "TeX Gyre Termes", "Times New Roman": "TeX Gyre Termes",
            "Arimo": "TeX Gyre Heros", "Arial": "TeX Gyre Heros"}


def font_files():
    """Family -> path with {style}: TeX Gyre from TeX, then the user's, then the project's."""
    files = {}
    if shutil.which("kpsewhich"):
        for family, name in (("TeX Gyre Termes", "texgyretermes"), ("TeX Gyre Heros", "texgyreheros")):
            found = subprocess.run(["kpsewhich", f"{name}-regular.otf"], capture_output=True, text=True).stdout.strip()
            if found:
                files[family] = found.replace("-regular.otf", "-{style}.otf")
    here = Path.cwd()
    project = next((f / ".figma" for f in (here, *here.parents) if (f / ".figma").is_file()), None)
    for config in (Path.home() / ".config/figma-figures/config.json", project):
        if config and config.is_file():
            fonts = json.loads(config.read_text(encoding="utf-8")).get("fonts") or {}
            files.update({family: str(config.parent / Path(path).expanduser()) for family, path in fonts.items()})
    return files


def chrome():
    names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge")
    places = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
    found = os.environ.get("CHROME") or next(filter(None, map(shutil.which, names)), None) \
        or next((p for p in places if Path(p).is_file()), None)
    if not found:
        sys.exit("Chrome, Chromium or Edge is needed for --pdf; set CHROME to its program file")
    return found


def figma_hash(text):
    """djb2 over UTF-16 code units, as the export script computes it in Figma."""
    value = 5381
    units = text.encode("utf-16-le")
    for i in range(0, len(units), 2):
        value = (value * 33 + int.from_bytes(units[i:i + 2], "little")) & 0xFFFFFFFF
    return value


def inner(svg):
    svg = svg[svg.index("<svg"):]
    return svg[svg.index(">") + 1: svg.rindex("</svg>")]


def attr(svg, name):
    return float(re.search(rf'\b{name}=["\']([\d.]+)', svg).group(1))


TEXT = re.compile(r"<text\b[^>]*>.*?</text>", re.S)


def label_body(svg, stroke):
    """A label's <text> elements, its stroke drawn as Figma draws it. The export gives a stroke
    as a centred SVG stroke of default width, and a stroke-only <text> with no fill, which SVG
    would fill black. OUTSIDE: twice the width, under the fill. CENTER: the width, over it."""
    body = inner(svg).strip()
    if not stroke:
        return body
    width, align = stroke["w"], stroke["align"]
    under, over = [], []
    for element in TEXT.findall(body):
        if "stroke=" not in element.split(">", 1)[0]:
            over.append(element)
            continue
        head, rest = element.split(">", 1)
        if "fill=" not in head:
            head += ' fill="none"'
        head += f' stroke-width="{width * (2 if align == "OUTSIDE" else 1):g}" stroke-linejoin="round"'
        if align == "OUTSIDE":
            head += ' paint-order="stroke"'
            under.append(head + ">" + rest)
        else:
            over.append(head + ">" + rest)
    return "\n".join(under + over)


def nested(x, y, svg, stroke=None):
    view = re.search(r"viewBox=[\"']([^\"']+)", svg).group(1)
    # A label exported at scale 1 (viewBox "0 0 width height") is only moved, so a <g> places it.
    if [float(v) for v in view.split()] == [0, 0, attr(svg, "width"), attr(svg, "height")]:
        return f'<g transform="translate({x:.3f} {y:.3f})">{label_body(svg, stroke)}</g>\n'
    return (f'<svg x="{x:.3f}" y="{y:.3f}" width="{attr(svg, "width"):.3f}" height="{attr(svg, "height"):.3f}" '
            f'viewBox="{view}" overflow="visible">{label_body(svg, stroke)}</svg>\n')


def masks_to_clips(svg):
    """Figma draws an inside or outside stroke with a mask holding the shape filled white.
    Browsers may print masks as low-resolution images, so each such mask becomes the equivalent clipPath."""
    for mask_id, shape in re.findall(r'<mask id="(stroke[^"]*)" fill="white">\s*(<(?:path|rect|ellipse|circle)\b[^>]*/>)\s*</mask>', svg):
        if "fill=" in shape or "opacity" in shape:
            continue
        svg = re.sub(rf'<mask id="{re.escape(mask_id)}" fill="white">.*?</mask>',
                     f'<clipPath id="{mask_id}">{shape}</clipPath>', svg, count=1, flags=re.S)
        svg = svg.replace(f'mask="url(#{mask_id})"', f'clip-path="url(#{mask_id})"')
    return svg


def math_svg(index, item, ox, oy):
    match = MATH_NAME.match(item["name"])
    if not match:
        sys.exit(f"math node name must read 'math[<px>]: <formula>': {item['name']!r}")
    size, formula = match.groups()
    with tempfile.TemporaryDirectory() as work:
        out = Path(work) / "m.svg"
        run = subprocess.run([sys.executable, str(HERE / "tex2svg.py"), formula, size, str(out)],
                             capture_output=True, text=True)
        if run.returncode != 0:
            sys.exit(f"formula {formula!r}: {run.stderr.strip()}")
        svg = out.read_text(encoding="utf-8")
    body = re.sub(r"<!--.*?-->", "", inner(svg), flags=re.S)
    # Glyph ids repeat between formulas: give each its own prefix.
    body = re.sub(r"id='([^']+)'", rf"id='m{index}-\1'", body)
    body = re.sub(r"href='#([^']+)'", rf"href='#m{index}-\1'", body)
    view = re.search(r"viewBox='([^']+)'", svg).group(1)
    return (f'<svg x="{item["x"] - ox:.3f}" y="{item["y"] - oy:.3f}" width="{item["w"]:.3f}" '
            f'height="{item["h"]:.3f}" viewBox="{view}" fill="#000" '
            f'data-math="{html.escape(formula, quote=True)}">{body}</svg>\n')


def build(data, keep_font):
    labels = "".join(label["svg"] for label in data["labels"])
    if len(labels) != data["len"] or figma_hash(labels) != data["hash"]:
        sys.exit(f"labels differ from the Figma export (len {len(labels)} vs {data['len']}, "
                 f"hash {figma_hash(labels)} vs {data['hash']}): copy them again exactly")
    typed = re.findall(r"<tspan[^>]*>\s*(\$[^$<]+\$)", labels)
    if typed:
        sys.exit(f"formulas still typed as text, run the math pass first: {typed}")
    shapes = Path(data["shapes"]).expanduser().read_text(encoding="utf-8")
    if "<text" in shapes:
        sys.exit("shapes.svg holds text: download it while the labels are hidden")
    width, height = attr(shapes, "width"), attr(shapes, "height")
    # download_assets centres its whole-pixel box on the frame's render bounds.
    frame = data["frame"]
    ox = frame["x"] - (width - frame["width"]) / 2
    oy = frame["y"] - (height - frame["height"]) / 2
    # The canvas colour it paints behind a frame without fill.
    shapes = re.sub(rf'(<svg[^>]*>\s*)<rect width="{width:g}" height="{height:g}" fill="[^"]*"/>\s*', r"\1",
                    shapes, count=1)
    shapes = masks_to_clips(shapes)
    parts = [nested(label["x"] - ox, label["y"] - oy, label["svg"], label.get("stroke")) for label in data["labels"]]
    parts += [math_svg(i, item, ox, oy) for i, item in enumerate(data.get("math", []))]
    svg = shapes.strip()
    svg = svg[: svg.rindex("</svg>")] + "".join(parts) + "</svg>"
    if not keep_font:
        svg = re.sub(r'\sfont-family="[^"]*"', "", svg)
    # Figures inlined in one HTML document share one id space: Figma's clip ids and the glyph ids of
    # formulas repeat between figures, so prefix every id with the frame's node id.
    node = re.search(r"node-id=([\w-]+)", data["url"])
    prefix = f"f{node.group(1) if node else figma_hash(data['url'])}-"
    svg = re.sub(r"""\bid=(["'])""", rf"id=\1{prefix}", svg)
    svg = re.sub(r"url\(#", f"url(#{prefix}", svg)
    svg = re.sub(r"""href=(["'])#""", rf"href=\1#{prefix}", svg)
    return re.sub(r"<svg\b", f'<svg data-figma="{html.escape(data["url"], quote=True)}" '
                  'xmlns:xlink="http://www.w3.org/1999/xlink"', svg, count=1)


def truetype(path):
    """A face's bytes with TrueType outlines. Chrome's PDF printer embeds CFF (PostScript-outline)
    faces as Type 3, which IEEE PDF eXpress rejects."""
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont, newTable
    font = TTFont(path)
    if "CFF " in font:
        glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
        glyf = newTable("glyf")
        glyf.glyphOrder, glyf.glyphs = order, {}
        for name in order:
            pen = TTGlyphPen(glyphs)
            glyphs[name].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
            glyf[name] = pen.glyph()
        font["glyf"], font["loca"] = glyf, newTable("loca")
        maxp = font["maxp"]
        maxp.tableVersion = 0x00010000
        for field in ("maxZones", "maxTwilightPoints", "maxStorage", "maxFunctionDefs", "maxInstructionDefs",
                      "maxStackElements", "maxSizeOfInstructions", "maxComponentElements"):
            setattr(maxp, field, 1 if field == "maxZones" else 0)
        font["head"].glyphDataFormat = 0
        post = font["post"]
        post.formatType, post.extraNames, post.mapping, post.glyphOrder = 2.0, [], {}, order
        del font["CFF "]
        font.sfntVersion = "\x00\x01\x00\x00"
    font.flavor = None
    buffer = io.BytesIO()
    font.save(buffer)
    return buffer.getvalue()


def outline_strokes(svg, faces):
    """Draw each stroked label's stroke as outlines and keep its fill as text: Chrome prints
    stroked text as a Type 3 font, and a second time over its fill. A label whose font file is not
    known stays as it is."""
    import uharfbuzz as hb
    from fontTools.pens.svgPathPen import SVGPathPen

    def redraw(match):
        text = match[0]
        head = text.split(">", 1)[0]
        get = lambda name, default="": (re.search(rf'\s{name}="([^"]*)"', head) or (0, default))[1]
        weight = {"": 400, "normal": 400, "bold": 700}.get(get("font-weight")) or int(get("font-weight"))
        data = faces.get((get("font-family"), weight, get("font-style", "normal")))
        if not get("stroke") or data is None:
            return text
        font = hb.Font(hb.Face(data))
        size = float(get("font-size"))
        scale, spacing = size / font.face.upem, float(get("letter-spacing", "0").removesuffix("em")) * size
        paths = ""
        for x, y, words in re.findall(r'<tspan x="([-\d.]+)" y="([-\d.]+)">([^<]*)</tspan>', text):
            x, y = float(x), float(y)
            run = hb.Buffer()
            run.add_str(html.unescape(words))
            run.guess_segment_properties()
            hb.shape(font, run)
            for info, place in zip(run.glyph_infos, run.glyph_positions):
                pen = SVGPathPen(None)
                font.draw_glyph_with_pen(info.codepoint, pen)
                if pen.getCommands():
                    paths += (f'<path transform="translate({x + place.x_offset * scale:.3f} {y - place.y_offset * scale:.3f}) '
                              f'scale({scale:.6f} {-scale:.6f})" stroke-width="{float(get("stroke-width", "1")) / scale:.2f}" '
                              f'd="{pen.getCommands()}"/>')
                x += place.x_advance * scale + spacing
        stroke = f'<g fill="none" stroke="{get("stroke")}" stroke-opacity="{get("stroke-opacity", "1")}" stroke-linejoin="round">{paths}</g>'
        fill = "" if get("fill") == "none" else re.sub(r'\s(?:stroke[\w-]*|paint-order)="[^"]*"', "", head) + text[len(head):]
        return stroke + fill if get("paint-order") else fill + stroke

    return TEXT.sub(redraw, svg)


def print_pdf(svg, out):
    import pymupdf
    files = font_files()
    svg = re.sub(r'font-family="([^"]+)"', lambda m: 'font-family="{}"'.format(
        PDF_FACE[m[1]] if m[1] not in files and PDF_FACE.get(m[1]) in files else m[1]), svg)
    families = sorted(set(re.findall(r'font-family="([^"]+)"', svg)))
    faces, known = "", {}
    for family in families:
        for weight, slant, style in STYLES if family in files else ():
            file = next((f for f in (files[family].replace("{style}", s) for s in (style, style.lower()))
                         if Path(f).is_file()), None)
            if file:
                known[family, weight, slant] = truetype(file)
                # As a data URI: Chrome loads no fonts from other file:// paths.
                uri = "data:font/ttf;base64," + base64.b64encode(known[family, weight, slant]).decode()
                faces += (f'@font-face {{ font-family: "{family}"; font-weight: {weight}; font-style: {slant}; '
                          f'src: url({uri}); }}\n')
    svg = outline_strokes(svg, known)
    width, height = attr(svg, "width"), attr(svg, "height")
    # A block: inline, the svg sits on the text baseline and a one-line drawing is pushed off the sheet.
    style = (f"@page {{ size: {width}px {height}px; margin: 0 }} html, body {{ margin: 0 }} "
             "svg { display: block } body > svg { break-inside: avoid }")
    with tempfile.TemporaryDirectory() as work:
        page, sheet = Path(work) / "figure.html", Path(work) / "figure.pdf"
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>{faces}{style}</style><body>{svg}</body>',
                        encoding="utf-8")
        run = subprocess.run([chrome(), "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={work}/profile",
                              "--no-pdf-header-footer", f"--print-to-pdf={sheet}", page.as_uri()],
                             capture_output=True, text=True, timeout=120)
        if not sheet.is_file():
            sys.exit(f"Chrome printed nothing:\n{run.stderr.strip()[-800:]}")
        with pymupdf.open(sheet) as pdf:
            # Rounding can push an empty second sheet out; the drawing is on the first.
            pdf.select([0])
            # Chrome rounds the sheet up to a whole number of its own units.
            pdf[0].set_cropbox(pymupdf.Rect(0, 0, width * 0.75, height * 0.75) & pdf[0].mediabox)
            problems = check(pdf, svg, families)
            if problems:
                sys.exit("\n".join(problems))
            pdf.save(out, garbage=3, deflate=True)


def check(pdf, svg, families):
    """What keeps the PDF from being the drawing: parts turned into images, labels in another font."""
    problems = []
    # Images are counted wherever they sit, patterns included, and an image's alpha mask is not an
    # image of its own. The ones the SVG holds (a render, a screenshot) are meant to be there.
    images = [x for x in range(1, pdf.xref_length()) if pdf.xref_get_key(x, "Subtype")[1] == "/Image"]
    masks = {int(pdf.xref_get_key(x, "SMask")[1].split()[0]) for x in images if pdf.xref_get_key(x, "SMask")[0] == "xref"}
    extra = len([x for x in images if x not in masks]) - len(re.findall(r"<image\b", svg))
    if extra > 0:
        problems.append(f"{extra} part(s) of the drawing were printed as images (a mask, blur or shadow); "
                        "remove the effect in Figma")
    plain = lambda name: re.sub(r"[^a-z0-9]", "", name.lower())
    fonts = pdf.get_page_fonts(0)
    embedded = " ".join(plain(font[3]) for font in fonts)
    missing = [family for family in families if plain(family) not in embedded]
    if missing:
        problems.append(f"font not found, so labels would move: {missing}. Install it, or name its files under "
                        '"fonts" in the project\'s .figma file')
    type3 = [font[3] or "unnamed" for font in fonts if font[2] == "Type3"]
    if type3 and not problems:
        print(f"note: embedded as Type 3, which some publishers reject: {type3}; name the font's files under "
              '"fonts" in the .figma file', file=sys.stderr)
    return problems


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[1] == "--html" or len(args) == 3 and args[1:] == ["--html", "--inherit-font"]:
        print(build(json.loads(Path(args[0]).read_text(encoding="utf-8")), keep_font=len(args) == 2))
    elif len(args) == 3 and args[1] == "--pdf":
        print_pdf(build(json.loads(Path(args[0]).read_text(encoding="utf-8")), keep_font=True), args[2])
        print(args[2])
    else:
        sys.exit(__doc__)


main()
