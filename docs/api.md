# The bell API

Everything a program can call, by module. The surface grows one unit at a time,
and this document is the record: if a call is not here, it is not public.

The declarative layer comes first and is the surface to write a program
against. Everything after it — the `App` loop with `app.onFrame`/`app.onKey`,
`Screen`, `Buffer`, layout, widgets and events — is the low-level layer the
declarative runtime is built on; it remains public and unchanged, and a
declarative program reaches it through `useApp()` and `Use`.

```tandem
import { … } from "bell";
```

## Declarative layer (`src/element.tdm`, `src/declarative.tdm`)

A component is a function from props to an `Element`. `createApp(root, options?)`
returns the ordinary `App` and runs the root component; pass `theme` in
`options` to theme the whole tree. `component(body)` wraps a child component so
it gets its own hook frame.

| Call | What it does |
|---|---|
| `Box`, `Row`, `Column` | `(props?, children?)` → a framed box, a row and a column. Children may be an element, an array, or arrays with nullish gaps. `grow`, `size`, `padding`, `gap`, `title`, `border`, `align`, `wrap`, colour and attribute props. |
| `Label`, `Rule`, `Gap` | Text, a horizontal rule (optional `label`), empty space. |
| `Button` | Focusable; `text`, `onClick`, `disabled`. Return or space activates it. |
| `TextField`, `TextInput`, `Editor` | Controlled input: `value`, `placeholder`, `masked`, `wrap`, `onChange`/`onchange`, `onSubmit`/`onsubmit`. `TextInput` is the explicit single-line field with editing keys and a visible cursor. |
| `MultiSelectList` | `keys`, `items`, `active`, `selection`, `size`, `onSelect(activeKey)`, `onSelectionChange(keys)`, `onActivate(key)`; Space/click toggles, Shift+arrows/click selects a range by key. |
| `TextAreaInput`, `Editor` | Controlled multi-line text: `value`, `wrap`, `size`, `focusKey`, `onChange`; wrapping and cursor movement through the `TextArea` widget. |
| `TabsView` | `(props, children)` → tab bar and content: `keys`, `titles` (or `labels`), `active` key, `onChange(key)`; children line up with `keys`, only the active tab's child is mounted; left/right/Home/End and bar clicks switch tabs. |
| `SplitPane` | `(props, children)` → two panes and a one-cell divider: `orientation` (`"horizontal"` side by side, `"vertical"` stacked), `split` (first pane cells, clamped by `minFirst`/`minSecond`, unset is half), `step`, `onChange(split)`; arrows and Home/End resize while focused and the divider drags. |
| `List`, `KeyedList`, `DataTable`, `Grid`, `TabStrip` | `items`/`selected`/`onSelect`/`onActivate`, `keys`/`items`/`selected`/`onSelect`/`onActivate` (by key), virtual `rowCount`/`keyAt`/`itemAt`/`rowAt`/`onWindow`, `columns`/`rows`/`keys`/`widths`/`aligns`/`sortColumn`/`ascending`/`selected`/`onSelect`/`onActivate`/`onSort`, `columns`/`rows`/`widths`/`onSort`, `labels`/`active`/`onSelect`. |
| `Progress`, `Loader`, `Log`, `ScrollView` | `value`/`label`, `label`/`frame`, `lines`/`limit`, `contentRows`/`offset`/`onScroll`. |
| `LogView` | Pager over lines: `lines`, `follow` (keep the tail in view), `wrap` (reflow long lines), `query` (search; matches highlighted), `onFollowChange(follow)`, `onMatchChange(index, count)`, `onWindow(start, count)`. Keys: arrows/PageUp/PageDown/space/Home/End, `f` follow, `w` wrap, `n`/Shift+n next and previous match. |
| `DiffView` | Unified diff of `before` and `after` line lists: `context` (default 3), `follow`, `onWindow(start, count)`. Removed rows in `error`, added rows in `success`, inline changed spans in `selection`, `@@ -a,b +c,d @@` hunk headers in `accent`; windowing and scroll keys are `LogView`'s (no wrap). |
| `MarkdownView` | Markdown document from `markdown`/`text`: headings, wrapped paragraphs, bullet and numbered lists, styled fenced code blocks, blockquotes, inline bold/italic/code spans and rules, reflowed to the width; windowing and scroll keys are `LogView`'s, `onWindow(start, count)` reports the visible rows. |
| `TreeView` | Expandable nodes over the windowed rows: `nodes` (`{ key, label, hasChildren }` or `TreeItem`), `selected`, `expanded`, `loadChildren(key)` (lazy, cached), `onSelect(key)`, `onToggle(key, open)`, `onWindow(start, count)`. Keys: Up/Down/PageUp/PageDown/Home/End, Right/Left (l/h) expand, collapse and step in or out, Return/space toggle; click selects, marker click toggles. |
| `ComboBox` | A text field with an inline filtered list: `options`, `value`, `placeholder`, `maxRows` (default 6), `onChange(value)`, `onPick(value)`. Typing filters by case-insensitive substring and highlights the match in `accent`; the highlighted row starts with `▸ `, the hint row reads `N of M · Enter picks <label>` (or `no matches` / `no options` / `list closed · Down opens it`). Keys: Down/Up (j/k) move and reopen, Return picks, Escape closes; click picks a row, wheel scrolls. |
| `Dialog` | `open`, `title`, `width`, `height`, `onClose`, children on the app's modal stack. |
| `Use` | `widget` — put a low-level `Widget` in the tree. |
| focus props | `focusKey` names a focusable element; `focusable: true/false` opts any element in or out; `onActivate` runs on Enter for a non-widget focusable. Tab and Shift-Tab cycle in tree order, Enter activates, a click focuses the deepest focusable, and a focus ring is drawn in `theme.borderFocused`. `createApp(App, { focusRing: false })` turns the ring off. |
| `focusByKey(app, key)` | Move the focus to the focusable named by `focusKey`; `false` when no such focusable exists. |
| `focusedKeyOf(app)` | The current focus key, or `""` when nothing is focused. |
| `useKeymap(commands)` | Register `{ id, label, chord?, description?, context?, run }` commands for the calling component; unregister on unmount or change. `context` groups the command in the help overlay (`general` when omitted). |
| `registerCommand(app, command)` | Register or replace a command; returns its id. |
| `unregisterCommand(app, id)` | Remove one command. |
| `commandsOf(app)` | Snapshot of the current command list. |
| `dispatchChord(app, chord)` | Run the command bound to a chord; `false` when none matches. |
| `normalizeChord(chord)`, `chordOf(event)` | Canonical chord string from text or a key event. |
| `CommandPalette` | Component `({ open, onClose, title?, placeholder?, width?, height?, size? })`: dialog with a `TextInput` query and windowed `KeyedList` over the registered commands; filters as you type, Enter runs, Escape closes. |
| `ChordHints` | Component `({ commands?, separator?, dim? })`: footer line of `chord label` hints. |
| `HelpOverlay` | Modal panel of the registered key bindings grouped by `context`: chord column padded to the widest chord, then label and description. `open`, `hotkey` (default `?`), `title` (`Keys`), `width` (56), `height` (14), `commands` override, `onOpen()`, `onClose()`. Up/Down (j/k), PageUp/PageDown, space, Home/End and the wheel scroll through the pager's windowing; Escape closes; every key is swallowed while open. |
| `useForm({ initial, validate? })` | Returns a `FormState` controller for form values, errors, touched state and dirty tracking. |
| `Form({ form, onSubmit?, onExit?, submitLabel?, submitFocusKey? }, children)` | Wraps fields with a submit button; validates all before calling `onSubmit(values)`; Escape guards exit when dirty. |
| `FormField({ form, name, label?, focusKey?, placeholder? })` | Labelled `TextInput` bound to a form field with its error shown inline. |
| `required(message?)`, `minLength(n, message?)`, `email(message?)`, `all(validators)` | Validator builders for `useForm`. |
| `notify(app, message, severity?, durationMs?)` | Push a notification; returns its id. Severity `info`/`success`/`warning`/`error`, `0` duration sticky. |
| `notificationsOf(app)` | Snapshot of the notification queue. |
| `dismissNotification(app, id?)` | Remove one notification by id, or the newest when omitted. |
| `clearNotifications(app)`, `advanceNotifications(app, ms)`, `setNotificationDismissKey(app, chord)` | Empty the queue, drive the test clock, or choose the dismiss chord. |
| `NotificationStack({ maxVisible?, dismissKey? })` | Draw the newest visible notifications with severity icons and colours; optional global dismiss key. |
| `Activity({ label?, progress?, progressLabel?, frame?, interval?, auto? })` | Spinner plus optional progress bar driven by the animator tick. |
| `useAnimator(intervalMs?, auto?)` | Returns `{ frame, tick }`; auto drives via an app interval, otherwise the caller calls `tick()`. |
| `useState(initial)` | `[value, setValue]`; re-renders on a new value. |
| `useEffect(effect, deps?)` | Runs after the commit; deps control reruns; a returned function is the cleanup. |
| `useMemo(compute, deps)` | Cached value until a dep changes. |
| `useRef(initial)` | `{ current }`, survives renders without causing one. |
| `useApp()` | The low-level `App` behind the tree. |
| `statsOf(app)` | `{ created, updated, reused, removed, renders, effects }` for tests and diagnostics. |

