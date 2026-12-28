#!/usr/bin/env python3
"""Drop target for drag-drop.yazi: accepts files, image data, and URLs.

Prints one local path per line on stdout after a successful drop, then
exits 0. Browser image drags offer image data and/or an http(s) URL
instead of a local file, so those are saved/downloaded to a temp dir
and the resulting path is printed. Cancel/close prints nothing.
Requires python-gobject + gtk4.
"""
import mimetypes
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

MAX_BYTES = 25 * 1024 * 1024
TMPDIR = tempfile.mkdtemp(prefix="yazi-drag-drop-")


def save_bytes(name, data):
    name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(name)) or "dropped"
    path = os.path.join(TMPDIR, name)
    base, ext = os.path.splitext(path)
    n = 1
    while os.path.exists(path):
        path = f"{base}-{n}{ext}"
        n += 1
    with open(path, "wb") as f:
        f.write(data)
    return path


def download(url):
    if not url.startswith(("http://", "https://")):
        return None
    req = urllib.request.Request(url, headers={"User-Agent": "yazi-drag-drop"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("download too large (>25MB)")
        ctype = resp.headers.get_content_type()
    name = os.path.basename(urllib.parse.urlparse(url).path) or "download"
    if "." not in name:
        name += mimetypes.guess_extension(ctype) or ".bin"
    return save_bytes(name, data)


def handle_value(value):
    paths = []
    if isinstance(value, Gdk.FileList):
        for f in value.get_files():
            p = f.get_path()
            if p:
                paths.append(p)
    elif isinstance(value, Gdk.Texture):
        data = value.save_to_png_bytes().get_data()
        paths.append(save_bytes("dropped-image.png", data))
    elif isinstance(value, str):
        for line in value.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("file://"):
                p = Gio.File.new_for_uri(line).get_path()
                if p:
                    paths.append(p)
            elif line.startswith(("http://", "https://")):
                p = download(line)
                if p:
                    paths.append(p)
    return paths


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.snowfox.yazi-drag-drop")
        self.result = []

    def do_activate(self):
        win = Gtk.ApplicationWindow(application=self, title="Drop here")
        win.set_default_size(320, 180)
        label = Gtk.Label(label="Drop files or images here")
        label.set_margin_top(24)
        label.set_margin_bottom(24)
        label.set_margin_start(24)
        label.set_margin_end(24)
        win.set_child(label)

        # Async target with explicit mime types: Gtk.DropTarget value
        # conversion silently never delivers texture drops (verified
        # headless), and browsers offer image/png + text/uri-list.
        builder = Gdk.ContentFormatsBuilder.new()
        for mime in ("text/uri-list", "image/png", "image/jpeg",
                     "image/webp", "text/plain;charset=utf-8", "text/plain"):
            builder.add_mime_type(mime)
        builder.add_gtype(Gdk.FileList)
        target = Gtk.DropTargetAsync.new(builder.to_formats(),
                                         Gdk.DragAction.COPY)
        target.connect("accept", self.on_accept)
        target.connect("drop", self.on_drop)
        win.add_controller(target)
        win.present()

    def on_accept(self, target, drop):
        if os.environ.get("DRAGDROP_DEBUG"):
            print("accept", drop.get_formats().to_string(),
                  file=sys.stderr, flush=True)
        return True

    def on_drop(self, target, drop, x, y):
        formats = drop.get_formats()
        # Prefer image data (browser image drag: exact pixels), then
        # uri-list (files from Folio, or image URL to download).
        for mime in ("image/png", "image/jpeg", "image/webp",
                     "text/uri-list", "text/plain;charset=utf-8",
                     "text/plain"):
            if formats.contain_mime_type(mime):
                if os.environ.get("DRAGDROP_DEBUG"):
                    print("drop mime", mime, file=sys.stderr, flush=True)
                drop.read_async([mime], GLib.PRIORITY_DEFAULT, None,
                                self.on_read, (drop, mime))
                return True
        print("drop contained no supported type", file=sys.stderr, flush=True)
        drop.finish(0)
        return False

    def on_read(self, drop, result, data):
        drop_obj, mime = data
        try:
            stream, _ = drop.read_finish(result)
        except Exception as e:
            print(f"drop failed: {e}", file=sys.stderr, flush=True)
            drop_obj.finish(0)
            return
        self._chunks = []
        stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None,
                                self.on_chunk, (drop_obj, mime, stream))

    def on_chunk(self, stream, result, data):
        drop_obj, mime, stream_obj = data
        try:
            chunk = stream.read_bytes_finish(result)
        except Exception as e:
            print(f"drop failed: {e}", file=sys.stderr, flush=True)
            drop_obj.finish(0)
            return
        if chunk.get_size() > 0:
            self._chunks.append(chunk.get_data())
            stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None,
                                    self.on_chunk, data)
            return
        raw = b"".join(self._chunks)
        if os.environ.get("DRAGDROP_DEBUG"):
            print("raw", len(raw), mime, file=sys.stderr, flush=True)
        try:
            if mime.startswith("image/"):
                ext = mime.split("/")[1].replace("jpeg", "jpg")
                self.result = [save_bytes(f"dropped-image.{ext}", raw)]
            else:
                self.result = handle_value(raw.decode("utf-8", "replace"))
        except Exception as e:
            print(f"drop failed: {e}", file=sys.stderr, flush=True)
            drop_obj.finish(0)
            return
        drop_obj.finish(Gdk.DragAction.COPY if self.result else 0)
        if self.result:
            for p in self.result:
                print(p, flush=True)
            self.quit()


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        assert save_bytes("a b.png", b"x").endswith("a_b.png")
        assert handle_value("file:///tmp/x%20y.txt") == ["/tmp/x y.txt"]
        assert handle_value("plain text") == []
        print("self-test ok")
        sys.exit(0)
    sys.exit(App().run(sys.argv))
