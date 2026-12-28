# Declarative bell — a design note

Status: implemented by this branch. The low-level layer (`App`, `Screen`,
`Buffer`, layout, widgets) is unchanged and still public.

## What was wrong with the imperative surface

The unit-1 API is honest about the machine and awkward for a person:

```tandem
const app = new App();
app.onFrame = (a: App): void => {
  a.screen.buf.set(1, 1, "hello from bell", rgb(120, 200, 255));
};
app.onKey = (a: App, event: any): boolean => {
  if (event.name === "q") { a.quit(); return true; }
  return false;
};
app.run();
```

The program draws cells itself or builds and mutates a widget tree by hand,
reconciles the tree with the state itself, and wires one event callback that
must know every widget's behaviour. Nothing is wrong with that as the layer
underneath — it is the layer that makes frames, colours and diffs small — but
it is not the layer to write an interface against. A counter needs a label, a
button and a number that survives a redraw; an imperative program has to keep
the widget objects in global variables and remember which of them to change
after every event.

The unit-5 examples showed the shape the authoring layer wanted, written the
only way the low-level API allowed: `form` kept `InputField`s in module
variables and synced `Text` objects from an `errors` array, and `gallery`
reached into `Text` objects and called `spinner.advance()` from a timer. That
is reconciliation written by hand, one ad hoc copy per program. Every example
in `examples/` now goes through the declarative layer; the low-level surface
stays here as the layer underneath and as the API in `docs/api.md`.

## The surface: element functions with props and children

Tandem has no JSX, so the tree needs a spelling in ordinary Tandem syntax. The
three plausible spellings are:

1. **Builder chains.** `column().gap(1).child(label("hi")).grow()`. Reads
   backwards, every method needs a matching clear/remove, and a list of
   children has to be appended one at a time.
2. **A tagged template.** JSX-like syntax in a string. Tandem template literals
   are plain strings; a parser for them would be a language inside the
   language, lose type checking, and make interpolation of a child array
   awkward.
3. **Element functions.** `Box({ title: "hi", padding: 1 }, [Label({ text:
   "hello" })])`. Object literals already read like props in Tandem; array
   literals already read like children; a call is a component. Conditional
   children are ordinary values (`condition ? Label({...}) : null`), lists are
   `.map`, and the result is data a diff can walk.

This branch takes (3). The functions are named from a small vocabulary of
primitives — `Box`, `Row`, `Column`, `Label`, `Button`, `TextField`, `TextInput`,
`Editor`, `List`, `KeyedList`, `DataTable`, `Grid`, `TabStrip`, `Progress`, `Loader`, `Log`,
`ScrollView`, `Rule`, `Gap`, `Dialog` — and return an `Element` holding a tag,
props and children.
`children` may be one element, an array, or an array with nested arrays and
nullish gaps; anything that is not an element is ignored.

```tandem
import { createApp, Box, Column, Label, Button, useState } from "bell";

fn App(): Element {
  const [count, setCount] = useState(0);
  return Box({ title: "counter", padding: 1 }, [
    Label({ text: "count: " + String(count), bold: true }),
    Button({ text: "+1", onClick: () => setCount(count + 1) }),
  ]);
}

createApp(App, { mouse: true }).run();
```

The first argument of `createApp` is a component; it runs inside a hook frame,
so hooks work at the top level. `createApp` returns the ordinary `App`, so
`useApp()` inside a component, `app.quit()`, timers, themes and the whole
low-level API are still there.

## Components and hooks

A component is a function that takes props and returns an element. A child
component is declared with `component`, which returns a callable that builds an
element instead of running the body immediately — that is what gives every
component its own hook frame:

```tandem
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
```

Calling `CounterBody()` directly would run its hooks in the caller's frame;
the `component` wrapper says "this is a boundary". The wrapper is a tiny
function; there is no class, inheritance or lifecycle object to learn.

Hooks are called at the top level of a component body, in the same order on
every render, like every hook system:

| Hook | Answers |
|---|---|
| `useState(initial)` | `[value, setValue]`. Calling the setter marks the component dirty and asks the loop for a frame; assigning the same value (`===`) does nothing. |
| `useEffect(effect, deps?)` | Runs after the tree is committed, once, and again whenever any dep changes (`===`, shallow). `[]` runs on mount only. The effect may return a cleanup function; it runs before the next effect and on unmount. No `deps` runs after every render. |
| `useMemo(compute, deps)` | Caches the value until a dep changes. |
| `useRef(initial)` | `{ current }`, a value that survives renders without causing one. |
| `useApp()` | The low-level `App` behind this tree, for timers, `quit()`, `openModal()` and the rest. |

