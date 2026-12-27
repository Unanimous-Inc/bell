# bell

A terminal user interface for [Tandem](https://github.com/Unanimous-Inc/tandem):
cells, a diffing writer, keyboard and pointer events, a constraint layout, a set
of widgets, a focus ring, and a loop that draws when something changed.

A bicycle bell, because the bikes are tandem.

**Docs status:** documents bell against Tandem 4.13.0, checked at `9ccd452`.

```tandem
import { App, rgb, ATTR_BOLD } from "bell/src/main.tdm";

const app = new App();

app.onFrame = (a: App): void => {
  a.screen.buf.set(1, 1, "hello from bell", rgb(120, 200, 255), -1, ATTR_BOLD);
};

app.onKey = (a: App, event: any): boolean => {
  if (event.name === "q") { a.quit(); return true; }
  return false;
};

app.run();
```

bell is written in Tandem and depends on no C library: raw mode and the
alternate screen come from the language's own `tui` host object, and every
escape sequence above that — cursor addressing, colour, mouse reporting,
bracketed paste, focus, the Kitty keyboard protocol — is written by this
package. Nothing is linked, nothing is vendored, and nothing is negotiated
through a native dependency.

## What a frame is

A frame is a grid of cells. Each cell holds one code point (with any combining
marks riding on it), a foreground colour, a background colour, an attribute
set and an optional hyperlink. A wide glyph owns two cells; the second is a
continuation that never draws.

`Screen.render()` compares that grid against the frame the terminal already has
and writes only what changed: one cursor move per run of changed cells, then the
cells. A frame that changed nothing is the empty string — an idle program is
silent, not a repaint every 16 ms.

```tandem
// A one-cell change is one cursor move and one character.
screen.buf.set(0, 0, "jello");   // was "hello"
const bytes = screen.render();   // "\x1b[1;1H\x1b[0mj\x1b[?25l"
```

## Events

A program gets one kind of thing from the loop: an `Event`. Keys carry their
modifiers and their name; text is its own event, so a field that wants typing
never has to know that `a` is also a key code; the pointer arrives with the cell
it is over, the button that caused it, and whether it moved; a bracketed paste is
one event however many reads it took; a resize and a focus change are events
too.

```tandem
app.onKey = (a: App, event: Event): boolean => {
  if (event.kind === EventKind.Text) { field.type(event.text); return true; }
  if (event.name === "up" && event.ctrl) { page(-1); return true; }
  return false;
};

app.onMouse = (a: App, event: Event): boolean => {
  if (event.action === "wheel") { scroll(event.wheel); return true; }
  return false;
};
```

The Kitty keyboard protocol is used when the terminal answers for it, which is
how `ctrl-up`, `shift-enter` and a key's release become visible at all; on a
terminal without it, `alt-x` still arrives, as the escape byte the terminal
sends. Sequences a program has no meaning for — a device-attribute answer, a
mode report — are dropped rather than reported as keys.

## Layout

A program names what it wants in the units a person thinks in, and the library
resolves it against the terminal:

```tandem
const column = new Stack(Axis.Column);
column.add(header, fixed(1));      // exactly one row
column.add(body, flex());          // whatever is left
column.add(footer, fixed(1));
column.layout(new Rect(0, 0, app.cols, app.rows));
column.render(app.screen.buf);
```

`fixed(2)`, `flex(weight)` and `fit()` (the size a widget measured for itself)
are the whole vocabulary, plus `gap`, `margin`, `padding` and alignment
(`Start`, `Center`, `End`, `Stretch`). The parts always add up to the whole:
space that does not divide evenly goes to the earlier parts, and a terminal too
small for the layout produces zeroed rectangles rather than negative ones.

## Widgets

```tandem
const list = new ListView(["alpha.txt", "beta.txt", "gamma.log"]);
const name = new InputField("", "type a name");
const table = new Table(["name", "size", "kind"], rows);   // sorting is your callback
const tabs = new Tabs(["Files", "Logs", "Settings"]);
const log = new LogPane();                                  // follows the newest line
```

`ListView` (selection and scroll that stay together), `InputField` (cursor,
selection, editing keys, paste, masking), `TextArea` (many lines, soft wrap, a
cursor that walks the visual rows a long paragraph was wrapped into), `Table`
(columns, a header, sorting hooks), `Tabs`, `Spinner`, `ProgressBar`, `LogPane`,
`Modal`, `Confirm`, `Toast`, on top of `Text`, `Panel`, `Stack`, `Spacer` and
`Divider`. A `Theme` sets every widget's colours at once.

Wrapping a widget that scrolls in a `Scroll` gives it the shared scroll model:
`contentRows` says how much there is, the viewport keeps the offset inside
`0 .. contentRows - rows`, draws the scrollbar in one column of its own and
moves on the wheel, the arrows, the page keys and home/end. a `ListView`, `Table` or
`TextArea` placed inside it says how many rows it has and where it is drawing
from (`contentRows`, `scrollOffset`), so the viewport needs no wiring:

```tandem
const scroll = new Scroll(table);   // reads the table's rows, draws its bar
scroll.onScroll = (at: number): void => { table.offset = at; };   // optional
```

A widget that is not one of those still scrolls: give the viewport its
`contentRows` and hand it the offset in `onScroll`.

## Examples

Eight example programs, each built and run the way a person would:

```sh
tandem build examples/cells/main.tdm        -o /tmp/cells  && /tmp/cells
tandem build examples/events/main.tdm       -o /tmp/events && /tmp/events
tandem build examples/file-browser/main.tdm -o /tmp/files  && /tmp/files
tandem build examples/form/main.tdm         -o /tmp/form   && /tmp/form
tandem build examples/frametime/main.tdm    -o /tmp/time   && /tmp/time
tandem build examples/gallery/main.tdm      -o /tmp/gallery && /tmp/gallery
tandem build examples/layout/main.tdm       -o /tmp/layout && /tmp/layout
tandem build examples/live-table/main.tdm   -o /tmp/table  && /tmp/table
```

- **cells**: the smallest thing bell draws. A frame of cells, a box and a
  counter that only repaints when the counter changes. Space asks for a frame,
  `r` repaints everything.

- **events**: every kind of event bell reports as it arrives: a key with its
  modifiers, the character that is text, a pointer press and drag, a paste,
  focus and a resize.

- **file-browser** — a directory in a `ListView` beside a panel that previews
  the selection: type, size, path, the first lines of a text file or the head of
  a directory. `/` opens a filter field, return descends, backspace goes up, and
  the key that has a meaning for the whole program is claimed before the
  focused widget sees it.

- **form**: three `InputField`s (name, email, note), a `Tabs` row for the
  role and a notification switch, with validation on submit: a bad address
  keeps the form open, marks the field and shows the reason, and a good one
  fills the panel that says what would be sent. Tab and shift-tab walk the
  ring, space toggles, return submits.

- **frametime** — a progress bar animated at a fixed rate with a settled frame
  budget, measuring every frame from before the layout to after the write. It
  prints the frame count, the mean, the p95 and the worst frame when you press
  `q`; `docs/frame-timings.md` records what it measured on a real terminal.

- **gallery**: every widget on one screen: tabs, a list, a table-free pane of
  fields, a progress bar, a spinner, a log, a modal, a confirm and a toast.

- **layout**: a screen made of constraints rather than arithmetic. Two rows of
  chrome, a sidebar that is fixed while there is room for it, and a pane that
  takes what is left.

- **live-table**: a table of four services whose latency and error rate move
  every 400 ms while a spinner turns and a `ProgressBar` shows the window. A
  timer that asks for a frame, sorting the program owns, a paused feed, no
  redraw at all when nothing changed.

The captures in `docs/frames/` come from `tools/ptyrun.py` driving the built
binaries in a pty, so each frame is what the program actually drew.

## Focus

Focus is a ring over the focusable widgets in the order a screen declares them:
tab forward, shift-tab back, both wrapping. A modal brings its own ring and
takes every event while it is open, so the screen behind it keeps drawing and
cannot be typed into. An application's own shortcuts are asked before the
focused widget, so `q` still quits while a field has the focus.

## Colour

Colours are 24-bit, and they degrade instead of failing. A terminal that
announces `COLORTERM=truecolor` gets `38;2;r;g;b`; one that only has 256 colours
gets the nearest of those; one with sixteen gets the nearest of those; and a
program run with `NO_COLOR`, or with `TERM=dumb`, gets attributes and no colour
at all. Nothing throws when the terminal is smaller than the colour.

## Status

Built in units, each one a pull request. This table is the record of what has
landed.

| Unit | What it adds | State |
|---|---|---|
| 1 | package skeleton, cell buffer, diffing writer, colour degradation, terminal modes, the loop | landed |
| 2 | input: keys and modifiers, Kitty keyboard protocol, text, mouse, wheel, paste, resize, focus | landed |
| 3 | layout: rows, columns, padding, margins, alignment, fixed and flexible sizing | landed |
| 4 | widgets, focus ring and modal traps, timers, frame budget, shutdown | landed |
| 5 | the example applications, their captures, frame timings, `docs/api.md` | landed |

## Use it

bell is a Tandem package: a directory with a `package.tdm` in it.

```
name  = "bell"
entry = "src/main.tdm"
deps  = []
```

A program that uses it names the package beside its own and imports from the
entry module:

```
name  = "myapp"
entry = "main.tdm"
deps  = ["../bell"]
```

```tandem
import { App, Buffer, Rect, rgb, ansi } from "../bell/src/main.tdm";
```

Build and run it with the compiler:

```sh
tandem run examples/cells/main.tdm         # or: tandem build examples/cells/main.tdm -o cells
```

`q` or `ctrl-c` leaves.

## Requirements

- Tandem 4.12 or newer, built from
  [Unanimous-Inc/tandem](https://github.com/Unanimous-Inc/tandem): `tui` is the
  host object bell draws into. `TANDEM=/path/to/bin/tandem` tells the test
  runner which compiler to use.
- A terminal. Without one, `Terminal.start()` answers `false`, every write is a
  no-op, and the application still renders into its buffer — which is how the
  cases run.

## Tests

```sh
./tests/run.sh              # every case
./tests/run.sh 0002         # the cases whose name starts with 0002
TANDEM=../tandem/bin/tandem ./tests/run.sh
```

One `.tdm` file per case in `tests/cases/`, each asserting its own behaviour
against the buffer and the bytes, never against a terminal.

## Capturing frames

`tools/ptyrun.py` runs a built binary in a pty of a fixed size, types at it on a
timeline, and writes the screen it showed at each step as JSON; `tools/frames.py`
turns those snapshots into an HTML page of frames. This is how the examples'
screenshots in `docs/` are made, so a frame in the documentation is a frame the
program actually drew.

```sh
tandem build examples/cells/main.tdm -o /tmp/cells
python3 tools/ptyrun.py --cols 100 --rows 30 --out /tmp/frames.json \
    --step '400:' --label start --step '300:q' -- /tmp/cells
python3 tools/frames.py /tmp/frames.json -o /tmp/frames.html
python3 tools/render_png.py /tmp/frames.json --out-dir docs/frames --prefix cells
```

## Design notes

- **The escape sequences are the library.** The language gives a program raw
  mode and the alternate screen; the grid, the diff, the colour and the modes
  are Tandem source. A per-platform, version-locked native library is the thing
  this package exists not to be.
- **A frame is a still picture.** Widgets draw their whole rectangle every
  frame; state between frames belongs to the widget, not to the terminal. That
  is what makes a diff, a resize and a headless render the same code path.
- **Request a frame, do not ask for a repaint.** A widget that changed calls
  `requestFrame()`; the loop decides when that frame happens, inside its budget.
- **Degrade, never refuse.** Colour, hyperlinks, mouse, paste, focus and the
  Kitty protocol are all capabilities the terminal either has or does not, and
  every one of them has an answer for "does not".

## Licence

MIT, Unanimous Inc. See [LICENSE](LICENSE).
