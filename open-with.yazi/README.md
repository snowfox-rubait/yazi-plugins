# open-with.yazi — user manual

"Open With" for [Yazi](https://yazi-rs.github.io) using the real
**GTK AppChooserDialog** — the same dialog file managers show, fed by
the system mimeapps registry (the data behind `gio mime`). No
dependency on Folio or any other file manager; defaults set here apply
system-wide.

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:open-with
```

## Requirements

- `python-gobject` and `gtk4` (Arch packages of the same names).
- A graphical session (Wayland/X11) — the dialog inherits
  `WAYLAND_DISPLAY`/`DISPLAY` from Yazi's environment.

## Keybinds

```toml
[[mgr.prepend_keymap]]
on = ["O"]
run = "plugin open-with"
desc = "Open with... (GTK app chooser)"

[[mgr.prepend_keymap]]
on = ["<A-O>"]
run = "open --interactive"
desc = "Open with... (Yazi native picker)"
```

`O` is the GTK chooser (all registered apps); `<A-O>` keeps Yazi's
native picker, which lists only Yazi opener rules for the file's
detected type, not every installed app. Enter/`o` are unchanged.

## Usage

Select files (else hovered), press `O`, pick an app. The dialog is
based on the **first** file's content type; the chosen app launches
with **all** files. Current default is shown first; tick "Set as
default for … files" before confirming to record the chosen app as the
new default in the mimeapps registry (`set_as_default_for_type`) —
system-wide, not just in Yazi. Cancel/close exits quietly. Yazi does
not block while the dialog is open; launch failures are reported in a
GTK alert dialog, never silently.

## Behavior details

- Content type is **sniffed from file bytes**, so a misnamed file
  (e.g. PNG data in `pic.haw`) still offers image applications.
- Unknown types (`application/octet-stream`) show a broad app list.
- Directories offer file managers (`inode/directory`).
- Choosing an app launches it with every selected file as arguments.

## Gotchas

- The browser/file-selection dialog is a different mechanism
  (`xdg-desktop-portal` FileChooser); this plugin is only the app
  chooser. There is no external command that summons a file manager's
  own app-chooser dialog — hence this helper.
- If a chosen app then fails on a misnamed extension (it trusts the
  name, not the content), rename the file to the correct extension.
- Optional companion `yazi.toml` rule (author's dotfiles): a fallback
  opener rule offering Open/Edit/Reveal for files no default rule
  matches, so native `<A-O>`/Enter still has sane choices for unknown
  extensions:

  ```toml
  [[open.append_rules]]
  url = "*"
  use = ["open", "edit", "reveal"]
  ```

## Files

- `main.lua` — Yazi glue: collects targets, spawns the helper and
  waits for it in the async context (returning immediately gets the
  child killed with the plugin task and no dialog appears — the same
  trap as drag-drop's ripdrag popup).
  Helper path is resolved via the standard install location
  (`$XDG_CONFIG_HOME/yazi/plugins/open-with.yazi/`), not Lua's `debug`
  library (Yazi's sandbox does not expose it).
- `appchooser.py` — PyGObject/Gtk4 dialog + launch
  (`appchooser.py --self-test` checks content-type guessing headlessly).

## Troubleshooting

- **No dialog appears** — check `python-gobject`/`gtk4` are installed
  and Yazi was launched from a graphical session (display env present).
  On an old plugin version this was the detached-spawn bug above;
  update and restart Yazi (a running instance keeps old plugin code).
- **App missing from the list** — it is not registered for that content
  type in the mimeapps registry; check `gio mime <type>`. Registering
  is a desktop-file concern, outside this plugin.
- **Default did not stick** — the set-as-default checkbox must be
  ticked before confirming; verify with `gio mime <type>`.
