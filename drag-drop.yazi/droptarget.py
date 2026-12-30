#!/usr/bin/env python3
"""Drop target for drag-drop.yazi: accepts everything except URLs.

Prints one local path per line on stdout after a successful drop, then
exits 0. Policy (rubait, 2026-12-30): no .url shortcut files and no
saved web pages; everything else saves. In priority order: file paths
> image data > image URL > anchor href > page/other URL > text.
Anchor hrefs (<a href> in the html fragment) outrank the page URL
(text/x-moz-url): dragging a file link on a page offers the page as
moz-url and the file only inside the html (GitHub, 2026-12-30).
GitHub blob URLs also try their raw.githubusercontent.com form. A URL is
only a means to fetch a file: image URLs (incl. Google Images / Bing
wrappers, unwrapped via imgurl= / mediaurl=) and direct file URLs
(pdf/zip/etc.) are downloaded (25MB cap) to a temp dir; a URL that
returns an HTML page is a page link and is rejected. Plain text
selections save as dropped-text.txt.

Diagnostics (offered mimes, chosen type, errors; never file contents)
are appended to ~/.cache/yazi-drag-drop.log. A handled failure prints
"DRAGDROP_ERROR: <reason>" to stderr and exits 3 so the plugin can
notify the reason instead of falling back silently. Cancel/close
prints nothing and exits 0. Requires python-gobject + gtk4.
"""
import datetime
import html as html_mod
import mimetypes
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

MAX_BYTES = 25 * 1024 * 1024
TMPDIR = tempfile.mkdtemp(prefix="yazi-drag-drop-")
LOG_PATH = os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
    "yazi-drag-drop.log")

# Everything a browser/file manager might offer for a file or image
# drag. Firefox/Zen image drags offer text/x-moz-url + text/html and
# sometimes no image/* at all; Chromium offers text/uri-list +
# text/html. Missing a mime here means the drop is refused at
# drag-enter and nothing happens.
ACCEPT_MIMES = (
    "text/uri-list",
    "image/png", "image/jpeg", "image/webp", "image/gif",
    "image/bmp", "image/avif",
    "text/x-moz-url", "text/x-moz-url-priv",
    "text/html",
    "text/plain;charset=utf-8", "text/plain", "UTF8_STRING", "STRING",
)
# Read attempts in priority order. uri-list first so real file paths
# win; its http(s) URLs are stashed and only downloaded after image
# data (exact pixels, no network) has had its chance.
ATTEMPT_ORDER = ACCEPT_MIMES

CTYPE_EXT = {
    "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
    "image/gif": ".gif", "image/avif": ".avif", "image/bmp": ".bmp",
    "image/svg+xml": ".svg", "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico", "image/tiff": ".tiff",
    "application/pdf": ".pdf", "application/zip": ".zip",
    "application/x-tar": ".tar", "application/gzip": ".gz",
    "application/x-gzip": ".gz", "application/x-bzip2": ".bz2",
    "application/x-xz": ".xz", "application/x-7z-compressed": ".7z",
    "application/vnd.rar": ".rar", "application/x-rar-compressed": ".rar",
    "text/plain": ".txt", "text/csv": ".csv", "text/markdown": ".md",
    "application/json": ".json", "audio/mpeg": ".mp3",
    "audio/ogg": ".ogg", "audio/wav": ".wav", "audio/x-wav": ".wav",
    "video/mp4": ".mp4", "video/webm": ".webm",
    "video/x-matroska": ".mkv",
}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif",
              ".bmp", ".svg", ".ico", ".tiff"}
IMAGE_CTYPES = {c for c in CTYPE_EXT if c.startswith("image/")}
PAGE_CTYPES = {"text/html", "application/xhtml+xml"}


def log(msg):
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        ts = datetime.datetime.now().isoformat(timespec="seconds")
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{ts} {msg}\n")
    except OSError:
        pass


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


