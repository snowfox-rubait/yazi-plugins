# yazi-plugins

Custom [Yazi](https://yazi-rs.github.io) plugins by snowfox-rubait,
written in-house (no upstream plugin dependencies). Developed and tested
against Yazi 26.9.1; the Yazi Lua API changes between releases, so pin
or expect updates on upgrade.

| Plugin | What | Requirements | Install |
|---|---|---|---|
| [pattern-rename.yazi](pattern-rename.yazi/) | Batch rename by pattern (numbering/prefix/suffix/find-replace/case/extension), complementing native `r`. | none (pure Lua) | `ya pkg add snowfox-rubait/yazi-plugins:pattern-rename` |
| [exif-metadata.yazi](exif-metadata.yazi/) | View/edit/strip file metadata via exiftool. | `exiftool` (Arch: `perl-image-exiftool`), `less` | `ya pkg add snowfox-rubait/yazi-plugins:exif-metadata` |
| [image-convert.yazi](image-convert.yazi/) | Convert images via ImageMagick, any readable source format, identify-verified output. | ImageMagick (`magick`) | `ya pkg add snowfox-rubait/yazi-plugins:image-convert` |
| [gvfs-mounts.yazi](gvfs-mounts.yazi/) | Mount/unmount/jump GVFS locations (SMB/NFS/SFTP/MTP/encrypted drives) via `gio`, Avahi discovery. | `gvfs` (+ `gvfs-smb`/`gvfs-nfs`/`gvfs-mtp`), `avahi`, `gnome-keyring` | `ya pkg add snowfox-rubait/yazi-plugins:gvfs-mounts` |
| [archive-tools.yazi](archive-tools.yazi/) | Compress/extract/list/test archives: 7z/zip AES-256 + header encryption + splitting, tar family. | `7z` (Arch: `7zip`), GNU `tar`, `zstd`/`xz`/`gzip`/`bzip2` | `ya pkg add snowfox-rubait/yazi-plugins:archive-tools` |
| [open-with.yazi](open-with.yazi/) | Open With via the real GTK AppChooserDialog, system mimeapps registry. | `python-gobject`, `gtk4` | `ya pkg add snowfox-rubait/yazi-plugins:open-with` |
| [drag-drop.yazi](drag-drop.yazi/) | Drag files out of / into Yazi via a ripdrag popup handle. | `ripdrag` (Arch AUR) | `ya pkg add snowfox-rubait/yazi-plugins:drag-drop` |

Each plugin's README has its keybind snippet and behavior/limits.
Example keymap entries live in the
[dotfiles](https://github.com/snowfox-rubait/dotfiles) keymap.toml.

## License

MIT — see [LICENSE](LICENSE).
