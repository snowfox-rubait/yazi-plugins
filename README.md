# yazi-plugins

Custom [Yazi](https://yazi-rs.github.io) plugins by snowfox-rubait,
written in-house (no upstream plugin dependencies). Developed and tested
against Yazi 26.9.1; the Yazi Lua API changes between releases, so pin
or expect updates on upgrade.

Each plugin's README is its user manual: install, requirements,
keybinds, usage walkthrough, safety behavior, limits, troubleshooting.

| Plugin (manual) | What | Requirements | Install |
|---|---|---|---|
| [pattern-rename](pattern-rename.yazi/README.md) | Batch rename by pattern (numbering/prefix/suffix/find-replace/case/extension), complementing native `r`. | none (pure Lua) | `ya pkg add snowfox-rubait/yazi-plugins:pattern-rename` |
| [exif-metadata](exif-metadata.yazi/README.md) | View/edit/strip file metadata via exiftool. | `exiftool` (Arch: `perl-image-exiftool`), `less` | `ya pkg add snowfox-rubait/yazi-plugins:exif-metadata` |
| [image-convert](image-convert.yazi/README.md) | Convert images via ImageMagick, any readable source format, identify-verified output. | ImageMagick (`magick`) | `ya pkg add snowfox-rubait/yazi-plugins:image-convert` |
| [gvfs-mounts](gvfs-mounts.yazi/README.md) | Mount/unmount/jump GVFS locations (SMB/NFS/SFTP/MTP/encrypted drives) via `gio`, Avahi discovery. | `gvfs` (+ `gvfs-smb`/`gvfs-nfs`/`gvfs-mtp`), `avahi`, `gnome-keyring` | `ya pkg add snowfox-rubait/yazi-plugins:gvfs-mounts` |
| [archive-tools](archive-tools.yazi/README.md) | Compress/extract/list/test archives: 7z/zip AES-256 + header encryption + splitting, tar family. | `7z` (Arch: `7zip`), GNU `tar`, `zstd`/`xz`/`gzip`/`bzip2` | `ya pkg add snowfox-rubait/yazi-plugins:archive-tools` |
| [open-with](open-with.yazi/README.md) | Open With via the real GTK AppChooserDialog, system mimeapps registry. | `python-gobject`, `gtk4` | `ya pkg add snowfox-rubait/yazi-plugins:open-with` |
| [drag-drop](drag-drop.yazi/README.md) | Drag files out of / into Yazi via popup handles; browser drops (images, direct file links, text) included, page links rejected. | `ripdrag` (Arch AUR), `python-gobject`, `gtk4` | `ya pkg add snowfox-rubait/yazi-plugins:drag-drop` |

Install all seven:

```bash
for p in pattern-rename exif-metadata image-convert gvfs-mounts archive-tools open-with drag-drop; do
  ya pkg add "snowfox-rubait/yazi-plugins:$p"
done
```

Keybind snippets are in each manual; the author's full keymap and
setup cheat sheet live in the
[dotfiles](https://github.com/snowfox-rubait/dotfiles) repo
(`docs/yazi.md` there). In the author's setup the live plugin dirs are
symlinks into a clone of this repo, so editing the repo is live; other
users install per plugin with `ya pkg add` as above. Renamed for
publishing: `metadata` → `exif-metadata`, `mounts` → `gvfs-mounts`,
`archive` → `archive-tools` (the last because Yazi's built-in `archive`
previewer shadows a user plugin of that name).

## Status (2026-12-30)

Live-confirmed in the author's daily setup: pattern-rename,
exif-metadata, image-convert, open-with (`O` GTK chooser), and
drag-drop both ways — including browser image drops and GitHub
file-anchor drops (policy: accept everything except page URLs; see
its manual). Drag sources vary too much to enumerate upfront, so
edge cases surface through long-term use; failures are logged with
offered mime types to `~/.cache/yazi-drag-drop.log` for diagnosis.

Implemented but not yet live-tested by the author: archive-tools
deep paths (header-encrypted + split, wrong password, collisions)
and gvfs-mounts against a real share (no NAS yet). The awesome-yazi
listing PR waits until implementation and testing finish.

Disk usage is resolved without a plugin: the author's keymap summons
the [disktree](https://github.com/tobi/disktree) GUI treemap on `u`
(current directory) / `U` (hovered directory) — see `docs/yazi.md`
in the dotfiles repo. In-list recursive sizes (what-size style)
remain unbuilt and lower priority; native `m s` + `, s` cover the
quick glance.

## Not built yet

Queued copy/move via rsync with pause/resume, duplicate finder
(rmlint wrapper), custom-command output display for large output,
systemd automounts for permanent NAS shares (needs share details:
server, SMB vs NFS, share name, auth), optional what-size in-list
sizes.

## License

MIT — see [LICENSE](LICENSE).