def sniff_ext(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"
    if data.startswith(b"BM"):
        return ".bmp"
    if data.lstrip()[:5].lower() in (b"<svg ", b"<svg>", b"<?xml"):
        return ".svg"
    if data.startswith(b"%PDF-"):
        return ".pdf"
    if data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return ".zip"
    return None


def looks_like_html(data):
    head = data[:512].lstrip().lower()
    return head.startswith((b"<!doctype html", b"<html", b"<head",
                            b"<body"))


def unwrap_image_url(url):
    """Google Images / Bing wrapper URL -> real image URL.

    e.g. google.com/imgres?imgurl=https://host/pic.jpg&imgrefurl=...
    """
    for _ in range(3):
        try:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        except ValueError:
            return url
        inner = None
        for key in ("imgurl", "mediaurl"):
            if qs.get(key) and qs[key][0].startswith(("http://", "https://")):
                inner = qs[key][0]
                break
        if not inner or inner == url:
            return url
        url = inner
    return url


def disposition_name(header):
    """Filename from a Content-Disposition header, or None."""
    if not header:
        return None
    m = re.search(r"filename\*\s*=\s*[^']*'[^']*'([^;]+)", header)
    if m:
        return urllib.parse.unquote(m.group(1).strip().strip('"'))
    m = re.search(r'filename\s*=\s*"([^"]+)"', header)
    if m:
        return m.group(1)
    m = re.search(r"filename\s*=\s*([^;]+)", header)
    if m:
        return m.group(1).strip().strip('"')
    return None


def process_download(url, data, ctype, disposition=None):
    """Validate downloaded bytes; save; return (path, kind).

    Everything except a web page saves: images and direct files
    (pdf/zip/etc.). An HTML response means the dropped URL was a
    page link, which the policy rejects.
    """
    if len(data) > MAX_BYTES:
        raise ValueError("download too large (>25MB)")
    ctype = (ctype or "").lower()
    sniffed = sniff_ext(data)
    is_image = sniffed in IMAGE_EXTS or ctype in IMAGE_CTYPES
    if not is_image and (ctype in PAGE_CTYPES or looks_like_html(data)):
        host = urllib.parse.urlparse(url).netloc
        raise ValueError(
            f"page links not saved ({host} returned a web page)")
    name = disposition_name(disposition) or urllib.parse.unquote(
        os.path.basename(urllib.parse.urlparse(url).path)) or "download"
    stem, old_ext = os.path.splitext(name)
    if is_image:
        ext = sniffed or CTYPE_EXT.get(ctype, ".png")
        if old_ext.lower() not in IMAGE_EXTS:
            name = (stem or "download") + ext
        kind = "image-url"
    else:
        if not old_ext:
            ext = (sniffed or CTYPE_EXT.get(ctype)
                   or mimetypes.guess_extension(ctype) or "")
            name = (stem or "download") + ext
        kind = "file-url"
    return save_bytes(name, data), kind


def download(url):
    url = unwrap_image_url(url)
    if not url.startswith(("http://", "https://")):
        raise ValueError("not an http(s) URL")
    parsed = urllib.parse.urlparse(url)
    req = urllib.request.Request(url, headers={
        # Hotlink protection commonly 403s unknown agents.
        "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64; rv:128.0) "
                       "Gecko/20100101 Firefox/128.0"),
        "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
        "Referer": f"{parsed.scheme}://{parsed.netloc}/",
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read(MAX_BYTES + 1)
            ctype = resp.headers.get_content_type()
            disposition = resp.headers.get("Content-Disposition")
            status = resp.status
            url = resp.geturl()  # name from final URL after redirects
    except urllib.error.HTTPError as e:
        raise ValueError(
            f"HTTP {e.code} downloading from {parsed.netloc}") from e
    except urllib.error.URLError as e:
        raise ValueError(
            f"download failed from {parsed.netloc}: {e.reason}") from e
    log(f"download host={parsed.netloc} status={status} "
        f"ctype={ctype} bytes={len(data)}")
    return process_download(url, data, ctype, disposition)


def decode_text(raw):
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", "replace")
    if b"\x00" in raw[:200]:  # text/x-moz-url is UTF-16LE on some builds
        return raw.decode("utf-16-le", "replace")
    return raw.decode("utf-8", "replace")


def parse_uri_list(text):
    files, urls = [], []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("file://"):
            p = Gio.File.new_for_uri(line).get_path()
            if p:
                files.append(p)
        elif line.startswith(("http://", "https://")):
            urls.append(line)
    return files, urls


def parse_moz_url(text):
    # Format: URL newline title (repeatable). Keep URL lines only.
    return [ln.strip() for ln in text.splitlines()
            if ln.strip().startswith(("http://", "https://"))]


def extract_html_image_urls(text, base=None):
    urls = []
    for m in re.finditer(
            r"<img\b[^>]*?\b(?:src|data-src)\s*=\s*[\"']([^\"']+)[\"']",
            text, re.IGNORECASE):
        urls.append(html_mod.unescape(m.group(1).strip()))
    if not urls:  # srcset-only markup: first candidate URL
        m = re.search(r"\bsrcset\s*=\s*[\"']\s*([^\s,\"']+)",
                      text, re.IGNORECASE)
        if m:
            urls.append(html_mod.unescape(m.group(1).strip()))
    out = []
    for u in urls:
        if u.startswith("//"):
            u = "https:" + u
        elif base and not u.startswith(("http://", "https://", "data:")):
            u = urllib.parse.urljoin(base, u)
        if u.startswith(("http://", "https://")):
            out.append(u)
    return out


def extract_html_anchor_urls(text, base=None):
    """<a href> targets from an html fragment, in document order.

    Dragging a file/attachment link offers the *page* as moz-url and
    the file only as an anchor inside text/html; without this the
    helper fetched the page and rejected it. Relative hrefs resolve
    against the moz-url base when present. Fragment-only, mailto:,
    javascript:, tel:, data: hrefs are not downloadable files.
    """
    out = []
    for m in re.finditer(
            r"<a\b[^>]*?\bhref\s*=\s*[\"']([^\"']*)[\"']",
            text, re.IGNORECASE):
        u = html_mod.unescape(m.group(1).strip())
        if not u or u.startswith(("#", "mailto:", "javascript:",
                                   "tel:", "data:")):
            continue
        if u.startswith("//"):
            u = "https:" + u
        elif base and not u.startswith(("http://", "https://")):
            u = urllib.parse.urljoin(base, u)
        if u.startswith(("http://", "https://")) and u not in out:
            out.append(u)
    return out


def github_raw_candidate(url):
    """github.com/<o>/<r>/blob/<ref>/<path> -> raw URL, or None.

    The blob page is HTML (rejected as a page link); the raw form is
    the file itself. Ref is taken as one path segment (branch names
    with slashes will 404 and the chain continues). Public repos
    only; private raw URLs 404 and the chain continues.
    """
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return None
    if parsed.netloc.lower() not in ("github.com", "www.github.com"):
        return None
    parts = [seg for seg in parsed.path.split("/") if seg]
    if len(parts) < 5 or parts[2] != "blob":
        return None
    owner, repo, ref = parts[0], parts[1], parts[3]
    path = "/".join(parts[4:])
    return (f"https://raw.githubusercontent.com/{owner}/{repo}"
            f"/{ref}/{path}")


# Stashed URL priorities: image URLs first, then anchor hrefs (the
# actual file link), then page/other URLs (moz-url, uri-list, plain).
PRIO_IMAGE, PRIO_ANCHOR, PRIO_PAGE = 0, 1, 2


def candidate_urls(stashed):
    """Ordered, deduped download candidates from (url, priority).

    Stable within each priority class. A GitHub blob candidate is
    preceded by its raw form. Page-link rejection does not stop the
    chain: try_downloads walks this whole list.
    """
    ordered = [u for u, _ in sorted(stashed, key=lambda t: t[1])]
    out, seen = [], set()
    for url in ordered:
        url = unwrap_image_url(url)
        raw = github_raw_candidate(url)
        for cand in (raw, url) if raw else (url,):
            if cand not in seen:
                seen.add(cand)
                out.append(cand)
    return out


def extract_plain_urls(text):
    return re.findall(r"https?://[^\s<>\"']+", text)


def html_to_text(text):
    """Visible text of an HTML fragment (tags stripped)."""
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", text,
                  flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<br\s*/?>|</(p|div|li|tr|h[1-6])>", "\n", text,
                  flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_mod.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip()
             for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def single_link_text(html_text):
    """Anchor text if the fragment is one bare <a> link, else None.

    A link drag offers html like <a href="...">Title</a> plus plain
    text "Title"; that is a URL drop, not a text selection, and must
    not fall back to saving the title as dropped-text.txt.
    """
    m = re.fullmatch(
        r"\s*<a\b[^>]*>(.*?)</a>\s*", html_text,
        re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    return html_to_text(m.group(1))


def text_candidate(plain, html_text, moz_offered):
    """Text to save as dropped-text.txt, or None.

    Link drags (moz-url offered, bare-anchor html, or plain text that
    is exactly one URL) are URL drops: no text fallback. Genuine text
    selections save as-is.
    """
    if moz_offered:
        return None
    if html_text and single_link_text(html_text) is not None:
        return None
    text = (plain or "").strip("\n")
    if not text.strip() and html_text:
        if extract_html_image_urls(html_text):
            return None
        text = html_to_text(html_text)
    if not text.strip():
        return None
    if re.fullmatch(r"https?://\S+", text.strip()):
        return None
    return text if text.endswith("\n") else text + "\n"


def choose_attempts(offered):
    return [m for m in ATTEMPT_ORDER if m in offered]


def handle_value(value):
    """Legacy helper (self-test / plain values): paths from a value."""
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
        files, urls = parse_uri_list(value)
        paths.extend(files)
        for u in urls:
            paths.append(download(u)[0])
    return paths


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.snowfox.yazi-drag-drop")
        self.result = []
        self.exit_code = 0
        self.attempts = []
        self.stashed_urls = []  # (url, priority)
        self.moz_urls = []
        self.plain_text = None
        self.html_text = None
        self.moz_offered = False
        self.errors = []
        self.drop = None

    def do_activate(self):
        win = Gtk.ApplicationWindow(application=self, title="Drop here")
        win.set_default_size(320, 180)
        label = Gtk.Label(label="Drop files, images, or text here")
        label.set_margin_top(24)
        label.set_margin_bottom(24)
        label.set_margin_start(24)
        label.set_margin_end(24)
        win.set_child(label)

        # Async target with explicit mime types: Gtk.DropTarget value
        # conversion silently never delivers texture drops (verified
        # headless).
        builder = Gdk.ContentFormatsBuilder.new()
        for mime in ACCEPT_MIMES:
            builder.add_mime_type(mime)
        builder.add_gtype(Gdk.FileList)
        # Accept COPY|MOVE|LINK: Zen offers MOVE only for image/URL
        # drags (log 2026-12-30: accept actions=2, no drop line, with
        # COPY|LINK mask), file managers offer COPY/MOVE. A mask that
        # doesn't intersect the offered actions gets hover-accept but
        # the drop is never delivered.
        target = Gtk.DropTargetAsync.new(
            builder.to_formats(),
            Gdk.DragAction.COPY | Gdk.DragAction.MOVE
            | Gdk.DragAction.LINK)
        target.connect("accept", self.on_accept)
        target.connect("drop", self.on_drop)
        win.add_controller(target)
        win.present()

    def offered_mimes(self, drop):
        formats = drop.get_formats()
        return {m for m in ACCEPT_MIMES if formats.contain_mime_type(m)}

    def on_accept(self, target, drop):
        offered = self.offered_mimes(drop)
        log(f"accept actions={int(drop.get_actions())} "
            f"offered={drop.get_formats().to_string()} "
            f"matched={sorted(offered)}")
        return bool(offered) or drop.get_formats().contain_gtype(
            Gdk.FileList)

    def on_drop(self, target, drop, x, y):
        self.drop = drop
        offered = self.offered_mimes(drop)
        log(f"drop actions={int(drop.get_actions())} "
            f"offered={drop.get_formats().to_string()} "
            f"matched={sorted(offered)}")
        self.attempts = choose_attempts(offered)
        if not self.attempts:
            self.fail("Drop contained no supported type "
                      f"(offered: {drop.get_formats().to_string()})")
            return False
        self.next_attempt()
        return True

    def next_attempt(self):
        if not self.attempts:
            self.try_downloads()
            return
        mime = self.attempts.pop(0)
        log(f"trying mime={mime}")
        self.drop.read_async([mime], GLib.PRIORITY_DEFAULT, None,
                             self.on_read, mime)

    def on_read(self, drop, result, mime):
        try:
            stream, _ = drop.read_finish(result)
        except Exception as e:  # noqa: BLE001 - report, try next mime
            log(f"read failed mime={mime}: {e}")
            self.errors.append(f"{mime}: {e}")
            self.next_attempt()
            return
        self._chunks = []
        stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None,
                                self.on_chunk, (mime, stream))

    def on_chunk(self, stream, result, data):
        mime, stream_obj = data
        try:
            chunk = stream.read_bytes_finish(result)
        except Exception as e:  # noqa: BLE001
            log(f"read failed mime={mime}: {e}")
            self.errors.append(f"{mime}: {e}")
            self.next_attempt()
            return
        if chunk.get_size() > 0:
            self._chunks.append(chunk.get_data())
            if sum(len(c) for c in self._chunks) > MAX_BYTES:
                log(f"drop too large mime={mime}")
                self.errors.append(f"{mime}: drop too large (>25MB)")
                self.next_attempt()
                return
            stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None,
                                    self.on_chunk, data)
            return
        raw = b"".join(self._chunks)
        log(f"read mime={mime} bytes={len(raw)}")
        try:
            self.process(mime, raw)
        except Exception as e:  # noqa: BLE001
            log(f"process failed mime={mime}: {e}")
            self.errors.append(str(e))
            self.next_attempt()

    def process(self, mime, raw):
        if mime.startswith("image/"):
            if not raw:
                raise ValueError("empty image data")
            ext = sniff_ext(raw) or CTYPE_EXT.get(mime, ".png")
            self.succeed([save_bytes(f"dropped-image{ext}", raw)],
                         kind="image-data")
            return
        text = decode_text(raw)
        if mime == "text/uri-list":
            files, urls = parse_uri_list(text)
            if files:
                self.succeed(files, kind="file-list")
                return
            self.stashed_urls.extend((u, PRIO_PAGE) for u in urls)
        elif mime.startswith("text/x-moz-url"):
            self.moz_offered = True
            urls = parse_moz_url(text)
            self.moz_urls.extend(urls)
            self.stashed_urls.extend((u, PRIO_PAGE) for u in urls)
        elif mime == "text/html":
            self.html_text = text
            base = self.moz_urls[0] if self.moz_urls else None
            self.stashed_urls.extend(
                (u, PRIO_IMAGE)
                for u in extract_html_image_urls(text, base))
            self.stashed_urls.extend(
                (u, PRIO_ANCHOR)
                for u in extract_html_anchor_urls(text, base))
        else:  # plain text variants
            if self.plain_text is None and text.strip():
                self.plain_text = text
            # A bare URL in plain text may still be a direct file;
            # prose containing a URL is a text selection, saved as
            # text below, not fetched.
            if re.fullmatch(r"https?://\S+", text.strip()):
                self.stashed_urls.append((text.strip(), PRIO_PAGE))
        self.next_attempt()

    def try_downloads(self):
        # Image URLs, then anchor hrefs, then page/other URLs. A
        # page-link failure does not stop the chain: moz-url page +
        # html <img>/<a> must still save the image/file.
        errors = list(self.errors)
        for url in candidate_urls(self.stashed_urls):
            try:
                path, kind = download(url)
            except Exception as e:  # noqa: BLE001
                log(f"download failed: {e}")
                errors.append(str(e))
                continue
            self.succeed([path], kind=kind)
            return
        text = text_candidate(self.plain_text, self.html_text,
                              self.moz_offered)
        if text is not None:
            path = save_bytes("dropped-text.txt",
                              text.encode("utf-8"))
            self.succeed([path], kind="text")
            return
        if errors:
            # Page-link rejection is the policy answer; surface it
            # alone instead of burying it in per-mime noise.
            page = [e for e in errors
                    if e.startswith("page links not saved")]
            self.fail(page[0] if page else "; ".join(errors))
        else:
            self.fail("Drop contained no files, image, file URL, "
                      "or text")

    def succeed(self, paths, kind="file-list"):
        self.result = paths
        log(f"success kind={kind} paths={len(paths)}")
        if self.drop:
            # Finish with an action the source actually offered.
            offered = int(self.drop.get_actions())
            # Prefer COPY (finishing MOVE can make a file manager
            # delete the source); fall back to whatever was offered.
            action = next(
                (a for a in (Gdk.DragAction.COPY, Gdk.DragAction.MOVE,
                             Gdk.DragAction.LINK)
                 if offered & int(a)), Gdk.DragAction.COPY)
            self.drop.finish(action)
        for p in paths:
            print(p, flush=True)
        self.quit()

    def fail(self, reason):
        log(f"failed: {reason}")
        print(f"DRAGDROP_ERROR: {reason}", file=sys.stderr, flush=True)
        self.exit_code = 3
        if self.drop:
            self.drop.finish(0)
        self.quit()


def self_test():
    assert save_bytes("a b.png", b"x").endswith("a_b.png")
    assert handle_value("file:///tmp/x%20y.txt") == ["/tmp/x y.txt"]
    assert handle_value("plain text") == []
    # Priority: file paths, then image data, then moz-url, html, plain.
    assert choose_attempts({"text/html", "image/png", "text/uri-list",
                            "text/x-moz-url", "text/plain"}) == [
        "text/uri-list", "image/png", "text/x-moz-url",
        "text/html", "text/plain"]
    files, urls = parse_uri_list(
        "# comment\r\nfile:///tmp/a%20b.txt\r\nhttps://h/i.jpg\r\n")
    assert files == ["/tmp/a b.txt"] and urls == ["https://h/i.jpg"]
    assert parse_moz_url("https://h/i.jpg\nTitle\n") == ["https://h/i.jpg"]
    assert decode_text("https://h/i.jpg\nT".encode("utf-16-le")) == \
        "https://h/i.jpg\nT"
    assert extract_html_image_urls(
        '<a href="https://page/"><img src="https://h/pic.jpg?a=1&amp;b=2">'
        "</a>") == ["https://h/pic.jpg?a=1&b=2"]
    assert extract_html_image_urls(
        "<img srcset='//cdn.h/p.webp 1x, //cdn.h/p2.webp 2x'>") == \
        ["https://cdn.h/p.webp"]
    assert extract_plain_urls("see https://h/i.png ok") == \
        ["https://h/i.png"]
    # Anchor hrefs: document order, dedupe, junk schemes skipped,
    # relative resolved against moz-url base, entities unescaped.
    assert extract_html_anchor_urls(
        '<a href="https://h/doc.pdf">d</a> <a href="#frag">f</a>'
        '<a href="mailto:a@b.c">m</a><a href="javascript:x()">j</a>'
        '<a href="https://h/doc.pdf">again</a>'
        "<a href='/rel.zip?a=1&amp;b=2'>r</a>",
        base="https://h/dir/page") == \
        ["https://h/doc.pdf", "https://h/rel.zip?a=1&b=2"]
    assert extract_html_anchor_urls('<a href="file.txt">f</a>',
        base="https://h/dir/page") == ["https://h/dir/file.txt"]
    assert extract_html_anchor_urls("<p>no links</p>") == []
    # GitHub blob -> raw candidate; non-blob/non-GitHub untouched.
    assert github_raw_candidate(
        "https://github.com/o/r/blob/main/dir/f.pdf") == \
        "https://raw.githubusercontent.com/o/r/main/dir/f.pdf"
    assert github_raw_candidate(
        "https://github.com/o/r/releases/download/v1/a.zip") is None
    assert github_raw_candidate("https://h/blob/main/f") is None
    # Ordering: image > anchor (raw before blob) > page; dedupe.
    assert candidate_urls([
        ("https://github.com/o/r", PRIO_PAGE),
        ("https://github.com/o/r/blob/main/f.txt", PRIO_ANCHOR),
        ("https://h/pic.png", PRIO_IMAGE),
        ("https://github.com/o/r", PRIO_PAGE),
    ]) == ["https://h/pic.png",
           "https://raw.githubusercontent.com/o/r/main/f.txt",
           "https://github.com/o/r/blob/main/f.txt",
           "https://github.com/o/r"]
    assert unwrap_image_url(
        "https://www.google.com/imgres?imgurl=https%3A%2F%2Fh%2Fpic.jpg"
        "&imgrefurl=https%3A%2F%2Fpage%2F") == "https://h/pic.jpg"
    assert unwrap_image_url("https://h/pic.jpg") == "https://h/pic.jpg"
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    assert sniff_ext(png) == ".png"
    # Wrapper/extensionless URL + image bytes -> named with real ext.
    path, kind = process_download("https://h/photo", png,
                                  "application/octet-stream")
    assert path.endswith("photo.png") and kind == "image-url"
    assert process_download("https://h/pic.php?id=3", png,
                            "image/png")[0].endswith("pic.png")
    # Direct files save: pdf by ctype/sniff, zip by disposition name,
    # extensionless by ctype.
    path, kind = process_download("https://h/doc.pdf", b"%PDF-1.7 x",
                                  "application/pdf")
    assert path.endswith("doc.pdf") and kind == "file-url"
    assert process_download(
        "https://h/dl?id=3", b"PK\x03\x04zz", "application/zip",
        'attachment; filename="pack.zip"')[0].endswith("pack.zip")
    assert process_download(
        "https://h/dl", b"%PDF-1.7", "application/pdf"
        )[0].endswith("dl.pdf")
    assert disposition_name(
        "attachment; filename*=UTF-8''my%20file.zip") == "my file.zip"
    # Page links reject, by ctype and by sniffed HTML body.
    for ctype, body in (("text/html", b"<html>nope</html>"),
                        ("application/octet-stream",
                         b"<!DOCTYPE html><html>nope</html>")):
        try:
            process_download("https://h/page", body, ctype)
            raise AssertionError("page accepted")
        except ValueError as e:
            assert "page links not saved" in str(e)
    # Text policy: selections save, link drags do not.
    assert text_candidate("hello world", None, False) == "hello world\n"
    assert text_candidate("see https://h/x ok", None,
                          False).startswith("see https://")
    assert text_candidate("https://h/page", None, False) is None
    assert text_candidate("Title", '<a href="https://h/">Title</a>',
                          False) is None
    assert text_candidate("Title", None, True) is None
    assert text_candidate(None, "<p>Some <b>prose</b></p>",
                          False) == "Some prose\n"
    assert text_candidate(None, '<img src="https://h/p.png">',
                          False) is None
    print("self-test ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
        sys.exit(0)
    app = App()
    app.run(sys.argv)
    sys.exit(app.exit_code)
