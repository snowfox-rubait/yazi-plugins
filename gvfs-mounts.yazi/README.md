# gvfs-mounts.yazi — user manual

Mount, unmount, and jump to GVFS locations (SMB, NFS, SFTP, FTP,
WebDAV, MTP phones, encrypted drives, …) from inside
[Yazi](https://yazi-rs.github.io) by wrapping `gio mount`. Yazi has no
native NAS discovery or auth prompts; GVFS handles both. Written
in-house; replaces the deprecated upstream `gvfs.yazi` (2,585 lines,
unmaintained) with a thin plugin.

Tested against Yazi 26.9.1.

## Install

```bash
ya pkg add snowfox-rubait/yazi-plugins:gvfs-mounts
```

## Requirements

- `gio` + GVFS backends for the protocols you use — Arch packages
  `gvfs`, `gvfs-smb`, `gvfs-nfs`, `gvfs-mtp`, …
- `avahi-browse` (Arch package `avahi`) for network discovery (`b d`).
- `gnome-keyring` for remembered passwords; `udisks2` for encrypted
  drives.
- A D-Bus session (normal desktop session; GVFS needs it).

## Keybinds

```toml
[[mgr.prepend_keymap]]
on = ["b", "m"]
run = "plugin gvfs-mounts -- mount"
desc = "Mount device/URI and jump to it (GVFS)"

[[mgr.prepend_keymap]]
on = ["b", "u"]
run = "plugin gvfs-mounts -- unmount"
desc = "Unmount GVFS mount"

[[mgr.prepend_keymap]]
on = ["b", "U"]
run = "plugin gvfs-mounts -- eject"
desc = "Eject / force-unmount device"

[[mgr.prepend_keymap]]
on = ["b", "a"]
run = "plugin gvfs-mounts -- add"
desc = "Add saved mount URI (no password)"

[[mgr.prepend_keymap]]
on = ["b", "e"]
run = "plugin gvfs-mounts -- edit"
desc = "Edit saved mount URI"

[[mgr.prepend_keymap]]
on = ["b", "r"]
run = "plugin gvfs-mounts -- remove"
desc = "Remove saved mount URI"

[[mgr.prepend_keymap]]
on = ["b", "j"]
run = "plugin gvfs-mounts -- jump"
desc = "Jump to mounted location"

[[mgr.prepend_keymap]]
on = ["b", "b"]
run = "plugin gvfs-mounts -- back"
desc = "Jump back to previous location"

[[mgr.prepend_keymap]]
on = ["b", "d"]
run = "plugin gvfs-mounts -- discover"
desc = "Discover network shares (Avahi SMB/NFS/WebDAV)"
```

## Usage

- `b m` — mount picker: mountable volumes/drives + saved URIs +
  already-mounted locations; mounts, then jumps to the mountpoint.
- `b u` — unmount picker. `b U` — eject / force-unmount (confirm first).
- `b a` / `b e` / `b r` — add / edit / remove a saved URI, e.g.
  `smb://user@server/share`, `nfs://server/export`,
  `sftp://user@host/path`.
- `b j` — jump to an already-mounted location.
- `b b` — jump back to where you were before the last `b m`/`b j`
  (in-memory only; resets when Yazi restarts).
- `b d` — discover SMB/NFS/WebDAV services on the LAN via Avahi; mount
  now or save the URI.

Pickers are keyed `1-9a-z` (max 35 entries shown; a warning says if the
list was truncated).

Typical flow: `b a` add `smb://user@server/share` → `b m` pick it →
password at the terminal prompt → you land in the mountpoint → `b b`
back → `b u` unmount when done.

## Passwords

Mounting hands the terminal to `gio` (Yazi's blocking `shell` action
owns the TTY), so its username/password/domain prompts — and LUKS
unlock prompts via udisks — appear in the terminal for you to type
into. GVFS/gnome-keyring then offers to remember the password. **The
plugin never sees, passes, or logs a password.** The blocking-shell
spawn can lag a few seconds on Yazi 26.9.1 — wait for the prompt.

Saved URIs live in `~/.config/yazi/mounts.private` (created mode
`0600`, one URI per line, `#` comments allowed). It is **local-only —
never commit it to dotfiles or any repo**, since it reveals server/share
names. URIs must never contain a password: `smb://user@server/share`
is fine, `smb://user:pass@server/share` is rejected by validation.

## Limits and gotchas

- GVFS mounts live under `/run/user/<uid>/gvfs/` behind FUSE: fine for
  browsing, slower/flakier for bulk writes (MTP especially). Not the
  path for large transfers or rsync queues.
- Permanent shares belong in kernel fstab/systemd automounts
  (`x-systemd.automount`) — faster and rsync-friendly; then just browse
  the directory. Designing that needs the share details (server,
  SMB vs NFS, share name, auth).
- Discovery (`b d`) builds a base URI like `smb://host/` — for SMB,
  mounting that lists the server's shares in GVFS; use `b e` to edit a
  saved URI down to `smb://user@host/share` once you know it.
- Trash may not work on some protocols (e.g. MTP); use permanent
  delete (`D`) there.
- A `cd /run/media/$USER` bind (`g m` in the author's keymap) is a
  no-plugin fallback for removable media.

## Recommended yazi.toml guard

Disable preloaders/previewers under GVFS and media paths so browsing a
share cannot freeze Yazi on thumbnailing (folder preview still works;
adjust uid/user):

```toml
[[plugin.prepend_preloaders]]
url = "/run/user/1000/gvfs/**"
run = "noop"

[[plugin.prepend_preloaders]]
url = "/run/media/<user>/**"
run = "noop"

[[plugin.prepend_previewers]]
url = "*/"
run = "folder"

[[plugin.prepend_previewers]]
url = "/run/user/1000/gvfs/**"
run = "noop"

[[plugin.prepend_previewers]]
url = "/run/media/<user>/**"
run = "noop"
```

(Field is `url` in Yazi 26.9.1; it was renamed from `name` pre-26.x.)

## Troubleshooting

- **`b d` finds nothing** — no SMB/NFS/WebDAV service is advertising on
  the LAN right now. Add the URI manually with `b a`.
- **Slow browsing on a share** — expected for GVFS FUSE; previews are
  disabled there by the guard above. Use a kernel automount for heavy
  work.
- **Password prompt seems stuck** — the blocking-shell spawn can lag a
  few seconds before `gio` owns the terminal; wait, then type.
- **Saved URI rejected** — it contains a password (`user:pass@host`).
  Remove the password; `gio`/keyring prompts for it at mount time.
