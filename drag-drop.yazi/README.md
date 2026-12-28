# drag-drop.yazi

Drag files out of and into [Yazi](https://yazi-rs.github.io):
out via [ripdrag](https://github.com/nik012003/ripdrag), in via a small
GTK drop target (`droptarget.py`, python-gobject + gtk4).

A terminal cannot be a Wayland drag source, so a small popup window is
the drag handle: **keybind → popup → drag**. There is no
dragging rows directly out of Yazi, and no drag between Yazi folders
(yank/paste stays the way).

## Install

```sh
ya pkg add snowfox-rubait/yazi-plugins:drag-drop
# requirement (Arch AUR):
yay -S ripdrag
```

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

## Behavior

- **Drag out** (`<d`): selected files, else hovered, appear in a ripdrag
  popup. **Grab the "Drag All Items" bar (or a file row) in the popup,
  drag to the target app, release.** `-x` exits after first drop, `-a`
  drag-all handle, click-to-open disabled so clicks don't steal the
  drag. The receiving app (and modifier keys) decides copy vs move —
  Yazi has no say.
- **Drag in** (`<D`): GTK drop-target popup ("Drop files or images
  here"). Drop files from a GUI file manager, **or drag an image from a
  browser** — anything without a local file path is handled, in
  priority order: file paths, image data (saved as `dropped-image.*`),
  direct image URL (`text/uri-list` / Firefox `text/x-moz-url`), the
  `<img>` src from `text/html`, then a plain-text URL. Google Images /
  Bing wrapper URLs are unwrapped (`imgurl=` / `mediaurl=`) to the real
  image; downloads use a browser user-agent, follow redirects, are
  capped at 25MB, and must actually be images (an HTML page URL is
  rejected with the reason, not saved). Then pick copy / move / cancel
  in Yazi; lands in the current directory. Collisions are skipped and
  reported, never overwritten. Files already in the directory are
  skipped. Failures notify with the reason (e.g. download HTTP status)
  and are logged with the offered mime types to
  `~/.cache/yazi-drag-drop.log` — check there first if a browser drag
  does nothing. If python-gobject/gtk4 is missing it falls back to
  `ripdrag --target` (files only — browser image drags offer image
  data/URL, not local files, so ripdrag alone cannot catch them).
- Missing ripdrag (drag out): error notification with the install
  command, no crash.

## Limits

- Two-step flow, always. Popups are real windows; float/pin them with a
  compositor rule. Classes: `it.catboy.ripdrag` (out),
  `org.snowfox.yazi-drag-drop` (in). Hyprland/Omarchy:
  `o.window("^(it\\.catboy\\.ripdrag|org\\.snowfox\\.yazi-drag-drop)$", { float = true, center = true, pin = true })`
- Filenames containing newlines: drag-out fine (argv), drag-in parsing is
  line-based and will mishandle them.
- Tested against Yazi 26.9.1.