State is the only thing that makes a component re-render; the runtime owns a
per-component hook list keyed by position in the component instance, not by
the variable name, which is why the order is a contract.

## Reconciliation: a diff over widgets, then the cell diff

Every render produces a fresh element tree. The runtime keeps an instance tree
beside it (one node per element occurrence, carrying its widget, hook cells and
children). On each render it walks the new tree against the old one:

- **Same kind at the same place** (same host tag, or same component function,
  with a matching key) → the old node is reused. Host props are applied to the
  existing widget; the widget is never reconstructed. A `TextField` keeps its
  cursor and selection, a `List` keeps its offset, a `Grid` keeps its scroll
  position because the object that owns them is still the same object.
- **Different kind or a new key** → the old node is unmounted (its effect
  cleanups run, its widget leaves the tree) and a new one is created.
- **Children of a `Row`, `Column`, `Box` or `ScrollView`** are matched first by
  `key`, then positionally for unkeyed elements. A keyed list that is reordered
  or spliced reuses the moved nodes and their state; `key` is read from the
  props object and never reaches the widget.
- **Components** re-run whenever the tree renders (there is no memo wrapper in
  this unit). Their host children are still reconciled by identity, so a
  re-render updates only the fields that changed rather than replacing the
  screen.

```tandem
Column({ gap: 1 }, files.map(file =>
  Label({ key: file, text: file, color: file === selected ? accent : undefined })
));
```

Then the frame goes through the existing path: `Screen.render()` compares the
new cell grid with the terminal's previous one and writes only changed runs.
The declarative layer adds no second buffer and no second diff. `statsOf(app)`
reports the instance-side counts (`created`, `reused`, `removed`, `renders`,
`effects`) for tests and for a program that wants to see its own churn.

Layout is the low-level layout: props become `fixed`, `flex` and `fit` sizes.
On a child of a `Row`/`Column`/`Box`:

- `grow: true` or `grow: 2` → `flex(1)` or `flex(2)`;
- `size: 3` → `fixed(3)` along the parent's axis;
- neither → `fit()`, the size the widget measured.

`padding`, `gap`, `title`, `border`, `align`, `wrap`, colours and attribute
flags (`fg`, `bg`, `bold`, `dim`, `italic`, `underline`, `reverse`, `strike`)
are props on the elements that own them. Unset colours come from the theme,
the same `Theme` the low-level widgets use; `createApp(App, { theme:
Theme.vivid() })` themes the whole tree.

## Events as props

Handlers are props, never module globals:

| Prop | Fires on |
|---|---|
| `onClick` | a left press inside the element's rectangle; the deepest element with an `onClick` under the pointer wins. |
| `onKey(event)` | keys and text that no focused widget consumed, bubbling from the focused element to its ancestors, then the root; answer `true` to consume. |
| `onMouse(event)` | pointer events no `onClick` handled. |
| `onChange(value)` | `TextField`, `TextInput` and `Editor` edits (`onchange` is accepted too). |
| `onSubmit(value)` | return in a `TextField` or `TextInput` (`onsubmit` is accepted too). |
| `onSelect(index)`, `onActivate(index)`, `onSort(column, ascending)` | `List`, `Grid` and `TabStrip` selection and activation. |
| `onSelect(key)`, `onActivate(key)` | `KeyedList` and `DataTable` selection and return/click activation, by stable key. |
| `onSort(column, ascending)` | a `DataTable` header click or `s`: the column asked for and its direction. |
| `onScroll(offset)` | a `ScrollView` viewport moved. |
| `onClose()` | `Dialog` closed by escape or its callback. |

Key handling keeps the low-level rule: the focused widget is asked first, so
typing into a `TextField` stays typing; only what it does not consume reaches
`onKey` props. `Button` is focusable and activates on return or space; tab and
shift-tab still walk the low-level focus ring, which the runtime rebuilds from
the widget tree after each commit.

The pointer path reuses each widget's rectangle after layout; a click handler
does not need to know which widget is under it, and an `onClick` on a `Box`
still fires when a child `Label` (which has no handler) was clicked.

## A keyed list

`KeyedList({ keys, items, selected, size, onSelect, onActivate })` renders rows
identified by stable keys, where `keys` and `items` are parallel arrays:

