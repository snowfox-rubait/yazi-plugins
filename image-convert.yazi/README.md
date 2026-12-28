# image-convert.yazi — user manual

Convert images to another format in [Yazi](https://yazi-rs.github.io)
via ImageMagick (`magick`). Written in-house; replaces the upstream
`atareao/convert` plugin, which only accepted jpg/png/webp sources and
aborted the whole batch on the first name collision.

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:image-convert
```

## Requirements

- `magick` — Arch package `imagemagick`.

## Keybinds

```toml
[[mgr.prepend_keymap]]
on = ["C", "p"]
run = "plugin image-convert -- png"
desc = "Convert image(s) to PNG"

[[mgr.prepend_keymap]]
on = ["C", "j"]
run = "plugin image-convert -- jpg"
desc = "Convert image(s) to JPG"

[[mgr.prepend_keymap]]
on = ["C", "w"]
run = "plugin image-convert -- webp"
desc = "Convert image(s) to WebP"

[[mgr.prepend_keymap]]
on = ["C", "a"]
run = "plugin image-convert -- avif"
desc = "Convert image(s) to AVIF"

[[mgr.prepend_keymap]]
on = ["C", "c"]
run = "plugin image-convert -- custom"
desc = "Convert image(s) to custom format..."
```

All modes act on selected files, else the hovered file.

## Usage

- `C p` PNG · `C j` JPG · `C w` WebP · `C a` AVIF · `C c` custom
  extension (prompted, e.g. `tif`, `jxl`).
- Output lands next to the source with the extension swapped
  (`photo.jpeg` → `photo.jpg`).
- A summary notification reports converted / skipped (with reasons) /
  failed counts.

## Behavior

- Any source format `magick` can read (`.jpeg`, `.gif`, `.bmp`,
  `.tiff`, …); no extension whitelist. Files magick cannot read fail
  individually and are listed in the summary — the rest of the batch
  still converts.
- **Never overwrites**: existing destinations are skipped per file,
  never overwritten and never aborting the batch; files already in the
  target format and directories are skipped too.
- Only the **first frame/page** is converted (magick input `[0]`), so
  animated GIF/WebP and PDFs produce exactly one output file.
- JPG/WebP/AVIF use `-quality 90`. JPG flattens transparency onto a
  white background. Metadata is preserved (no `-strip`).

## Proof it really converted (not a rename)

Custom extensions are validated against `magick -list format` writable
formats: unknown extensions (e.g. `.haw`) are refused with nothing
written, instead of silently copying the source format under a new name
(`magick in.png out.haw` exits 0 writing PNG bytes — that is the bug
this guards against). Every output is verified with `magick identify`
and the summary reports e.g. `(JPEG verified)`; a format mismatch
deletes the output and reports failure. `file pic.jpg` showing JPEG is
the manual check.

## Limits

- First frame/page only (above); no resize/quality prompts — quality is
  fixed at 90.
- Bulk image *viewing* is out of scope by design: Yazi has no grid
  mode; use a GUI file manager for that.

## Troubleshooting

- **Custom extension refused** — magick cannot write that format. Check
  `magick -list format` for writable (`w`) entries.
- **Everything skipped** — targets already exist or sources are already
  in the target format; the summary lists the reason per file.
- **SVG preview broken in Yazi** (`Failed to start 'resvg'`) — unrelated
  to this plugin; Yazi's SVG previewer shells out to `resvg`
  (`pkexec pacman -S resvg`).
