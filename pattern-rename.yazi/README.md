# pattern-rename.yazi

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:pattern-rename
```

Requirements: none (pure Lua).

GUI-style batch rename for Yazi, complementing native `r`
(single inline rename / multi-file `$EDITOR` bulk rename).

## Key

- `R` — pattern rename (selected files, else hovered)

## Operations

Targets are sorted by name (plain string sort) so numbering is deterministic.
All operations act on the stem (name without extension) except numbering,
which builds the whole name from a pattern, and extension, which replaces
the extension.

- `n` numbering pattern: tokens `{name}` stem, `{ext}` extension with dot
  (empty if none), `{n}` counter, `{n:03}` zero-padded counter; then a
  start-number prompt (default 1)
- `p` prefix, `s` suffix (before extension)
- `f` find/replace, plain text (not Lua patterns), stem only
- `c` case: lower / UPPER / Title
- `e` change extension: prompt accepts `txt` or `.txt`; only the final
  extension is replaced (`archive.tar.gz` -> `archive.tar.zip`), files
  without an extension gain one, dotfiles keep their whole name as stem
  (`.bashrc` -> `.bashrc.bak`). A single `.` removes the extension; empty
  input cancels. Extensions containing `/`, `\`, or whitespace are
  rejected. Files already having the target extension are skipped and
  reported as unchanged. Directories are renamed the same way, as in the
  other modes.

## Safety

- Preview dialog (`old -> new`, capped at 20 lines) before anything changes.
- Whole batch aborts on duplicate targets, collision with existing files
  outside the batch, or invalid names (empty, contains `/`). No partial
  rename from validation failures.
- Renames run in two phases through unique temp names in the same directory,
  so swaps (`a->b`, `b->a`) work. On a mid-batch failure it attempts rollback
  and reports the exact state of each file.

## Keybinds (example)

```toml
[[mgr.prepend_keymap]]
on = ["R"]
run = "plugin pattern-rename"
desc = "Batch rename by pattern"
```