```tandem
KeyedList({
  keys: files.map(file => file.id),
  items: files.map(file => file.name),
  selected: selectedId,
  size: 8,
  onSelect: (key: string): void => setSelectedId(key),
  onActivate: (key: string): void => openFile(key),
})
```

The selection is the key, not an index, so a reorder or filter that removes
rows around it keeps the same row selected; if the selected key disappears the
list falls back to the first row. Arrows and `j`/`k`, page keys, home and end,
the wheel and a click all go through the widget's one selection path, which
scrolls the selected row back into view. Only the viewport rows are drawn, and
a slim scrollbar appears when the rows overflow the rectangle. `onSelect` gets
the new key on every movement; `onActivate` gets the key on return or a click.

## A keyed table

`DataTable({ columns, rows, keys, widths, aligns, selected, sortColumn,
ascending, size, onSelect, onActivate, onSort })` sits on top of the keyed list:
`rows` are arrays of cell strings, `keys` is parallel to the rows, and the
selection is a row key, so a sort that reorders rows keeps the same row
selected and scrolls it into view.

```tandem
DataTable({
  columns: ["Player", "Score", "Time"],
  rows: rows,
  keys: rowKeys,
  widths: [12, 8, 8],
  aligns: ["left", "right", "right"],
  selected: selectedKey,
  sortColumn: sort,
  ascending: asc,
  size: 8,
  onSelect: (key: string): void => setSelectedKey(key),
  onSort: (column: number, ascending: boolean): void => {
    setSort(column);
    setAsc(ascending);
  },
})
```

The header is two fixed rows (labels and a rule) and stays put while only the
body scrolls by arrows, `j`/`k`, page keys, home/end, the wheel or a click.
`widths` gives fixed column widths, with `0` or a missing entry sharing what is
left; `aligns` picks `left`, `center` or `right` per column. The caller owns
the sort: clicking a column header (or pressing `s`) calls `onSort` with the
column and direction, toggling direction on the same column, and the widget
draws `▲`/`▼` when `sortColumn` and `ascending` say so. `onSelect(key)` fires
on selection movement and `onActivate(key)` on return or a row click.

## Virtualised long lists and tables

Rows are a fixed one cell high (`rowHeight = 1`), so the number of rows on
screen is `viewportRows() = max(1, floor(rect.h / rowHeight))` — for a
`DataTable` the two fixed header rows are subtracted first. The keyed list is
windowed: rather than owning or walking a whole dataset, it keeps a window of
`[windowStart(), windowEnd())` and asks only those rows for their key and
label each frame. A 100,000-row model therefore costs the same to draw as the
rows that fit.

There are two ways to supply rows:

```tandem
// An in-memory array model.
KeyedList({ keys: ids, items: names, size: 12 })

// A virtual model fetched by index; only the visible window is called.
KeyedList({
  rowCount: 100000,
  keyAt: (i: number): string => "row-" + String(i),
  itemAt: (i: number): string => "Row " + String(i),
  size: 12,
  onWindow: (start: number, count: number): void => {
    status = String(start) + ".." + String(start + count - 1);
  },
})
```

`DataTable` takes the same virtual model with `rowCount`, `keyAt(index)` and
`rowAt(index)` (a cell array per row), and inherits the windowing, scrolling
and selection-by-key behaviour from the keyed list.

The scroll metrics are public on both widgets: `totalRows()`,
`viewportRows()`, `windowStart()`, `windowEnd()`, `windowCount()`,
`maxOffset()`, `scrollTop()` and `scrollFraction()`, plus `rowHeight = 1` and
`contentRows`/`scrollOffset` aliases. `onWindow(start, count)` is called when
the visible window moves — by arrows, page keys, home/end, the wheel or a
selection change — with the first visible row index and the number of rows in
the window. Selection, keyboard movement, wheel, click and the scrollbar all
work from the same clamped offset, so the window never points past the end.

## A single-line text input

`TextInput` is the full single-line field: `value` is controlled through
`onChange` (or `onchange`), `onSubmit` (or `onsubmit`) fires on return, and
`placeholder` and `masked` work as on `TextField`:

```tandem
TextInput({
  value: query,
  placeholder: "search files",
  size: 1,
  onChange: (next: string): void => setQuery(next),
  onSubmit: (value: string): void => search(value),
})
```