Event props: `onClick`, `onKey(event)`, `onMouse(event)`, `onChange(value)`,
`onSubmit(value)`, `onSelect(index)`, `onActivate(index)`, `onSort(column,
ascending)`, `onScroll(offset)`, `onClose()`. See `docs/declarative.md` for the
reconciliation and key rules.

## `App` — the loop (`src/app.tdm`)

| Member | Type | What it does |
|---|---|---|
| `new App(options?)` | `App` | The terminal, a `Screen`, and the loop. `options` is `{ fps, mouse, paste, focus, kitty, truecolour, colour, terminal }`. |
| `app.run()` | `void` | Starts the terminal, runs until `quit()`, and restores the terminal on the way out — including on a thrown error. |
| `app.quit()` | `void` | Leaves the loop after the current frame. |
| `app.requestFrame()` | `void` | Says something changed. The loop draws at its next frame boundary. |
| `app.onFrame` | `((app: App) => void) \| null` | Draws one frame into `app.screen.buf`. The buffer is cleared before it is called. |
| `app.onKey` | `((app: App, event: KeyEvent) => boolean) \| null` | Answers `true` when it consumed the event. Tested before the default bindings (`ctrl-c` leaves). |
| `app.onResize` | `((app: App, cols: number, rows: number) => void) \| null` | Called when the terminal changed size, before the next frame. |
| `app.setTimeout(fn, ms)` | `number` | Runs `fn` once, after `ms`; answers a timer id. |
| `app.setInterval(fn, ms)` | `number` | Runs `fn` every `ms`; answers a timer id. |
| `app.clearTimer(id)` | `void` | Cancels a timer. |
| `app.fps` | `number` | Frame budget, 60 by default. A frame is never drawn more often than this. |
| `app.screen` | `Screen` | The frame being drawn. |
| `app.term` | `Terminal` | The terminal, and its capability record. |
| `app.cols`, `app.rows` | `number` | The frame's size in cells. |
| `app.stats()` | object | `{ frames, meanMs, maxMs, lastBytes, cells }` for the frames so far. |
| `app.quitOnCtrlC` | `boolean` | `true` by default: `ctrl-c` leaves the loop. |

