"""A small VT parser: bytes in, a screen grid out.

Only the vocabulary the bell terminal writer emits is decoded, plus the alt
screen and cursor sequences a terminal itself is asked for. It exists so a
capture can be turned into an image without a second terminal emulator.
"""
import unicodedata

DEFAULT = None


def width(ch):
    if unicodedata.combining(ch):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    return 1


class Cell:
    __slots__ = ("ch", "fg", "bg", "attrs", "link")

    def __init__(self):
        self.ch = " "
        self.fg = DEFAULT
        self.bg = DEFAULT
        self.attrs = frozenset()
        self.link = ""

    def copy(self):
        c = Cell()
        c.ch = self.ch
        c.fg = self.fg
        c.bg = self.bg
        c.attrs = self.attrs
        c.link = self.link
        return c


class Screen:
    def __init__(self, cols=80, rows=24):
        self.cols = cols
        self.rows = rows
        self.grid = [[Cell() for _ in range(cols)] for _ in range(rows)]
        self.x = 0
        self.y = 0
        self.fg = DEFAULT
        self.bg = DEFAULT
        self.attrs = frozenset()
        self.link = ""
        self.cursor_visible = True
        self.alt = None

    def resize(self, cols, rows):
        grid = [[Cell() for _ in range(cols)] for _ in range(rows)]
        for y in range(min(rows, self.rows)):
            for x in range(min(cols, self.cols)):
                grid[y][x] = self.grid[y][x]
        self.grid = grid
        self.cols = cols
        self.rows = rows
        self.x = min(self.x, cols - 1)
        self.y = min(self.y, rows - 1)

    def put(self, ch):
        w = width(ch)
        if w == 0:
            # combining mark: ride on the cell before the cursor
            x = self.x - 1
            if x >= 0 and self.y < self.rows:
                self.grid[self.y][x].ch += ch
            return
        if self.x + w > self.cols:
            self.x = 0
            self.y += 1
            if self.y >= self.rows:
                self.scroll()
                self.y = self.rows - 1
        cell = self.grid[self.y][self.x]
        cell.ch = ch
        cell.fg = self.fg
        cell.bg = self.bg
        cell.attrs = self.attrs
        cell.link = self.link
        if w == 2:
            cont = self.grid[self.y][self.x + 1]
            cont.ch = ""
            cont.fg = self.fg
            cont.bg = self.bg
            cont.attrs = self.attrs
            cont.link = self.link
        self.x += w

    def scroll(self):
        self.grid.pop(0)
        self.grid.append([Cell() for _ in range(self.cols)])

    def clear(self, mode):
        if mode in (2, 3):
            for row in self.grid:
                for c in row:
                    c.ch = " "
                    c.fg = DEFAULT
                    c.bg = DEFAULT
                    c.attrs = frozenset()
                    c.link = ""
        elif mode == 0:
            for x in range(self.x, self.cols):
                self.grid[self.y][x] = Cell()
            for y in range(self.y + 1, self.rows):
                self.grid[y] = [Cell() for _ in range(self.cols)]
        elif mode == 1:
            for y in range(0, self.y):
                self.grid[y] = [Cell() for _ in range(self.cols)]
            for x in range(0, min(self.x + 1, self.cols)):
                self.grid[self.y][x] = Cell()

    def as_json(self, title=""):
        rows = []
        for y in range(self.rows):
            row = []
            for x in range(self.cols):
                c = self.grid[y][x]
                row.append(
                    {
                        "ch": c.ch,
                        "fg": c.fg,
                        "bg": c.bg,
                        "attrs": sorted(c.attrs),
                        "link": c.link,
                    }
                )
            rows.append(row)
        return {
            "title": title,
            "cols": self.cols,
            "rows": self.rows,
            "cursor": [self.x, self.y, self.cursor_visible],
            "cells": rows,
        }


NAMED = {
    30: (0, 0, 0), 31: (205, 49, 49), 32: (13, 188, 121), 33: (229, 229, 16),
    34: (36, 114, 200), 35: (188, 63, 188), 36: (17, 168, 205), 37: (229, 229, 229),
    90: (102, 102, 102), 91: (241, 76, 76), 92: (35, 209, 139), 93: (245, 245, 67),
    94: (59, 142, 234), 95: (214, 112, 214), 96: (41, 184, 219), 97: (255, 255, 255),
}