The field draws a reverse-video cursor at the insertion point and keeps it
inside its rectangle by scrolling horizontally through long values. Editing
keys are the low-level `InputField`'s: arrows (with shift to select), home and
end, word movement with ctrl and arrows, backspace and delete, ctrl+a, ctrl+u,
ctrl+k and ctrl+w, pasted text, and typing that replaces the selection. A
controlled value set from outside keeps the cursor at the end when it was at
the end; an initial value starts with the cursor at its end. `TextField` stays
the shorter spelling of the same field for forms that only need `value`,
`onChange` and `onSubmit`.

## Transient UI: notifications and activity

`notify(app, message, severity?, durationMs?)` pushes a message onto the app's
notification queue and returns its id. The severity is `"info"` (default),
`"success"`, `"warning"` or `"error"`; a positive `durationMs` (default 3000)
auto-dismisses in real time and a `0` duration is sticky.

```tandem
notify(app, "Settings saved", "success", 2500);
notify(app, "Upload failed", "error", 6000);
```

`NotificationStack({ maxVisible?, dismissKey? })` draws the newest
`maxVisible` entries (default 3), each with its severity icon and colour, and
opts into a global key that dismisses the newest entry (for example
`dismissKey: "escape"`). The queue lives on the app and can be driven from
anywhere with `notificationsOf(app)`, `dismissNotification(app, id?)` (no id
dismisses the newest), `clearNotifications(app)` and
`setNotificationDismissKey(app, chord)`. For deterministic tests,
`advanceNotifications(app, ms)` advances the queue's logical clock by `ms`,
expiring every entry whose remaining time runs out — the same removal the
real timer performs.

`Activity({ label?, progress?, progressLabel?, frame?, interval?, auto? })`
is the spinner/progress indicator: it draws the spinner (and optional
progress bar) and animates through the `useAnimator(intervalMs, auto)` hook,
whose tick advances the frame. `auto: true` (the default) drives the tick from
an app interval; `auto: false` returns the tick for a caller (or a test) to
drive, and passing `frame` controls the glyph directly. The spinner is only
advanced by that tick, so an idle screen still writes nothing.

## Multi-select lists and multi-line text

`MultiSelectList` is the keyed list with a set of selected keys instead of a
single selection. `active` is the cursor row, `selection` is the array of
chosen keys and `onSelectionChange(keys)` reports a new set:

```tandem
MultiSelectList({
  keys: ids,
  items: names,
  active: activeKey,
  selection: chosenKeys,
  size: 6,
  onSelect: (key: string): void => setActiveKey(key),
  onSelectionChange: (keys: string[]): void => setChosenKeys(keys),
})
```

Space or a plain click toggles the active row. Holding Shift while moving
with the arrows (or Shift+clicking) selects the range from the anchor to the
new active row; moving the range back shrinks it to the base set that was
selected when the range began. The set is carried by key, so reordering or
filtering rows keeps the chosen keys chosen. Each row draws a `☑`/`☐` box and
the active row keeps the usual selection highlight; `onSelect` is the active
row key and `onActivate` fires on Return. All the keyed-list windowing metrics
`onWindow` still apply.

`TextAreaInput` is the declared multi-line text area over the low-level
`TextArea` (`Editor` is the shorter spelling of the same element):

```tandem
TextAreaInput({
  value: note,
  wrap: true,
  size: 6,
  onChange: (next: string): void => setNote(next),
})
```

`value` is controlled through `onChange`. With `wrap` on (the default) a long
logical line is drawn as as many visual rows as the box needs. The cursor is a
row and code-point column: arrows move left/right and up/down across the
visual rows keeping the column, Home/End go to the row's edges, PageUp/PageDown
move a screen, Return inserts a new line, and Backspace/Delete edit around the
cursor; the viewport scrolls to keep the cursor visible, and a wide glyph
moves one step. An initial controlled value puts the cursor at its end. The
low-level `TextArea` widget remains exported unchanged.

## Tabs and split panes

`TabsView` is the tab bar with its content: `keys` name the tabs, `titles`
are the labels on the strip, `active` is the key of the open tab, and
`onChange(key)` reports a new one. Children line up with `keys`:

```tandem
TabsView({
  keys: ["overview", "activity"],
  titles: ["Overview", "Activity"],
  active: tab,
  grow: true,
  onChange: (key: string): void => setTab(key),
}, [
  OverviewPanel(),
  ActivityPanel(),
])
```

Left and right (and h/l, Home/End) move along the strip while the view has
the focus, and a click on the bar picks the tab under the pointer; Tab still
moves the focus out of the bar. An `active` key that is not in `keys` falls
back to the first tab. Only the active tab's child is mounted: the other
children are not laid out, drawn or focusable, so a tab's local state starts
fresh when it is left and comes back (lift shared state above the view).
`TabsView` draws over the low-level `Tabs` strip, which stays exported for
a bar with no content.