`nowMs()` answers a monotonic millisecond clock (`os.hrtime`), which is what the
loop measures frames with.

## `Terminal` — modes and capability (`src/term.tdm`)

| Member | Type | What it does |
|---|---|---|
| `new Terminal(options?)` | `Terminal` | `{ mouse, paste, focus, kitty, truecolour, colour }`. Each defaults on. |
| `term.start()` | `boolean` | Raw mode, alternate screen, and the modes the terminal answered for. `false` when there is no tty. |
| `term.stop()` | `void` | Every mode off, cursor shown, terminal restored. Idempotent. |
| `term.write(bytes)` | `void` | Writes all of `bytes` to the terminal, or none of it. |
| `term.refreshSize()` | `boolean` | Re-reads the terminal's size; `true` when it changed. |
| `term.cols`, `term.rows` | `number` | The size as last read. |
| `term.mode` | `ColorMode` | What the terminal can be asked for. |
| `term.attached` | `boolean` | Whether there is a terminal behind the program. |
| `term.enableMouse(on)`, `term.enablePaste(on)`, `term.enableFocus(on)` | | Each mode on its own, for a program that wants one and not another. |
| `term.enableKitty()` | `boolean` | Asks the terminal for the Kitty keyboard protocol and enables it only if it answered. |

An exit handler and handlers for `SIGTERM`, `SIGHUP` and `SIGQUIT` restore the
terminal. A runtime panic is the one path Tandem code cannot hook, and the
runtime's own restore covers the alternate screen, the cursor, raw mode and the
pointer there.

