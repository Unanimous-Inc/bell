"""Turn captured frames into one HTML page, so a screenshot is a frame the
program actually drew.

    python3 tools/frames.py /tmp/frames.json -o /tmp/frames.html
"""
import argparse
import json


def colour(value):
    if value is None:
        return None
    r, g, b = value
    return "#%02x%02x%02x" % (r, g, b)


def cell_html(cell):
    ch = cell["ch"]
    if ch == "":
        return ""
    ch = ch.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if ch == " ":
        style = []
        if cell["bg"]:
            style.append("background:%s" % colour(cell["bg"]))
        return '<span style="%s"> </span>' % ";".join(style) if style else " "
    style = []
    if cell["fg"]:
        style.append("color:%s" % colour(cell["fg"]))
    if cell["bg"]:
        style.append("background:%s" % colour(cell["bg"]))
    attrs = cell["attrs"]
    if "bold" in attrs:
        style.append("font-weight:700")
    if "dim" in attrs:
        style.append("opacity:.65")
    if "italic" in attrs:
        style.append("font-style:italic")
    if "underline" in attrs:
        style.append("text-decoration:underline")
    if "reverse" in attrs:
        style.append("filter:invert(1)")
    return '<span style="%s">%s</span>' % (";".join(style), ch)


def frame_html(frame):
    rows = []
    for row in frame["cells"]:
        rows.append("".join(cell_html(c) for c in row))
    body = "\n".join(rows)
    return (
        '<section class="frame">'
        '<h2>%s</h2>'
        '<pre>%s</pre>'
        "</section>" % (frame["title"], body)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("-o", "--out", default="frames.html")
    ap.add_argument("--title", default="bell")
    args = ap.parse_args()
    data = json.load(open(args.frames))
    frames = data["steps"]
    html = """<!doctype html>
<meta charset="utf-8">
<title>%(title)s</title>
<style>
  :root { color-scheme: dark; }
  body { background:#0d1117; color:#c9d1d9; font-family:"DejaVu Sans Mono", ui-monospace, monospace; margin:0; padding:24px; }
  h1 { font:600 18px/1.3 ui-sans-serif, system-ui; margin:0 0 18px; color:#e6edf3; }
  h2 { font:500 12px/1.3 ui-sans-serif, system-ui; letter-spacing:.08em; text-transform:uppercase; color:#7d8590; margin:0 0 8px; }
  .frame { margin:0 0 22px; }
  pre { margin:0; padding:14px 16px; background:#000; border:1px solid #30363d; border-radius:8px;
        font-size:14px; line-height:1.25; white-space:pre; overflow:auto; }
</style>
<h1>%(title)s</h1>
%(frames)s
""" % {"title": args.title, "frames": "\n".join(frame_html(f) for f in frames)}
    open(args.out, "w").write(html)
    print("wrote %s (%d frames)" % (args.out, len(frames)))


if __name__ == "__main__":
    main()
