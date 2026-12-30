# drag-drop.yazi — user manual

Drag files out of and into [Yazi](https://yazi-rs.github.io): out via
[ripdrag](https://github.com/nik012003/ripdrag), in via a small GTK
drop target (`droptarget.py`, python-gobject + gtk4).

A terminal cannot be a Wayland drag source, so a small popup window is
the drag handle: **keybind → popup → drag**. There is no dragging rows
directly out of Yazi, and no drag between Yazi folders (yank/paste
stays the way).

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:drag-drop
# requirement (Arch AUR):
yay -S ripdrag
```

## Requirements

- `ripdrag` for drag-out (Arch AUR; missing = error notification with
  the install command, no crash).
- `python-gobject` + `gtk4` for the drag-in helper. If missing, drag-in
  falls back to `ripdrag --target` (files only — see Limits).
- A graphical session.

## Keybinds

`<` (Shift+comma) is unbound in Yazi's defaults; comma itself is the
native sort prefix and is deliberately not used.

```toml
[[mgr.prepend_keymap]]
on = ["<", "d"]
run = "plugin drag-drop -- out"
desc = "Drag out (ripdrag)"

[[mgr.prepend_keymap]]
on = ["<", "D"]
run = "plugin drag-drop -- in"
desc = "Drag in here (ripdrag)"
```

## Drag out (`<d`)

Select files (else hovered), press `<d`: a compact ripdrag popup
appears. **Grab the "Drag All Items" bar (or a file row) in the popup —
not the window titlebar, that just moves the window — drag to the
target app (browser upload, chat, file manager, editor), release.**
The popup closes after the first drop (`-x`); click-to-open is
disabled so clicks don't steal the drag. The receiving app (and
modifier keys) decides copy vs move — Yazi has no say.

Implementation note: the plugin must wait for ripdrag in its async
context; returning immediately gets the spawned child killed with the
plugin task and the popup never appears. Yazi stays usable meanwhile.

## Drag in (`<D`)

Press `<D`: a compact GTK popup ("Drop files or images here") appears.
Drop onto it, then pick copy / move / cancel in Yazi; files land in
the current directory. Collisions are skipped and reported, never
overwritten; files already in the directory are skipped.

Anything without a local file path is handled, in priority order:
file paths, image data (saved as `dropped-image.*`), direct image URL
(`text/uri-list` / Firefox `text/x-moz-url`), the `<img>` src from
`text/html`, then a plain-text URL. So dragging an image straight from
a browser (Zen/Firefox, Google Images results included) works: Google
Images / Bing wrapper URLs are unwrapped (`imgurl=` / `mediaurl=`) to
the real image; downloads use a browser user-agent, follow redirects,
are capped at 25MB, and must actually be images (an HTML page URL is
rejected with the reason, not saved). Failures notify with the reason
(e.g. download HTTP status) and are logged with the offered mime types
to `~/.cache/yazi-drag-drop.log` — check there first if a browser drag
does nothing.

## Limits

- Two-step flow, always. Popups are real windows; float/pin them with a
  compositor rule. Classes: `it.catboy.ripdrag` (out),
  `org.snowfox.yazi-drag-drop` (in). Hyprland/Omarchy:
  `o.window("^(it\\.catboy\\.ripdrag|org\\.snowfox\\.yazi-drag-drop)$", { float = true, center = true, pin = true })`
  (check live classes with `hyprctl clients`).
- Filenames containing newlines: drag-out fine (argv), drag-in parsing
  is line-based and will mishandle them.
- Without python-gobject/gtk4, drag-in falls back to
  `ripdrag --target`, which only accepts local file paths — browser
  image drags offer image data/URL, not local files, so ripdrag alone
  cannot catch them.
- Drag-in downloads are image-only by design (25MB cap); arbitrary URL
  drops are rejected with the reason.

## Troubleshooting

- **`<d` popup never appears** — ripdrag missing (notification shows
  the install command) or an old plugin version that returned before
  ripdrag opened. Update and restart Yazi.
- **Drag-in popup doesn't catch a browser image** — read
  `~/.cache/yazi-drag-drop.log`: it records the offered mime types,
  what was chosen, and the download host/status/error.
- **Popup lands tiled/huge** — add the compositor float/center/pin
  rule above and reload the compositor.
- **Copy vs move surprise on drag-out** — the receiving app decides;
  check its modifier-key conventions.

Zen offers the MOVE drag action for image/URL drags (verified in log, actions=2); the drop target accepts COPY|MOVE|LINK and finishes preferring COPY so file managers do not delete sources. A target whose action mask does not intersect the offered actions sees hover-accept but never receives the drop.