## Layout (`src/layout.tdm`)

| Call | What it does |
|---|---|
| `fixed(cells)`, `flex(weight?)`, `fit()` | The three sizes. |
| `new Size(kind?, value?)` | `SizeKind.Fixed`, `.Flex`, `.Fit`. |
| `new Edges(top?, right?, bottom?, left?)` | `Edges.all(n)`, `Edges.symmetric(h, v?)`, `.horizontal`, `.vertical`. |
| `distribute(total, sizes, gap, measured)` | The lengths a list of sizes takes; the parts add up to the whole. |
| `arrange(rect, axis, sizes, gap, measured)` | The rectangles those lengths make, in order. |
| `place(rect, w, h, hAlign, vAlign)` | A box inside a rectangle, by alignment. `Stretch` takes the rectangle. |
| `inset(rect, edges)` | The rectangle with edges taken off, never negative. |
| `wrappedLines(text, cols)` | How text wraps: at spaces, breaking a word longer than the line, keeping blank lines. |
| `Axis`, `Align` | `Row`/`Column`, `Start`/`Center`/`End`/`Stretch`. |

## Widgets (`src/widget.tdm`)

A widget has a `rect`, a `margin`, `measure(maxW, maxH)` answering `[w, h]`,
`layout(rect)`, `render(buf)` and `handle(event)`, plus `focusable`,
`contains(x, y)` and `bounds`.

| Widget | What it does |
|---|---|
| `Text(text, style)` | Wraps, clips when `wrap` is off, and aligns inside its width (`align`). |
| `Panel(child?)` | A border (`border`, `borderStyle`, `title`), padding (`padded`), an optional background (`fillStyle`), and its child placed by `align`/`valign`. `contentRect()` is what the child got. |
| `Stack(axis)` | Children with sizes: `add(child, size)`, `gap`, `align`. Clicks route to the child whose rectangle holds the point. `leaves()` walks them in order. |
| `Spacer()` | Empty space that a layout can size. |
| `Divider(style)` | A horizontal rule, with an optional `label`. |

## Widgets