PALETTE = [
    (0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0), (0, 0, 128), (128, 0, 128),
    (0, 128, 128), (192, 192, 192), (128, 128, 128), (255, 0, 0), (0, 255, 0),
    (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255),
] + [((n - 16) // 36 * 51, (n - 16) // 6 % 6 * 51, (n - 16) % 6 * 51) for n in range(16, 232)] + [
    (8 + (n - 232) * 10, 8 + (n - 232) * 10, 8 + (n - 232) * 10) for n in range(232, 256)
]


class Parser:
    def __init__(self, cols=80, rows=24):
        self.screen = Screen(cols, rows)
        self.buf = ""

    def feed(self, data):
        if isinstance(data, bytes):
            self.buf += data.decode("utf-8", "replace")
        else:
            self.buf += data
        i = 0
        s = self.buf
        n = len(s)
        while i < n:
            ch = s[i]
            if ch == "\x1b":
                j = i + 1
                if j >= n:
                    break
                if s[j] == "[":
                    k = j + 1
                    while k < n and not ("\x40" <= s[k] <= "\x7e"):
                        k += 1
                    if k >= n:
                        break
                    self.csi(s[j + 1:k], s[k])
                    i = k + 1
                    continue
                if s[j] == "]":
                    k = j + 1
                    while k < n:
                        if s[k] == "\x07":
                            break
                        if s[k] == "\x1b" and k + 1 < n and s[k + 1] == "\\":
                            break
                        k += 1
                    if k >= n:
                        break
                    body = s[j + 1:k]
                    if s[k] == "\x1b":
                        i = k + 2
                    else:
                        i = k + 1
                    self.osc(body)
                    continue
                if s[j] == "7":
                    self.saved = (self.screen.x, self.screen.y)
                    i = j + 1
                    continue
                if s[j] == "8":
                    if hasattr(self, "saved"):
                        self.screen.x, self.screen.y = self.saved
                    i = j + 1
                    continue
                if s[j] in "()*+":
                    i = j + 2
                    continue
                i = j + 1
                continue
            if ch == "\r":
                self.screen.x = 0
                i += 1
                continue
            if ch == "\n":
                self.screen.y += 1
                if self.screen.y >= self.screen.rows:
                    self.screen.scroll()
                    self.screen.y = self.screen.rows - 1
                i += 1
                continue
            if ch == "\b":
                self.screen.x = max(0, self.screen.x - 1)
                i += 1
                continue
            if ch == "\x07":
                i += 1
                continue
            if ch < " ":
                i += 1
                continue
            self.screen.put(ch)
            i += 1
        self.buf = s[i:]

    def osc(self, body):
        if body.startswith("8;"):
            parts = body.split(";", 2)
            self.screen.link = parts[2] if len(parts) > 2 else ""
        elif body.startswith("8;;"):
            self.screen.link = ""

    def csi(self, params, final):
        sc = self.screen
        clean = params.lstrip("?<>!")
        private = params[: len(params) - len(clean)]
        raw = [p for p in clean.split(";")] if clean else []
        nums = []
        for p in raw:
            if p == "":
                nums.append(0)
            else:
                try:
                    nums.append(int(p.split(":")[0]))
                except ValueError:
                    nums.append(0)
        first = nums[0] if nums else 0

        if private == "?":
            if final in "hl":
                for n in nums:
                    if n == 25:
                        sc.cursor_visible = final == "h"
                    elif n == 1049:
                        if final == "h":
                            if sc.alt is None:
                                sc.alt = sc.grid
                                sc.grid = [[Cell() for _ in range(sc.cols)] for _ in range(sc.rows)]
                                sc.x = sc.y = 0
                        else:
                            if sc.alt is not None:
                                sc.grid = sc.alt
                                sc.alt = None
            return
        if final in "Hf":
            row = (nums[0] if len(nums) > 0 and nums[0] else 1)
            col = (nums[1] if len(nums) > 1 and nums[1] else 1)
            sc.y = max(0, min(sc.rows - 1, row - 1))
            sc.x = max(0, min(sc.cols - 1, col - 1))
            return
        if final == "A":
            sc.y = max(0, sc.y - (first or 1))
            return
        if final == "B":
            sc.y = min(sc.rows - 1, sc.y + (first or 1))
            return
        if final == "C":
            sc.x = min(sc.cols - 1, sc.x + (first or 1))
            return
        if final == "D":
            sc.x = max(0, sc.x - (first or 1))
            return
        if final == "G":
            sc.x = max(0, min(sc.cols - 1, (first or 1) - 1))
            return
        if final == "J":
            sc.clear(first)
            return
        if final == "K":
            if first == 0:
                for x in range(sc.x, sc.cols):
                    sc.grid[sc.y][x] = Cell()
            elif first == 2:
                sc.grid[sc.y] = [Cell() for _ in range(sc.cols)]
            return
        if final == "m":
            self.sgr(nums)
            return
        if final in "hl":
            return
        # anything else (modes, scroll regions, save/restore) is not modelled

    def sgr(self, nums):
        sc = self.screen
        attrs = set(sc.attrs)
        i = 0
        while i < len(nums):
            n = nums[i]
            if n == 0:
                sc.fg = DEFAULT
                sc.bg = DEFAULT
                attrs = set()
            elif n == 1:
                attrs.add("bold")
            elif n == 2:
                attrs.add("dim")
            elif n == 3:
                attrs.add("italic")
            elif n == 4:
                attrs.add("underline")
            elif n == 7:
                attrs.add("reverse")
            elif n == 22:
                attrs.discard("bold")
                attrs.discard("dim")
            elif n == 23:
                attrs.discard("italic")
            elif n == 24:
                attrs.discard("underline")
            elif n == 27:
                attrs.discard("reverse")
            elif 30 <= n <= 37:
                sc.fg = NAMED[n]
            elif n == 39:
                sc.fg = DEFAULT
            elif 40 <= n <= 47:
                sc.bg = NAMED[n - 10]
            elif n == 49:
                sc.bg = DEFAULT
            elif 90 <= n <= 97:
                sc.fg = NAMED[n]
            elif n == 38 or n == 48:
                target = "fg" if n == 38 else "bg"
                if i + 1 < len(nums) and nums[i + 1] == 2:
                    rgb = tuple(nums[i + 2:i + 5])
                    setattr(sc, target, rgb if len(rgb) == 3 else DEFAULT)
                    i += 4
                elif i + 1 < len(nums) and nums[i + 1] == 5:
                    idx = nums[i + 2] if i + 2 < len(nums) else 0
                    setattr(sc, target, PALETTE[idx] if 0 <= idx < 256 else DEFAULT)
                    i += 2
            i += 1
        sc.attrs = frozenset(attrs)
