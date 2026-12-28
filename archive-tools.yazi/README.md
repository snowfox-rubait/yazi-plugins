# archive-tools.yazi — user manual

Compress, extract, list, and test archives from
[Yazi](https://yazi-rs.github.io). Custom plugin, no upstream
dependency. Native Yazi archive browsing/opening is untouched.

Named `archive-tools` because Yazi ships a built-in `archive` previewer
plugin; a user plugin named `archive` is shadowed by it
(`attempt to call a nil value (function 'entry')`).

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:archive-tools
```

## Requirements

- `7z` (Arch package `7zip`) — 7z/zip creation, all extraction.
- GNU `tar`, plus `zstd`/`xz`/`gzip`/`bzip2` for the tar formats.
- `less` for the list pager.

## Keybinds

```toml
[[mgr.prepend_keymap]]
on = ["e", "c"]
run = "plugin archive-tools -- compress"
desc = "Compress selected (format/encryption/split dialog)"

[[mgr.prepend_keymap]]
on = ["e", "x"]
run = "plugin archive-tools -- extract-folder"
desc = "Extract archive(s) to folder"

[[mgr.prepend_keymap]]
on = ["e", "X"]
run = "plugin archive-tools -- extract-here"
desc = "Extract archive(s) here"

[[mgr.prepend_keymap]]
on = ["e", "l"]
run = "plugin archive-tools -- list"
desc = "List archive contents (pager)"

[[mgr.prepend_keymap]]
on = ["e", "t"]
run = "plugin archive-tools -- test"
desc = "Test archive integrity"
```

All modes act on selected files, else the hovered file.

## Compress (`e c`)

Dialog flow: name (prefilled, no extension) → format → encryption →
split size → compression level (store / fast / normal / max, mapped per
format). The archive is created in the current directory with clean
relative member paths; symlinks are stored as symlinks (`7z -snl`, tar
default); leading-dash filenames are handled (argv arrays only, no
shell interpolation).

| Format | Encryption | Splitting | Engine |
|---|---|---|---|
| `7z` | AES-256, + optional header encryption (hides filenames) | yes | 7z |
| `zip` | AES-256 | yes | 7z `-tzip -mem=AES256` |
| `tar.zst` / `tar.xz` / `tar.gz` / `tar.bz2` / `tar` | no | no | tar + compressor |

Encryption, header encryption, and splitting combine freely on 7z.
Refused combinations abort with a clear notification: tar formats
cannot encrypt or split (wrap a tar in 7z if you need either).

- **Password**: never passed as an argument. The plugin passes a bare
  `-p` and 7z prompts on the terminal (Yazi's blocking `shell` action
  hands over the TTY, so progress and prompts work; Ctrl-C cancels).
  Never in argv, env, or files; the plugin never sees it. The
  blocking-shell spawn can lag a few seconds on Yazi 26.9.1 — wait for
  the prompt.
- **Splitting**: volume size like `100m`, `2g`, `500k`, or plain bytes
  (empty = no split). Produces `name.7z.001`, `.002`, … Extract by
  selecting the `.001` file; selecting `.002`+ is skipped with a note.
- **Collisions are explicit**: `7z a` would silently *append* to an
  existing archive and tar would overwrite, so existing destination
  files (including old split volumes) are listed in a confirm dialog
  and deleted only if you confirm.
- Unencrypted archives are test-verified right after creation.
  Encrypted ones are not (verification would re-prompt for the
  password); verify with `e t`.

## Extract / list / test

- `e x` — extract into a new folder named after the archive stem
  (`cwd/<stem>/`); asks before extracting into a non-empty folder.
- `e X` — extract here, into the current folder.
- `e l` — list contents in a `less` pager.
- `e t` — test integrity, notify pass/fail.

Encrypted archives prompt for the password in the terminal via 7z,
same as compress. Path traversal: 7z sanitizes `../` members by
default and GNU tar strips leading `/` and refuses `..` members by
default; still, only extract archives you trust.

## Limits

- **No RAR creation** (no `rar` binary; the format is proprietary).
  `.rar` extract/list/test works via 7z.
- Splitting and encryption are 7z/zip-only (see matrix); zip has no
  header encryption (7z-only feature).
- Encrypted archives are not auto-verified after creation.

## Troubleshooting

- **Archive grew instead of being replaced** — raw `7z a` append
  behavior; via `e c` the collision confirm prevents it. If it
  happened, the archive was created outside this plugin.
- **Nothing happens for a few seconds after confirming** — blocking
  shell spawn lag on this Yazi build; wait for the 7z prompt/progress.
- **Extract skipped my file** — you selected a `.002`+ split volume;
  select `.001` instead.
- **Wrong password** — 7z fails the operation and the plugin reports
  it; no partial extraction is claimed as success.