| Widget | What it does |
|---|---|
| `ListView(items)` | `selected`, `offset`, `select(i)`, `itemAt(x, y)`. Arrows/`j`/`k`, page keys, home/end, the wheel (3 rows a notch) and click. `onSelect`, `onActivate`. Scrolls the selection into view. |
| `KeyedListView(keys, items)` | `selectedKey`, `offset`, `selectKey(key)`, `selectIndex(i, notify)`, `setItems(keys, items)`, `setModel(rowCount, keyAt, itemAt)`, `selectedIndex()`, `selectedLabel()`, `itemAt(x, y)`. Same movement keys, wheel and click; `onSelect(key)`, `onActivate(key)`. Keeps the selected key across reorders and scrolls it into view. Windowed at a fixed 1-cell `rowHeight`: `totalRows()`, `viewportRows()`, `windowStart()`, `windowEnd()`, `windowCount()`, `maxOffset()`, `scrollTop()`, `scrollFraction()`, `onWindow(start, count)`. |
| `MultiSelectListView(keys, items)` | Extends `KeyedListView`: `selection`, `anchorKey`, `rangeBase`, `ranging`, `isSelected(key)`, `setSelection(keys)`, `toggleKey(key)`, `selectRange(key)`, `rowText(index)`, `onSelectionChange(keys)`. |
| `DataTableView(columns, rows)` | Extends `KeyedListView`: `keys`, `rows`, `columns`, `widths`, `aligns`, `sortColumn`, `ascending`, `setData(keys, rows)`, `setModel(rowCount, keyAt, rowAt)`, `rowOf(index)`, `requestSort(column)`, `columnWidths(total)`, `columnAt(x)`, `visibleRows`. Fixed two-row header, scrolling body over its rows, `onSelect(key)`, `onActivate(key)`, `onSort(column, ascending)`, inherited window metrics; `s` toggles the sort. |
| `InputField(value?, placeholder?)` | `value`, `cursor`, `anchor`, `insert(text)`, `selectAll()`, `display()`. Typing and paste insert; left/right/home/end (shift extends), ctrl-left/right by word, ctrl-a, ctrl-u, ctrl-k, ctrl-w, backspace, delete, return → `onSubmit`. `masked` shows one dot per character. |
| `Table(columns, rows)` | `widths` (0 = flexible), `selected`, `offset`, `sortColumn`, `ascending`, `requestSort(column)` → `onSort(column, ascending)`, `columnWidths(total)`, `columnAt(x)`, `visibleRows`, `contentRows`, `scrollOffset`, `select(row)`, `scrollIntoView()`. Renders the header with ▲/▼ inside the column's own width, a rule, and rows. A box narrower than its columns shrinks them in proportion and keeps a cell for each flexible column. A resize puts the selection back on screen. `onSelect`, `onActivate`, header click sorts, wheel and keys scroll. |
| `Tabs(labels)` | `active`, `select(i)`, `onSelect`. Left/right/`h`/`l`/home/end, click. A strip that does not fit is elided with `…`. |
| `Spinner(label?)` | `advance()` moves it one frame; the caller ticks it. |
| `ProgressBar(value?, label?)` | `value` 0..1 (clamped), `label`, `showPercent`. |
| `TextArea(text?)` | `text`, `row`, `col` (code points), `offset`, `wrap`, `rows()`, `chunks(width)`, `cursorChunk(chunks)`, `ensureVisible()`, `setText(text)`, `insert(text)`, `newline()`, `backspace()`, `deleteForward()`, `moveLeft/Right/Up/Down()`, `home()`, `end()`. Typing and paste insert (a pasted newline starts a row); a row longer than the box wraps into visual rows, and up/down walk those keeping the screen column. The offset follows the cursor and never moves further than it must. `onChange(value)`. |
| `Scroll(child?)` | `offset`, `contentRows`, `bar`, `pageRows`, `maxOffset`, `needsBar`, `childRows()`, `syncFromChild()`, `scrollTo(n)`, `scrollBy(n)`, `onScroll(offset)`. Lays its child out beside the bar column, draws the scrollbar (`█` thumb, `│` track) and moves the offset on arrows/`j`/`k`/page keys/home/end and the wheel (3 rows a notch). It reads `contentRows`/`scrollOffset` off the child (every `Widget` answers 0 unless it scrolls), so `new Scroll(table)` needs no wiring; `onScroll` pushes the viewport's offset down, and a child that moved on its own keys is followed on the next render. |
| `LogPane(limit?)` | `add(text, style)`, `info`, `warn`, `error`, `scrollBy(n)`, `toBottom()`, `follow`. Scrolls with the wheel/page keys; a new line follows only while the reader is at the bottom. |
| `Modal(title, body?)` | `placeIn(screen)`, `open`, `focus` ring of its own, `close()` (→ `onClose`). `app.openModal(m)`, `app.closeModal()`, `app.modal`. Traps every event. |
| `Confirm(title, message)` | `onAnswer(yes)`; `y`/`n`/return/escape, ←/→ or tab to choose, or a click on the buttons. |
| `Toast(text, style?, ttl?)` | `app.toast(text, ms?)`; sits in a corner, expires on its own, takes no input. |
| `FocusArea(children)` | A vertical stack a modal can walk its ring over. |
| `Theme` | `Theme.dark()`, `Theme.light()`, `Theme.mono()`, `Theme.vivid()`; fields `text`, `dim`, `heading`, `border`, `borderFocused`, `title`, `selection`, `header`, `accent`, `success`, `warning`, `error`, `placeholder`, `surface`. |
| `FocusRing(items)` | `set(items)`, `next()`, `prev()`, `focus(widget)`, `clear()`, `current`, `size`, `handle(event)` (tab/shift-tab only). |
| `drawFocusRing(buf, rect, style)` | Draw the border `style` around `rect` grown by one cell when the outer rectangle fits in the buffer. |
| `CommandRegistry` | `register(command)`, `unregister(id)`, `list()`, `findById(id)`, `match(chord)`, `handle(event)` for the per-app keybinding registry (`src/keymap.tdm`). |
| `NotificationQueue` | `add(message, severity, durationMs)`, `list()`, `count()`, `latest()`, `dismiss(id)`, `dismissLatest()`, `clear()`, `advance(ms)`, `dismissChord`, `onChange` (`src/notify.tdm`). |
| `FormState` | `get(field)`, `set(field, value)`, `errorOf(field)`, `hasError(field)`, `validateField(field)`, `validateAll()`, `submit(cb)`, `isDirty()`, `reset()`, `valuesCopy()`, `requestExit(action)`, `cancelExit()`, `confirmExit()`, `values`/`errors`/`touched`/`submitted`/`exitPending` (`src/form.tdm`). |