`SplitPane` is two children and a one-cell divider. `orientation` is
`"horizontal"` (the default: panes side by side) or `"vertical"` (one above
the other); `split` is the number of cells the first pane gets; `minFirst`
and `minSecond` clamp it:

```tandem
SplitPane({
  orientation: "horizontal",
  split: width,
  minFirst: 12,
  minSecond: 8,
  grow: true,
  onChange: (next: number): void => setWidth(next),
}, [Left(), Right()])
```

Both panes are always mounted, so their state survives a resize. An unset
`split` (or `-1`) takes half the room. While the view has the focus the
arrows along the split axis (h/l too) move the divider by `step` (one cell
by default) and Home/End go to the two minimums; a press on the divider
starts a drag that follows the pointer until release and reports every new
size through `onChange`. When the frame is smaller than both minimums the
room is halved instead of overflowing it.

## A pager: follow, search and wrap

`LogView` pages a list of lines. It is windowed over the keyed list, so only
the rows the rectangle has room for are composed, and it is controlled through
the same props whether the lines come from a file or arrive one at a time:

```tandem
LogView({
  lines: logLines,
  query: query,
  follow: true,
  wrap: false,
  grow: true,
  onFollowChange: (on: boolean): void => setFollowing(on),
  onMatchChange: (index: number, count: number): void => setMatch(index, count),
})
```

- **Follow-tail.** `follow` keeps the newest line at the bottom while new
  lines arrive. Scrolling up (arrows, page keys, the wheel) turns following
  off and reports it through `onFollowChange(false)`; End, or the `f` key,
  goes back to the tail and turns it on again. Without a `follow` prop the
  view owns the flag itself.
- **Search.** `query` is the search text. Every line that contains it is a
  match: matched rows are drawn in `theme.warning` and the matching text inside
  them in `theme.selection`. When the query changes the view jumps to the
  first match at or after the top of the screen (wrapping round to the first
  match when there is none after it), centres it and reports the position with
  `onMatchChange(index, count)`; `n` and Shift+n move to the next and previous
  match with wrap-around. An empty match list reports `(-1, 0)`.
- **Wrap.** `w` (or the `wrap` prop) reflows each line into as many visual
  rows as the rectangle needs. Offsets stay in visual rows, so scrolling,
  follow and match jumps all work while wrapped; the first visual row of the
  line that was at the top stays at the top when the width or the toggle
  changes.
- **Keys.** Up/down (and j/k), PageUp/PageDown and space, Home and End, `f`,
  `w`, `n`/Shift+n; the wheel scrolls three rows. `onWindow(start, count)`
  reports the visible visual-row window, like the keyed list underneath.

## A diff view

`DiffView` renders two line lists — `before` and `after` — as a unified diff:

```tandem
DiffView({
  before: oldLines,
  after: newLines,
  context: 3,
  grow: true,
})
```

The two sides are compared line by line (a longest-common-subsequence walk).
Context rows keep two leading spaces, removed rows start with `- ` in
`theme.error`, and added rows start with `+ ` in `theme.success`. A removed
line that has an added partner gets its differing span highlighted inside the
line: the shared prefix and suffix are drawn normally and only the changed
middle is drawn in `theme.selection`, on both the `-` and the `+` row. Each
block of changes is preceded by a hunk header with its line counts,
`@@ -oldStart,oldCount +newStart,newCount @@`, drawn in `theme.accent`; a pair
of sides that are identical shows one header and the shared lines as context.
`context` (three by default) is how many unchanged lines are shown on either
side of a change, and hunks whose ranges overlap or touch are merged into one.

The scroll surface is the pager's: `DiffView` is the `LogView` widget with its
own row model and row drawing, so arrows, PageUp/PageDown/space, Home/End, the
wheel, the scrollbar and `onWindow(start, count)` behave as they do in a
`LogView`. A diff does not wrap (`w` is ignored); `follow` is off unless asked
for, so a diff opens at its first hunk.

## A markdown view

`MarkdownView` renders a markdown document into the same windowed rows the
pager uses:

```tandem
MarkdownView({ markdown: readme, grow: true })
```

