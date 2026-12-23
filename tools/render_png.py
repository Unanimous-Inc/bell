"""Render captured frames to PNG, with ffmpeg doing the glyphs.

    python3 tools/render_png.py /tmp/frames.json --out-dir /tmp/shots --prefix cells

One image per frame. A frame is drawn as background boxes (one per run of cells
that share a background) and text runs (one per run that shares a foreground),
so the picture is the grid the program drew and not a re-typed approximation of
it.
"""
import argparse
import json
import os
import subprocess
import tempfile

FONT = "/usr/share/fonts/TTF/DejaVuSansMono.ttf"
FONT_BOLD = "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf"
FONT_SIZE = 16
ADVANCE = 9.633  # DejaVu Sans Mono at 16px: 1233/2048 * 16
CELL_H = 20
PAD_X = 12
PAD_Y = 10


def hexcol(rgb, fallback="0x000000"):
    if not rgb:
        return fallback
    return "0x%02x%02x%02x" % tuple(rgb)


def fg_of(cell):
    fg = cell["fg"]
    bg = cell["bg"]
    if "reverse" in cell["attrs"]:
        return hexcol(bg, "0x000000"), hexcol(fg, "0xd0d0d0")
    return hexcol(fg, "0xd8dee9"), hexcol(bg)


def runs(row, key):
    """Contiguous runs of cells whose `key` agrees, with the text they spell."""
    out = []
    start = None
    value = None
    text = ""
    for x, cell in enumerate(row):
        v = key(cell)
        if v != value or start is None:
            if start is not None:
                out.append((start, x, value, text))
            start = x
            value = v
            text = ""
        if cell["ch"] != "":
            text += cell["ch"]
    if start is not None:
        out.append((start, len(row), value, text))
    return out


def escape(value):
    return value.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace("%", "\\%")


def frame_filters(frame, width, height, tmpdir):
    filters = []
    rows = frame["cells"]
    for y, row in enumerate(rows):
        py = PAD_Y + y * CELL_H
        for start, end, bg, _text in runs(row, lambda c: c["bg"]):
            if bg is None:
                continue
            filters.append(
                "drawbox=x=%d:y=%d:w=%d:h=%d:color=%s:t=fill"
                % (PAD_X + int(round(start * ADVANCE)), py, int(round((end - start) * ADVANCE)) + 1, CELL_H, hexcol(bg))
            )
        for start, end, _, text in runs(row, lambda c: (c["fg"], c["bg"], tuple(c["attrs"]))):
            if not text.strip():
                continue
            fg, _bg = fg_of(row[start])
            shifted = "".join(c["ch"] for c in row[start:end])
            # drawtext trims a text file's leading whitespace, so the indent is
            # carried by the x offset instead of by the text.
            indent = len(shifted) - len(shifted.lstrip(" "))
            shown = shifted[indent:]
            trailing = len(shown) - len(shown.rstrip(" "))
            body = shown[:len(shown) - trailing] if trailing else shown
            path = os.path.join(tmpdir, "r%d_%d.txt" % (y, start))
            with open(path, "w") as f:
                f.write(body)
            filters.append(
                "drawtext=fontfile=%s:textfile=%s:fontcolor=%s:fontsize=%d:x=%d:y=%d:expansion=none"
                % (FONT, escape(path), fg, FONT_SIZE, PAD_X + int(round((start + indent) * ADVANCE)), py + 2)
            )
    return filters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("--out-dir", default="shots")
    ap.add_argument("--prefix", default="frame")
    ap.add_argument("--only", default="", help="render only frames whose title matches")
    args = ap.parse_args()
    data = json.load(open(args.frames))
    cols = data["cols"]
    rows = data["rows"]
    width = PAD_X * 2 + int(round(cols * ADVANCE))
    height = PAD_Y * 2 + rows * CELL_H
    os.makedirs(args.out_dir, exist_ok=True)
    written = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for index, frame in enumerate(data["steps"]):
            if args.only and args.only not in frame["title"]:
                continue
            name = "%s-%d.png" % (args.prefix, index)
            path = os.path.join(args.out_dir, name)
            filters = frame_filters(frame, width, height, tmpdir)
            chain = ",".join(filters) if filters else "null"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=0x000000:s=%dx%d:d=1" % (width, height),
                "-vf", chain, "-frames:v", "1", path,
            ], check=True)
            written.append(path)
    print("wrote %d images: %s" % (len(written), " ".join(written)))
    return written


if __name__ == "__main__":
    main()