`App` also has `root` (a screen the loop lays out and renders for you),
`focus` (the ring over `leavesOf(root)`), `openModal`, `closeModal`, `modal`,
`toast` and `theme`. Dispatch order: modal → `onEvent` → the focused widget →
the focus ring → the root → `onKey` / `onMouse` / `onPaste` / `onFocus`.

## Events (`src/input.tdm`)

An `Event` has `kind` (`EventKind`), and then only the fields its kind uses:
`name`, `text`, `ctrl`, `alt`, `shift`, `repeat`, `release`; `x`, `y`, `button`,
`action`, `wheel`; `cols`, `rows`; `focused`; `raw`.

| Kind | Carries | From |
|---|---|---|
| `EventKind.Key` | `name` (`"a"`, `"space"`, `"return"`, `"up"`, `"pageup"`, `"f1"`, `"escape"`), `ctrl`, `alt`, `shift`, `repeat`, `release` | a key that is a command rather than a character |
| `EventKind.Text` | `text` | a character (or a run of them) that inputs text |
| `EventKind.Mouse` | `x`, `y` (cells, from zero), `button` (0 left, 1 middle, 2 right), `action` (`"press"`, `"release"`, `"move"`, `"wheel"`), `wheel` (+1 up, −1 down) | SGR pointer reporting |
| `EventKind.Paste` | `text` | everything between the bracketed-paste markers, as one event |
| `EventKind.Resize` | `cols`, `rows` | the terminal changed size |
| `EventKind.Focus` | `focused` | the window was left or re-entered |

| Call | What it does |
|---|---|
| `new Input()` | The decoder: paste state, and the sequences `tui` does not name. |
| `input.ingest(tuiEvent)` | One runtime event, as the bell events it means (`Event[]`). |
| `input.drain()` | Everything already buffered, then stops. |
| `parseSequence(bytes)` | One complete escape sequence as an event, or `null`. Exported for a program that reads its own bytes. |
| `event.toString()` | `key(up+ctrl)`, `text("a")`, `mouse(press 0 9,4)`, `paste(15 chars)`, `resize(60x14)`, `focus(in)`. |

`App` dispatches, in this order: `onEvent`, then `onKey` (keys and text),
`onMouse`, `onPaste`, `onFocus` — each answering `true` when it consumed the
event. `ctrl-c` leaves the loop before any of them unless `quitOnCtrlC` is
false.

## `Screen` — a frame into bytes (`src/render.tdm`)