- **Blocks.** ATX headings (`#`, `##`, `###`) draw in the heading, title and
  accent styles without their `#` markers; paragraphs are wrapped to the width
  of the rectangle; bullet lists (`- `, `* `, `+ `) draw `• ` and indent their
  continuation lines; numbered lists keep their `1. ` marker and indent the
  same amount; blockquotes (`> `) draw a `│ ` bar in the dim style; fenced
  code blocks draw each line in the accent on the surface with no inline
  parsing and no wrapping; horizontal rules (`---`, `***`, `___`) draw as a
  full-width line. Blocks are separated by a blank row, except consecutive
  list items.
- **Inline.** `**bold**` is bold, `*italic*` and `_italic_` are italic, and
  `` `code` `` draws in the accent on the surface. The markup is parsed before
  wrapping, so a span that wraps keeps its style on both rows, and a marker
  that never closes is left as plain text.
- **Scrolling.** `MarkdownView` is a `LogView` subclass: arrows (j/k),
  PageUp/PageDown/space, Home/End and the wheel scroll, the scrollbar is drawn,
  and `onWindow(start, count)` reports the visible rows. The document is
  reflowed when the rectangle's width changes. There is no wrap key (`w` is
  ignored); `follow` is off unless asked for, so a document opens at its top.

## A tree view

`TreeView` draws expandable nodes over the pager's windowed rows:

```tandem
TreeView({
  nodes: roots,
  selected: selectedKey,
  expanded: openKeys,
  loadChildren: childrenOf,
  grow: true,
  onSelect: (key: string): void => setSelectedKey(key),
  onToggle: (key: string, open: boolean): void => setExpanded(next),
})
```

- **Items.** `nodes` is an array of `{ key, label, hasChildren }` objects (or
  `TreeItem`s). A node with children shows `▸` while closed and `▾` while open;
  a leaf shows two spaces. Depth draws an indent guide — two cells (`│ `) per
  level — before the marker, with the label after it.
- **Lazy children.** Nothing is asked for a node until it is expanded for the
  first time, when `loadChildren(key)` returns its child items (an array,
  possibly empty). The answer is cached by key, so collapsing and reopening a
  node does not call the loader again.
- **Selection.** `selected` is the selected key; the selected row carries the
  selection style across the whole width and the window scrolls to keep it
  visible, with the scrollbar on the right edge. `onSelect(key)` reports a
  move. `expanded` lists the open keys and `onToggle(key, open)` reports a
  toggle; both are props the caller controls, as in the other widgets.
- **Keys.** Up/Down (and k/j), PageUp/PageDown, Home/End move the selection.
  Right/l expands a closed node and on an open node steps into its first
  child; Left/h collapses an open node and on a closed or leaf row jumps to
  the parent row; Return and space toggle the selected node. A click selects
  the row and a click on the marker toggles it. `onWindow(start, count)` reports
  the visible window.

## A combobox

`ComboBox` is a text field with an inline list of matching options under it:

```tandem
ComboBox({
  options: cities,
  value: query,
  placeholder: "city…",
  maxRows: 6,
  grow: true,
  onChange: (next: string): void => setQuery(next),
  onPick: (next: string): void => setPicked(next),
})
```

- **Filtering.** Every edit re-filters `options` by a case-insensitive
  substring of their labels; the matched text inside each row is drawn in the
  accent style, bold. The list reopens as you type. An empty field shows every
  option.
- **Rows.** The highlighted row starts with `▸ ` (two spaces on the others)
  and carries the selection style across the width. The hint row at the bottom
  says where the highlight is and what Enter would pick — `2 of 5 · Enter picks
  alpine`; with no options it reads `no options`, with no match it reads `no
  matches` and the list draws a `no matches` row, and a closed list reads
  `list closed · Down opens it`.
- **Keys and pointer.** Down/Up (also j/k) move the highlight and wrap, and on
  a closed list they reopen it; Return picks the highlighted row; Escape closes
  the list. A click on a row picks it, the wheel scrolls the list, and
  `maxRows` (default 6) caps the rows drawn before the window scrolls to keep
  the highlight visible.
- **Callbacks.** `onChange(value)` sees every edit of the field, `onPick(value)`
  sees a pick after `onChange`; picking writes the label into the field. Both
  props are optional and the field keeps its text uncontrolled when `value` is
  not passed.

## Forms and validation

`useForm({ initial, validate })` returns a `FormState` controller that tracks
every field's value, touched state, errors and whether it differs from
`initial`. `validate` maps a field name to a function `(value, values) =>
message`, returning `""` when valid. The `required`, `minLength`, `email` and
`all` helpers in `src/validate.tdm` build those functions.

