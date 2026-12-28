# drag-drop.yazi

Drag files out of and into [Yazi](https://yazi-rs.github.io) via
[ripdrag](https://github.com/nik012003/ripdrag).

A terminal cannot be a Wayland drag source, so ripdrag's small popup
window is the drag handle: **keybind → popup → drag**. There is no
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
  popup (`-x` exits after first drop, `-a` drag-all handle). Drag into a
  browser upload, chat app, GUI file manager, editor. The receiving app
  (and modifier keys) decides copy vs move — Yazi has no say.
- **Drag in** (`<D`): drop-target popup; drop files from a GUI app, then
  pick copy / move / cancel. Lands in Yazi's current directory.
  Collisions are skipped and reported, never overwritten. Files already
  in the directory are skipped. Text/URL drops are ignored (paths only).
- Missing ripdrag: error notification with the install command, no crash.

## Limits

- Two-step flow, always. Popup is a real window; add a compositor rule
  to float/pin it if it tiles awkwardly (check its class after install,
  e.g. `hyprctl clients`).
- Filenames containing newlines: drag-out fine (argv), drag-in parsing is
  line-based and will mishandle them.
- Tested against Yazi 26.9.1.
