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

Press `<D`: a compact GTK popup ("Drop files, images, or text here")
appears.
Drop onto it, then pick copy / move / cancel in Yazi; files land in
the current directory. Collisions are skipped and reported, never
overwritten; files already in the directory are skipped.

Policy: **accept everything except URLs** — no `.url` shortcut files,
no saved web pages; everything else saves. In priority order:

| Dropped | Result |
|---|---|
| Local files (file manager) | Copied/moved as-is |
| Image data (browser image drag) | Saved as `dropped-image.*` |
| Image URL (`text/uri-list` / Firefox `text/x-moz-url`, `<img>` src from `text/html`) | Downloaded and saved; Google Images / Bing wrappers unwrapped (`imgurl=` / `mediaurl=`) |
| Direct file URL (link to a pdf/zip/etc.) | Downloaded and saved under its real filename (`Content-Disposition`, else URL name; extension from content type if missing). `<a href>` anchors inside the dropped HTML are tried before the page URL — dragging a file link on GitHub offers the page as the URL and the file only as an anchor; GitHub `blob/` links also try their `raw.githubusercontent.com` form (public repos) |
| Plain text selection | Saved as `dropped-text.txt` |
| Page link / web page URL | **Rejected** — notification "page links not saved", nothing written |

A URL is only a means to fetch a file: downloads use a browser
user-agent, follow redirects, and are capped at 25MB. If the response
is an HTML page, it was a page link and is refused (an `<img>` or
file `<a href>` found in the same drop still saves — image URLs run
first, then anchors, then the page URL; a rejection doesn't stop
the chain). Failures
notify with the reason (e.g. download HTTP status) and are logged
with the offered mime types and chosen kind to
`~/.cache/yazi-drag-drop.log` — check there first if a browser drag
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
- Drag-in downloads are capped at 25MB. Page links are rejected by
  design (see policy table); direct file links download.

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