```tandem
const form = useForm({
  initial: { name: "", email: "" },
  validate: {
    name: all([required("name is required"), minLength(2, "name is too short")]),
    email: all([required("email is required"), email("email looks wrong")]),
  },
});
```

`FormField({ form, name, label, focusKey?, placeholder? })` renders a labelled
`TextInput` from the controller and puts its validation message inline beside
the input. The field is editable through the controller (`form.set(name,
value)` validates and updates the error), so changing a value revalidates that
field.

`Form({ form, onSubmit, onExit?, submitLabel?, submitFocusKey? }, children)`
wraps the fields with a submit button. Submitting marks every field touched,
runs `validateAll()`, shows every error inline and calls `onSubmit(values)`
only when the whole form is valid; `form.submit(callback)` returns whether it
submitted. When the form is pristine, Escape calls `onExit` directly. When any
value differs from `initial`, Escape opens an "Unsaved changes" confirmation
with Stay and Discard and leave; cancelling keeps the form, discarding resets
it and runs `onExit`. The controller also exposes `isDirty()`, `reset()`,
`requestExit(action)`, `cancelExit()`, `confirmExit()`, `errorOf(field)`,
`hasError(field)`, `valuesCopy()` and the `exitPending` flag for a custom UI.
All fields use the same focus model, so Tab and Shift-Tab walk the inputs and
the submit button and the focus ring follows.

## Keybindings and the command palette

The runtime owns a per-App command registry. A command is a plain object with
an `id`, a `label`, a `run` function, and optionally a `chord`, a `description`
and a `context` (the group the help overlay lists it under, `general` when
absent):

```tandem
useKeymap([
  {
    id: "palette",
    label: "Open command palette",
    chord: "ctrl+p",
    description: "search and run a command",
    context: "General",
    run: (): void => setOpen(true),
  },
  { id: "reset", label: "Reset", chord: "ctrl+r", run: (): void => setCount(0) },
])
```

`useKeymap(commands)` registers the list for the component that calls it and
unregisters the ids when the component unmounts (or its list changes). The
lower-level functions are exported too: `registerCommand(app, command)` (returns
the id, replacing an existing command with the same id),
`unregisterCommand(app, id)`, `commandsOf(app)`, `dispatchChord(app, chord)`,
and the helpers `normalizeChord` and `chordOf(event)`.

A chord is modifiers and a key joined by `+` in the order `ctrl`, `alt`,
`shift`, then the key name (`"ctrl+p"`, `"ctrl+shift+r"`, `"f1"`,
`"escape"`). Chords are checked after the focused widget has had its chance to
consume the key, so a `TextInput` keeps the keys it owns — `ctrl+k` still
deletes to the end of a line while typing — and a registered chord fires
wherever the focus is otherwise. Keybinding handlers only see key events, not
typed text, so typing a letter in a field never runs its chord.

`CommandPalette({ open, onClose, title?, placeholder?, width?, height?, size? })`
is the dialog over those commands: it is a `Dialog` containing a controlled
`TextInput` for the query and a windowed `KeyedList` of the matching commands.
Typing filters by label, id, description or chord; up/down move the highlight
when the list has focus; Enter runs the first match (or the selected row when
Tab has moved to the list) and closes the dialog; Escape closes it through the
modal's `onClose`. The palette footer shows the active command's chord.

`ChordHints({ commands?, separator?, dim? })` is the footer line: it lists
every registered command that has a chord as `chord label`, separated by `·`
by default. Pass `commands` to show a fixed list, or omit it to read the
registry on each render.

### The help overlay

`HelpOverlay` is the modal panel that lists the registered key bindings, grouped
by the `context` field of each command (`general` when it is absent):

```tandem
HelpOverlay({
  title: "Keys",
  width: 52,
  height: 12,
  hotkey: "?",
  onClose: (): void => setOpen(false),
})
```

- **Opened.** Pressing `hotkey` (default `?`, matched whether it arrives as a
  typed character or a key event) opens the panel from anywhere — before the
  focused field sees the key — and calls `onOpen()`. Passing `open: true` opens
  it through the caller's state instead, and `open: false` closes it again.
- **Grouped columns.** Each context heads its group in the accent style, in the
  order the contexts first appear. A row draws the chord in the accent column
  padded to the widest chord, then the label, then the description after an em
  dash in the dim style, so every description starts in the same column.
  Commands with no chord are not key bindings and are left out; an overlay with
  none shows `no key bindings`. `commands` overrides the registry with a fixed
  list.
