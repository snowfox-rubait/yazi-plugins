# pattern-rename.yazi — user manual

GUI-style batch rename for [Yazi](https://yazi-rs.github.io), complementing
native `r` (single inline rename / multi-file `$EDITOR` bulk rename, both
untouched). Select files (or hover one), press `R`, pick a mode from the menu.

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:pattern-rename
```

## Requirements

None (pure Lua).

## Keybind

```toml
[[mgr.prepend_keymap]]
on = ["R"]
run = "plugin pattern-rename"
desc = "Batch rename by pattern"
```

`R` is unbound in Yazi's defaults (Ctrl-r is invert-selection), so this
shadows nothing.

## Operations

Targets are sorted by name (plain string sort) so numbering is
deterministic regardless of selection order. All operations act on the
stem (name without extension) except numbering, which builds the whole
name from a pattern, and extension, which replaces the extension.
Directories are renamed the same way as files in every mode.

### `n` — numbering

Flow: type pattern → Enter → type start number (default 1) → Enter →
preview → confirm.

Pattern tokens:

- `{name}` — original stem (name without extension)
- `{ext}` — extension including the dot (empty if none)
- `{n}` — counter: 1, 2, 3…
- `{n:03}` — zero-padded counter: 001, 002, 003… (`:02` = 01, 02…)

Default pattern: `{name}-{n:03}{ext}`.

Examples with `img_a.jpg`, `img_b.jpg`, `img_c.jpg` selected:

| Pattern | Start | Result |
|---|---|---|
| `photo-{n:03}{ext}` | 1 | `photo-001.jpg`, `photo-002.jpg`, `photo-003.jpg` |
| `{name}-{n}{ext}` | 1 | `img_a-1.jpg`, `img_b-2.jpg`, `img_c-3.jpg` |
| `episode {n:02}{ext}` | 5 | `episode 05.jpg`, `episode 06.jpg`, `episode 07.jpg` |

Gotchas: forgetting `{ext}` drops extensions (numbering builds the
whole name, unlike prefix/suffix); a pattern producing duplicate names
(e.g. just `{ext}`) aborts at preview instead of renaming.

### `p` — add prefix

Prompt for text, prepended to the stem: `img.jpg` + `2026-` →
`2026-img.jpg`.

### `s` — add suffix

Prompt for text, appended to the stem before the extension:
`img.jpg` + `-edit` → `img-edit.jpg`.

### `f` — find / replace

Plain-text (not Lua patterns) find/replace on the stem only; the
extension is never touched.

### `c` — change case

Lowercase / UPPERCASE / Title Case, applied to the stem.

### `e` — change extension

Prompt accepts `txt` or `.txt` (leading dots normalized; compound
extensions like `tar.gz` allowed). Only the final extension is replaced:
`archive.tar.gz` → `archive.tar.zip`. Files without an extension gain
one (`README` → `README.md`); dotfiles keep their whole name as stem
(`.bashrc` → `.bashrc.bak`). A single `.` removes the extension; empty
input cancels. Extensions containing `/`, `\`, or whitespace are
rejected. Files already having the target extension are skipped and
reported as unchanged.

## Safety behavior

- Preview dialog (`old -> new`, capped at 20 lines) before anything
  changes.
- Whole batch aborts on duplicate targets, collision with a file
  outside the batch, or invalid names (empty, contains `/`). No partial
  rename from validation failures.
- Renames run in two phases through unique temp names in the same
  directory, so swaps (two files exchanging names) work. On a mid-batch
  failure it attempts rollback and reports the exact state of each file.

## Troubleshooting

- **Nothing renamed / batch aborted** — read the preview/notify: a
  duplicate target or collision aborts everything by design. Fix the
  pattern or deselect the conflicting file.
- **Extensions vanished after numbering** — the pattern lacked `{ext}`.
- **Menu text truncated in the which-key popup** — Yazi truncates long
  descriptions per column; keep `desc` strings short. `~`/`F1` shows the
  full searchable help.

Implementation note for plugin authors: `cx.active.selected` yields
`File` objects in Yazi 26.9.1 — use `file.url`, not `tostring(file)`
(the latter silently breaks multi-select).
