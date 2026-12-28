# exif-metadata.yazi — user manual

View, edit, and strip file metadata in [Yazi](https://yazi-rs.github.io)
via `exiftool`. Metadata lives inside the file (EXIF/XMP) — this is the
tags/descriptions mechanism; there is no separate tag database.

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:exif-metadata
```

## Requirements

- `exiftool` — Arch package `perl-image-exiftool`
  (`pkexec pacman -S perl-image-exiftool`). Until installed, the plugin
  notifies with that exact command instead of failing silently.
- `less` for the view pager.

## Keybinds

```toml
[[mgr.prepend_keymap]]
on = ["M", "v"]
run = "plugin exif-metadata -- view"
desc = "View metadata (exiftool pager)"

[[mgr.prepend_keymap]]
on = ["M", "e"]
run = "plugin exif-metadata -- edit"
desc = "Edit metadata field (exiftool)"

[[mgr.prepend_keymap]]
on = ["M", "g"]
run = "plugin exif-metadata -- strip-gps"
desc = "Strip GPS metadata"

[[mgr.prepend_keymap]]
on = ["M", "x"]
run = "plugin exif-metadata -- strip-all"
desc = "Strip ALL metadata"
```

All modes act on selected files, else the hovered file.

## Usage

- `M v` — view: full exiftool output in a `less` pager. Works for any
  file, including ones exiftool cannot write.
- `M e` — edit one field: Title, Description, Artist/Author, Copyright,
  DateTimeOriginal, Keywords, Comment, or a custom tag name. An empty
  value deletes the tag.
- `M g` — strip GPS tags only (confirm dialog first).
- `M x` — strip ALL embedded metadata (confirm dialog first).

## Policy and safety

- Every write uses `-overwrite_original`: exiftool does **not** leave
  `<file>_original` backups littering folders. That also means edits and
  strips are **not undoable** — keep a copy if unsure. (Change the flag
  in `main.lua` if you want backups back.)
- Edit/strip refuse files whose extension is not a known
  exiftool-writable type (jpg/png/tiff/webp/mp4/pdf/…), so metadata is
  never written into misnamed files (e.g. PNG bytes named `.haw`). The
  refusal message is the guard working, not a bug. View is unrestricted.

## Limits and gotchas

- Strip-all removes *embedded* metadata. The `File Modification/Access/
  Inode Change Date/Time` lines exiftool shows are filesystem
  timestamps, not embedded tags, so they remain — every file on disk has
  them and they do not travel with the file content. Modification/access
  times can be normalized with `touch -d`; inode change time cannot be
  set by anyone (the kernel updates it on any metadata change, including
  the strip itself).
- A 0-byte or unknown-type file cannot be edited/stripped; exiftool
  itself reports e.g. "File is empty".

## Troubleshooting

- **"Install exiftool" notification** — run the command it shows:
  `pkexec pacman -S perl-image-exiftool`, then retry (no Yazi restart
  needed for the binary, restart if binds changed).
- **Edit/strip refused** — the extension is not exiftool-writable, or
  the file is empty/misnamed. Check with `M v` or `file <name>`; rename
  to the correct extension first.
- **File looks unusable after metadata work** — historically this was a
  misnamed file (PNG bytes under an unknown extension) with exiftool not
  even installed, so no write had run. Verify content type before
  blaming the strip.