- **Scrolling.** The rows scroll through the pager's windowing: Up/Down (and
  k/j), PageUp/PageDown, space, Home/End and the wheel move the window and the
  scrollbar draws on the right edge. `title` (default `Keys`), `width` (56) and
  `height` (14) size the panel.
- **Swallowed keys.** The overlay is a modal: every key reaches it before the
  app behind it, and any key it does not scroll with is swallowed rather than
  typed into a field or run as a chord. **Escape** closes it through `onClose()`.

## Focus

The declarative runtime owns a focus model in tree order. Every focusable
widget in the rendered tree is an entry; `Button`, `TextField`, `TextInput`,
`KeyedList`, `List`, `Grid`, `Editor` and the rest are focusable by default,
and any element can opt in with `focusable: true` (a `Box`, for example) or
opt out with `focusable: false`. The first focusable is focused on the first
commit.

Give an element a stable name with `focusKey`:

```tandem
TextInput({
  focusKey: "email",
  value: email,
  onChange: (next: string): void => setEmail(next),
})
```

- **Tab** and **Shift-Tab** move the focus forward and back through the
  focusables in tree order, wrapping at both ends. The runtime handles them
  before the focused widget sees the key.
- **Enter** activates the focused element. A `Button` runs its `onClick`, a
  `TextInput` submits, a `KeyedList` or `List` activates its selection, and any
  other focusable element runs its `onActivate` prop (or its `onClick` when
  there is no `onActivate`).
- **A click** focuses the deepest focusable under the pointer before the click
  handler runs, so clicking a field lets you type into it immediately.
- **A focus ring** is drawn one cell around the focused element's rectangle in
  the theme's `borderFocused` style. It is skipped when the element touches the
  screen edge and the border would overwrite a neighbour. Pass
  `createApp(App, { focusRing: false })` to turn the automatic ring off.
- **Focus survives a re-render**: the runtime rebuilds the focusable list from
  the tree on every commit and restores the widget with the same `focusKey`
  (or the same keyed path when there is no explicit `focusKey`). If the focused
  element unmounts, the focus is dropped rather than migrating to a neighbour,
  and the ring disappears; the next Tab starts at the top (Shift-Tab at the
  bottom).

Two exports let a component or a handler move focus by name:

```tandem
focusByKey(app, "email");       // true when a focusable with that key exists
const current = focusedKeyOf(app); // "" when nothing is focused
```

`focusByKey` returns `false` and leaves the current focus in place for an
unknown key. `focusedKeyOf` reports the explicit `focusKey` when the element
has one, and the runtime's keyed path for an element without a name.

## Dialogs

`Dialog({ open, title, width, height, onClose }, children)` is declarative at
the call site and uses the existing `Modal` underneath: when `open` is true the
modal is pushed on the app's modal stack and its body is reconciled like any
other subtree; when it becomes false (or the node unmounts) it is popped.
Escape still closes it and calls `onClose`. Because a modal takes every event
while open, the imperative `app.openModal` / `app.toast` remain available for
anything the declarative tree does not cover.

## What stays underneath

Nothing is removed or renamed:

- `Buffer`, `Screen`, `Style`, `rgb`/`ansi`, `Text`, `Panel`, `Stack`,
  `ListView`, `InputField`, `Table`, `Tabs`, `TextArea`, `Scroll`, `LogPane`,
  `Modal`, `Confirm`, `Toast`, `FocusRing`, `Theme`, layout functions and
  `App` are all still exported from `bell` with the same behaviour.
- A declarative tree can contain a raw `Widget` through the `Use` escape hatch
  (`Use({ widget: myWidget, grow: true })`), and a component can reach the
  low-level `App` through `useApp()`.
- The frame budget, timers, terminal restore and the diffing writer are
  untouched. An idle declarative program is still silent: a frame is drawn only
  when state changed or a timer asked for one.

## Limits

- No JSX and no compiler change: an element is a function call, so a missing
  parenthesis is a Tandem syntax error, not a template error.
- Hooks follow call order; a hook inside an `if`, a loop or a callback is not
  supported (same rule as React).
- A component returns one element; use `Column`/`Row` to group siblings. A
  `Dialog` still lives on the app's modal stack, not in the layout flow.
- The runtime re-renders all components on every state change. It reuses host
  widgets and diffs the grid; it does not implement memoisation yet.
- Tandem has no `typeof` in the version bell targets, so `useEffect` treats
  any non-null return as its cleanup function; effects return a function or
  nothing.