| Member | Type | What it does |
|---|---|---|
| `new Screen(cols, rows, mode?)` | `Screen` | Two grids: the frame being drawn, and the one the terminal has. |
| `screen.buf` | `Buffer` | The frame being drawn. |
| `screen.render()` | `string` | The bytes that turn the last frame into this one; `""` when nothing changed. |
| `screen.cursor(x, y)` | `void` | Puts the cursor there on the next frame. |
| `screen.hideCursor()` | `void` | Hides it. |
| `screen.resize(cols, rows)` | `void` | Resizes both grids and repaints everything. |
| `screen.invalidate()` | `void` | Forces a full repaint. |
| `screen.clear()` | `void` | Blanks the frame. |
| `screen.text()` | `string` | The frame as plain text, for a case or a headless run. |
| `screen.lastBytes`, `screen.lastCells` | `number` | What the last frame cost. |

## `Buffer` and `Rect` — the grid (`src/buffer.tdm`)

| Member | Type | What it does |
|---|---|---|
| `new Buffer(cols, rows)` | `Buffer` | A grid of blank cells. |
| `buf.set(x, y, text, fg?, bg?, attrs?)` | `number` | Writes `text` from `(x, y)`; answers the column after it. Wide glyphs, combining marks and clipping included. |
| `buf.setStyled(x, y, text, style)` | `number` | The same, with a `Style` (which can carry a hyperlink). |
| `buf.setPadded(x, y, text, cols, style)` | `void` | Writes `text` and gives the whole `cols`-wide span the background. |
| `buf.fill(rect, fg?, bg?, attrs?)` | `void` | Blanks a rectangle in a colour. |
| `buf.paint(rect, fg, bg, attrs)` | `void` | Restyles a rectangle without changing its characters. |
| `buf.clear(fg?, bg?)` | `void` | Every cell blank. |
| `buf.get(x, y)` | `string` | One cell (`""` is a wide glyph's second column). |
| `buf.lines()`, `buf.text()` | `string[]`, `string` | The frame as text. |
| `buf.blit(src, rect)` | `void` | Copies another buffer's rectangle in. |
| `buf.resize(cols, rows)` | `void` | Resizes, keeping what still fits. |
| `buf.cols`, `buf.rows` | `number` | Size in cells. |
| `new Rect(x, y, w, h)` | `Rect` | A rectangle. `right`, `bottom`, `empty`, `contains(x, y)`, `inset(n)`, `insetTo(l, t, r, b)`, `intersect(other)`. |
| `drawBorder(buf, rect, set, style, title?)` | `void` | A frame around a rectangle, with an optional title in its top edge. |
| `BORDER_SINGLE`, `BORDER_ROUND`, `BORDER_DOUBLE`, `BORDER_HEAVY`, `BORDER_NONE` | `BorderSet` | The box-drawing sets. |

## Colour and style (`src/color.tdm`)

| Call | What it does |
|---|---|
| `rgb(r, g, b)` | A 24-bit colour as a cell value. |
| `ansi(index)` | A palette colour (0–255) as a cell value. |
| `COLOR_DEFAULT` | The terminal's own default. |
| `new Style(fg?, bg?, attrs?, link?)` | A cell's whole look. `Style.make(fg, bg, attrs?)`, `Style.plain()`, `withFg`, `withBg`, `withAttrs`, `withLink`, `copy`, `equals`. |
| `attrsOf("bdiurs")` | Bold, dim, italic, underline, reverse, strike-through. |
| `ATTR_BOLD`, `ATTR_DIM`, `ATTR_ITALIC`, `ATTR_UNDERLINE`, `ATTR_REVERSE`, `ATTR_STRIKE` | The attribute bits. |
| `sgr(fg, bg, attrs, mode)` | The escape that states a cell's whole look. |
| `detectMode()` | The `ColorMode` a terminal can be asked for, from its environment. |
| `toAnsi256(colour)`, `toBase16(colour)` | The nearest colour on a smaller palette. |
| `ColorMode` | `True`, `Ansi256`, `Ansi16`, `None`. |

## Display width (`src/width.tdm`)

| Call | What it does |
|---|---|
| `charWidth(ch)`, `textWidth(text)` | Columns, from the same rule the terminal uses. |
| `clip(text, cols)` | The longest prefix that fits, cut at a glyph boundary. |
| `clipWithEllipsis(text, cols, mark?)` | The same, with `…` when something was hidden. |
| `padTo(text, cols, align?)` | `"left"`, `"right"` or `"center"`. |
| `spaces(n)`, `codePoints(text)` | |
