# bell

A terminal user interface for [Tandem](https://github.com/Unanimous-Inc/tandem):
a declarative tree of elements and components on top of a cell grid, a diffing
writer, keyboard and pointer events, a constraint layout, a set of widgets, a
focus ring, and a loop that draws when something changed.

A bicycle bell, because the bikes are tandem.

**Docs status:** documents bell against Tandem 4.13, checked at this branch.

```tandem
import { createApp, Element, Box, Column, Label, Button, useState } from "bell";

fn App(): Element {
  const [count, setCount] = useState(0);
  return Box({ title: "bell", padding: 1 }, [
    Label({ text: "hello from bell", bold: true }),
    Button({ text: "+1", onClick: () => setCount(count + 1) }),
    Label({ text: "count: " + String(count) }),
  ]);
}

createApp(App, { mouse: true }).run();
```

A program is a function that returns what the frame should look like. State is
a hook, an event is a prop, a list is an array with keys, and the library
compares the tree with the last one and updates only the widgets that changed.
Under that, the low-level `App`, `Screen`, `Buffer`, layout and widget classes
are still there and unchanged — see [Underneath](#underneath).

bell is written in Tandem and depends on no C library: raw mode and the
alternate screen come from the language's own `tui` host object, and every
escape sequence above that — cursor addressing, colour, mouse reporting,
bracketed paste, focus, the Kitty keyboard protocol — is written by this
package. Nothing is linked, nothing is vendored, and nothing is negotiated
through a native dependency.

## Components and elements

There is no JSX in Tandem, so an element is a function call: props are an
object literal and children are an array (or a single element). Element
functions return data; the runtime turns them into widgets.

| Element | What it is |
|---|---|
| `Box`, `Row`, `Column`, `Gap`, `Rule` | A framed box, a horizontal row, a vertical column, empty space and a horizontal rule. |
| `Label` | Wrapped or clipped text with colour and attribute props. |
| `Button` | A focusable button; return, space or a click calls `onClick`. |
| `TextField`, `Editor` | A single-line field and a multi-line editor, controlled through `value` and `onChange`. |
| `List`, `Grid`, `TabStrip` | Selectable list, table columns and rows, tabs. |
| `Progress`, `Loader`, `Log`, `ScrollView` | A progress bar, a spinner frame, a scrolling log and a viewport. |
| `LogView` | A pager over lines: follow-tail, search with match highlight and next/previous jump, and a wrap toggle. |
| `DiffView` | A unified diff of two line lists: added/removed/context styling, inline changed spans, hunk headers with counts. |
| `MarkdownView` | A markdown document rendered to rows: headings, wrapped paragraphs, lists, code blocks, quotes, inline spans and rules. |
| `TreeView` | Expandable nodes with indent guides, lazy children, keyboard expand/collapse and a selected-row highlight. |
| `ComboBox` | An input with an inline filtered list: type-to-filter with match highlighting, arrow/Enter/Escape keys, a pick hint, a no-match row and `onPick`. |
| `HelpOverlay` | A modal key-binding panel grouped by context with aligned key and description columns, opened by `?` or a callback, scrolled through the windowing, closed by Escape and swallowing its keys. |
| `Dialog` | A modal on the app's modal stack, opened by `open`. |
| `Use` | The escape hatch: place a low-level `Widget` in a declarative tree. |

Sizing follows the low-level layout: on a child of `Row`, `Column` or `Box`,
`grow: true` (or `grow: 2`) becomes `flex`, `size: 3` becomes `fixed`, and
nothing means `fit`. `fg`, `bg`, `bold`, `dim`, `italic`, `underline`,
`reverse` and `strike` override the theme's style; `padding`, `gap`, `title`,
`border`, `align` and `wrap` are props on the element that owns them. A
`theme` option to `createApp` sets the theme for the whole tree.

```tandem
Box({ title: "files", padding: 1, grow: true }, [
  Row({ gap: 1 }, [
    Label({ text: "name", bold: true, grow: true }),
    Label({ text: "size", bold: true, size: 8 }),
  ]),
  Rule({ label: "recent" }),
  Column({ gap: 0, grow: true }, files.map(file =>
    Label({ key: file, text: file })
  )),
]);
```

A component is a function from props to an element. A child component is
wrapped in `component` so the runtime gives it its own hook frame:

```tandem
import { createApp, Element, Row, Column, Label, Button, useState, component } from "bell";

fn CounterBody(props: any): Element {
  const [n, setN] = useState(props.start);
  return Row({ gap: 1 }, [
    Button({ text: "-", onClick: () => setN(n - 1) }),
    Label({ text: String(n) }),
    Button({ text: "+", onClick: () => setN(n + 1) }),
  ]);
}
const Counter = component(CounterBody);

fn App(): Element {
  return Column({ gap: 1 }, [Counter({ start: 10 })]);
}

createApp(App).run();
```

Hooks are `useState`, `useEffect`, `useMemo`, `useRef` and `useApp`; they are
called at the top level of a component body, in the same order every render.
Calling a state setter re-renders the tree; `useEffect` runs after the commit,
runs again when its deps change and cleans up before the next run and on
unmount. `docs/declarative.md` is the full design note, including the keys and
reconciliation rules.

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

The declarative layer does not add a second buffer: a re-render updates the
widgets that changed, and the frame still goes through this diff.

## Events as props

Handlers are props on the element that owns the behaviour:

```tandem
Column({}, [
  Button({ text: "save", onClick: () => save() }),
  TextField({ value: name, onChange: (value: string) => setName(value) }),
]);
```

`onClick` is a left press inside the element's rectangle; the deepest element
with a handler under the pointer wins. `onKey` receives keys and text that no
focused widget consumed, bubbling from the focused element to its ancestors.
`onChange`, `onSubmit`, `onSelect`, `onActivate`, `onSort`, `onScroll` and
`onClose` are the widgets' own callbacks, lifted to props. A simple quit
handler uses `useApp()`:

```tandem
import { createApp, Element, Box, Label, Button, Event, EventKind, useApp } from "bell";

fn App(): Element {
  const app = useApp();
  return Box({ title: "keys", onKey: (event: Event): boolean => {
    if (event.kind === EventKind.Key && event.name === "q") { app.quit(); return true; }
    return false;
  } }, [
    Label({ text: "q quits · tab walks the focus ring" }),
    Button({ text: "ok", onClick: () => app.quit() }),
  ]);
}

createApp(App).run();
```

Typing into a `TextField` still goes to the focused widget first, so a `q` in a
field is a `q`; what the widget does not consume reaches the `onKey` props.
`tab` and `shift-tab` walk the focus ring the runtime rebuilds from the tree
after every commit. The low-level `Event` still carries the same fields:
`name`, `text`, `ctrl`, `alt`, `shift`, `repeat`, `release`; `x`, `y`,
`button`, `action`, `wheel`; `cols`, `rows`; `focused`; `raw`.

The Kitty keyboard protocol is used when the terminal answers for it, which is
how `ctrl-up`, `shift-enter` and a key's release become visible at all; on a
terminal without it, `alt-x` still arrives, as the escape byte the terminal
sends. Sequences a program has no meaning for — a device-attribute answer, a
mode report — are dropped rather than reported as keys.

## Lists, keys and the diff

Every re-render produces a fresh element tree. The runtime keeps an instance
tree beside it and matches the new tree against the old: the same host tag or
component function at the same place — by `key` when there is one, by position
otherwise — reuses the old node and its widget. A widget is never reconstructed
just because its props changed, so an `InputField` keeps its cursor, a `List`
keeps its offset, and a `Grid` keeps its scroll position.

```tandem
Column({ gap: 1 }, files.map(file =>
  Label({ key: file, text: file, bold: file === selected })
));
```

Reordering or splicing a keyed list moves and drops nodes without recreating
the ones that stayed; an unmounted component's effect cleanups run. Then
`Screen.render()` writes only the cells that differ. `statsOf(app)` reports the
instance-side counts (`created`, `updated`, `reused`, `removed`, `renders`,
`effects`) for a program that wants to see its churn.

## Layout

A program names what it wants in the units a person thinks in, and the library
resolves it against the terminal. Declaratively that is `grow` and `size` on a
parent's children; the low-level sizes are still `fixed(2)`, `flex(weight)` and
`fit()`:

```tandem
Column({ gap: 1, padding: 1 }, [
  Label({ text: "header", size: 1 }),
  Box({ title: "body", grow: true }, [Label({ text: "whatever is left" })]),
  Label({ text: "footer", size: 1 }),
]);
```

`gap`, `padding`, `margin` and alignment (`Align.Start`, `Center`, `End`,
`Stretch`) are props too. The parts always add up to the whole: space that does
not divide evenly goes to the earlier parts, and a terminal too small for the
layout produces zeroed rectangles rather than negative ones.

## Widgets underneath

The declarative elements are thin wrappers over the low-level widgets, which
remain public and can be mixed in through `Use({ widget })`:

```tandem
const list = new ListView(["alpha.txt", "beta.txt", "gamma.log"]);
const name = new InputField("", "type a name");
const table = new Table(["name", "size", "kind"], rows);
const scroll = new Scroll(table);
```

`ListView`, `InputField`, `TextArea`, `Table`, `Tabs`, `Spinner`,
`ProgressBar`, `LogPane`, `Scroll`, `Modal`, `Confirm`, `Toast`, `Text`,
`Panel`, `Stack`, `Spacer`, `Divider`, `Scroll` and `Theme` are the same
classes they were. A `Theme` sets every widget's colours at once; a modal can
still be opened directly with `app.openModal()`, and `app.toast()` is the quick
way to show a message.

## Underneath

The imperative layer is not hidden. `new App()` gives the loop directly:
`app.onFrame` draws into `app.screen.buf`, `app.onKey` answers events,
`app.setTimeout` / `app.setInterval` own timers, and `app.root` accepts a
widget tree you laid out yourself. A declarative program can use all of it:
`createApp` returns the same `App`, `useApp()` hands it to a component, and
`Use` drops a widget you built by hand into the tree.

```tandem
import { App, Event, rgb, ATTR_BOLD } from "bell";

const app = new App();
app.onFrame = (a: App): void => {
  a.screen.buf.set(1, 1, "hello from bell", rgb(120, 200, 255), -1, ATTR_BOLD);
};
app.onKey = (a: App, event: Event): boolean => {
  if (event.name === "q") { a.quit(); return true; }
  return false;
};
app.run();
```

## Examples

Every example is a declarative program — elements, components and hooks over
the low-level widgets. Build and run one the way a person would:

```sh
tandem build examples/counter/main.tdm -o /tmp/counter && /tmp/counter
```

- **counter** — the smallest declarative program: `Box`, `Label`, `Button`,
  `useState`, `onKey` and a theme.

- **search** — a `TextInput` over a scrollable `KeyedList`: type to filter,
  arrows and the wheel move the selection, and the selected key survives a
  reorder or filter.

- **profile** — a focusable form: Tab and Shift-Tab walk the two `TextInput`s,
  a `KeyedList` and a `Button`, Enter activates, and the focus ring follows the
  focused element.

- **leaderboard** — a `DataTable` whose header clicks sort the rows and whose
  selected row stays selected by key through the reorder.

- **longlist** — a 100,000-row virtual model in a `KeyedList`, generated only
  for the visible window, with the window range reported as it scrolls.

- **commands** — global chords registered with `useKeymap`, a `CommandPalette`
  that filters and runs them, and `ChordHints` in the footer.

- **signup** — a validated form over two `TextInput`s: inline errors, submit
  only when valid, and a dirty-exit confirmation on Escape.

- **transient** — notification toasts with severities, auto-dismiss and Escape
  dismissal, beside an animated spinner/progress activity indicator.

- **notes** — a keyed multi-select checklist (toggle and Shift-range) beside a
  wrapping multi-line note editor.

- **workspace** — a `TabsView` beside a sidebar inside a `SplitPane`: arrows
  change tabs, and the divider resizes from the keyboard or a pointer drag.

- **pager** — a `LogView` over a big file (2,000 generated lines without one):
  follow-tail, a search box whose matches are highlighted and jumped to with
  `n`/`N`, and a wrap toggle.

- **diffview** — a `DiffView` of two files (or of two versions of a small
  config without them): added and removed rows, the changed span highlighted
  inside each changed line, and hunk headers with line counts.

- **markdown** — a `MarkdownView` over a file (this README unless a path is
  given, or a short sample document): headings, wrapped paragraphs, lists,
  styled code blocks, quotes, inline spans and rules, scrolled like a pager.

- **tree** — a `TreeView` over a directory: folders expand on first use
  through `loadChildren`, files are leaves, and the keys walk, expand and
  collapse the tree.

- **combobox** — a `ComboBox` over a list of cities: type to filter with the
  matched text highlighted, arrows move the highlight, Enter picks and Escape
  closes the list.

- **help** — a `HelpOverlay` over a small keymap: `?` opens the bindings
  grouped by context with the key and description columns lined up, the keys
  scroll it, and Escape closes it while swallowing everything else.

- **layout** — a screen made of constraints rather than arithmetic: two rows of
  chrome, a sidebar that is fixed while there is room for it, and a pane that
  takes what is left. Resize the window and every rectangle is resolved again.

- **gallery** — every widget on one screen: tabs, a list, a field, a progress
  bar, a spinner, a log, a modal and a toast, with the shortcuts `m`, `y` and
  space.

- **live-table** — a `DataTable` of four services whose latency and error rate
  move every 400 ms while a spinner turns and a progress bar shows the cluster
  load. The caller sorts, the feed pauses on space, and a timer asks for a
  frame.

- **file-browser** — a directory in a `KeyedList` beside a panel that previews
  the selection: type, size, path, the first lines of a text file or the head
  of a directory. `/` opens a filter field, return descends, backspace goes up,
  and the key that has a meaning for the whole program is claimed on the tree's
  `onKey` before the focused widget sees it.

- **frametime** — a progress bar animated at a fixed rate with a settled frame
  budget, measuring every frame from before the layout to after the write. It
  prints the frame count, the mean, the p95 and the worst frame when you press
  `q`; `docs/frame-timings.md` records what it measured on a real terminal.

The low-level widgets the declarative layer wraps are still public:
`docs/api.md` documents the `App` loop, `Screen`, `Buffer`, layout, widgets and
events, and `Use({ widget })` drops a hand-built widget into a declarative tree.
The cases under `tests/cases/` cover the low-level layer directly.

```sh
tandem build examples/search/main.tdm       -o /tmp/search && /tmp/search
tandem build examples/profile/main.tdm      -o /tmp/profile && /tmp/profile
tandem build examples/leaderboard/main.tdm  -o /tmp/board  && /tmp/board
tandem build examples/longlist/main.tdm     -o /tmp/long   && /tmp/long
tandem build examples/commands/main.tdm     -o /tmp/cmds   && /tmp/cmds
tandem build examples/signup/main.tdm       -o /tmp/signup && /tmp/signup
tandem build examples/transient/main.tdm    -o /tmp/toast  && /tmp/toast
tandem build examples/notes/main.tdm        -o /tmp/notes  && /tmp/notes
tandem build examples/workspace/main.tdm    -o /tmp/workspace && /tmp/workspace
tandem build examples/pager/main.tdm        -o /tmp/pager && /tmp/pager
tandem build examples/diffview/main.tdm     -o /tmp/diffview && /tmp/diffview
tandem build examples/markdown/main.tdm     -o /tmp/markdown && /tmp/markdown
tandem build examples/tree/main.tdm         -o /tmp/tree && /tmp/tree
tandem build examples/combobox/main.tdm     -o /tmp/combo && /tmp/combo
tandem build examples/help/main.tdm         -o /tmp/help && /tmp/help
tandem build examples/layout/main.tdm       -o /tmp/layout && /tmp/layout
tandem build examples/gallery/main.tdm      -o /tmp/gallery && /tmp/gallery
tandem build examples/live-table/main.tdm   -o /tmp/table  && /tmp/table
tandem build examples/file-browser/main.tdm -o /tmp/files  && /tmp/files
tandem build examples/frametime/main.tdm    -o /tmp/time   && /tmp/time
```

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
| 6 | the declarative authoring layer: element functions, components, hooks, keyed reconciliation over the same widgets | this branch |

## Use it

bell is a Tandem package: `package.tdm` carries its metadata and `loki.toon`
beside it carries the install and build information.

```
# package.tdm
name = "bell"
loki = "loki.toon"

# loki.toon
entry: src/main.tdm
deps: []
```

A program that uses it names the package beside its own and imports by name
(the same split as bell's own manifest):

```
# package.tdm
name = "myapp"
loki = "loki.toon"

# loki.toon
entry: main.tdm
deps[1]: bell
```

```tandem
import { createApp, Box, Label } from "bell";
```

Build and run it with the compiler:

```sh
tandem run examples/counter/main.tdm      # or: tandem build examples/counter/main.tdm -o counter
```

`q` or `ctrl-c` leaves.

## Requirements

- Tandem 4.13 or newer, the current rolling release: install a release with
  its `install.sh`
  (`curl -fsSL https://github.com/Unanimous-Inc/tandem/releases/latest/download/install.sh | sh`)
  or build [Unanimous-Inc/tandem](https://github.com/Unanimous-Inc/tandem) from
  a checkout. `tui` is the host object bell draws into, and bare package
  imports are how a program names `bell`. `TANDEM=/path/to/bin/tandem` tells
  the test runner which compiler to use.
- A terminal. Without one, `Terminal.start()` answers `false`, every write is a
  no-op, and the application still renders into its buffer — which is how the
  cases run.

## Tests

```sh
./tests/run.sh              # every case
./tests/run.sh 0022         # the cases whose name starts with 0022
TANDEM=../tandem/bin/tandem ./tests/run.sh
```

One `.tdm` file per case in `tests/cases/`, each asserting its own behaviour
against the buffer and the bytes, never against a terminal.

The complete programs in this README are compiled by the doc check, so a
snippet that stops compiling fails before it can teach the wrong thing:

```sh
python3 tools/doccheck.py
```

It reads every fenced `tandem` block that starts with an `import`, rewrites
the bare `"bell"` import to the checkout's `src/main.tdm`, and builds each one.

## Capturing frames

`tools/ptyrun.py` runs a built binary in a pty of a fixed size, types at it on a
timeline, and writes the screen it showed at each step as JSON; `tools/frames.py`
turns those snapshots into an HTML page of frames. This is how the examples'
screenshots in `docs/` are made, so a frame in the documentation is a frame the
program actually drew.

```sh
tandem build examples/counter/main.tdm -o /tmp/counter
python3 tools/ptyrun.py --cols 100 --rows 30 --out /tmp/frames.json \
    --step '400:' --label start --step '300:q' -- /tmp/counter
python3 tools/frames.py /tmp/frames.json -o /tmp/frames.html
python3 tools/render_png.py /tmp/frames.json --out-dir docs/frames --prefix counter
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
- **Declarative on the outside, the same engine inside.** Elements are data and
  the reconciler reuses widgets; the cell grid, the diff, the layout and the
  event decoder are untouched underneath.

## Licence

MIT, Unanimous Inc. See [LICENSE](LICENSE).
