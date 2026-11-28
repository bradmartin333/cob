"""Tiny server for the cob landing page and its tools.

Serves ./web as static files and a small JSON API for the groceries tool.
Standard library only, so the container needs no pip install.
"""
import hashlib
import json
import mimetypes
import os
import threading
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
WEB = ROOT / "web"
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
STAPLES = ROOT / "staples.json"
SAVED = DATA_DIR / "saved.json"
PHOTOS = DATA_DIR / "photo_cache.json"
SNIPPETS = DATA_DIR / "snippets.json"
OFF_URL = "https://search.openfoodfacts.org/search"
USER_AGENT = "cob-groceries/0.1 (personal household tool)"

lock = threading.Lock()


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, value):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def off_search(query, page_size=12):
    """Search Open Food Facts for products sold in Sweden."""
    params = urllib.parse.urlencode({
        "q": f'{query} countries:"en:sweden"',
        "page_size": page_size,
        "fields": "code,product_name,brands,quantity,image_front_url,image_front_small_url",
    })
    req = urllib.request.Request(f"{OFF_URL}?{params}", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            hits = json.load(resp).get("hits", [])
    except Exception:
        return None
    results = []
    for h in hits:
        brands = h.get("brands") or []
        if isinstance(brands, list):
            brands = ", ".join(b.split(":", 1)[-1] for b in brands)
        results.append({
            "code": h.get("code"),
            "name": h.get("product_name") or "",
            "brand": brands,
            "quantity": h.get("quantity") or "",
            "image": h.get("image_front_small_url") or h.get("image_front_url"),
        })
    return results


def photo_for(query, brand=""):
    """Best photo for a query, cached on disk. Misses are retried later.

    OFF ANDs every word, so a long query often finds nothing. Try the full
    query, then each word (longest first). Prefer a photo whose brand matches;
    otherwise fall back to the first photo found and mark it as not exact.
    Returns {"url": ..., "exact": bool}.
    """
    key = f"{query.strip().lower()}|{brand.strip().lower()}"
    with lock:
        cache = read_json(PHOTOS, {})
    if cache.get(key):
        return cache[key]
    words = sorted({w for w in query.split() if len(w) > 3}, key=len, reverse=True)
    terms = [query] + [w for w in words if w != query][:3]
    brand_l = brand.strip().lower()
    generic = None
    failed = False
    for term in terms:
        results = off_search(term, page_size=15)
        if results is None:
            failed = True
            continue
        for r in results:
            if not r["image"]:
                continue
            if brand_l and brand_l in f'{r["name"]} {r["brand"]}'.lower():
                found = {"url": r["image"], "exact": True}
                with lock:
                    cache = read_json(PHOTOS, {})
                    cache[key] = found
                    write_json(PHOTOS, cache)
                return found
            generic = generic or {"url": r["image"], "exact": False}
    if generic and not failed:
        with lock:
            cache = read_json(PHOTOS, {})
            cache[key] = generic
            write_json(PHOTOS, cache)
    return generic or {"url": None, "exact": False}


def clean_snippet(data, base=None):
    """Validate a snippet: label and value required, tags a list or comma string."""
    item = dict(base or {})
    for f in ("label", "value"):
        item[f] = str(data.get(f, item.get(f, "")) or "").strip()[:500]
    if not item["label"] or not item["value"]:
        return None
    tags = data.get("tags", item.get("tags", []))
    if isinstance(tags, str):
        tags = tags.split(",")
    seen = []
    for t in tags if isinstance(tags, list) else []:
        t = str(t).strip().lower()[:30]
        if t and t not in seen:
            seen.append(t)
    item["tags"] = seen[:10]
    item["pinned"] = bool(data.get("pinned", item.get("pinned", False)))
    return item


def snippet_id(path):
    """'/api/snippets/abc' -> 'abc'; '' for the collection; None if not a snippets route."""
    if path == "/api/snippets":
        return ""
    prefix = "/api/snippets/"
    return urllib.parse.unquote(path[len(prefix):]) if path.startswith(prefix) else None


class Handler(BaseHTTPRequestHandler):
    server_version = "cob/0.1"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

    def send_json(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        length = min(int(self.headers.get("Content-Length") or 0), 64 * 1024)
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return None

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(url.query)
        if url.path == "/api/snippets":
            with lock:
                return self.send_json(read_json(SNIPPETS, []))
        if url.path == "/api/staples":
            return self.send_json(read_json(STAPLES, []))
        if url.path == "/api/saved":
            with lock:
                return self.send_json(read_json(SAVED, []))
        if url.path == "/api/photo":
            q = (qs.get("q") or [""])[0].strip()
            if not q:
                return self.send_json({"error": "missing q"}, 400)
            brand = (qs.get("brand") or [""])[0]
            return self.send_json(photo_for(q, brand))
        if url.path == "/api/search":
            q = (qs.get("q") or [""])[0].strip()
            if not q:
                return self.send_json({"error": "missing q"}, 400)
            results = off_search(q)
            if results is None:
                return self.send_json({"error": "Open Food Facts is unavailable"}, 502)
            return self.send_json(results)
        self.serve_static(url.path)

    def write_snippet(self, item_id):
        """Create (item_id empty) or update one snippet."""
        data = self.read_body()
        if not isinstance(data, dict):
            return self.send_json({"error": "bad json"}, 400)
        with lock:
            items = read_json(SNIPPETS, [])
            old = next((i for i in items if i["id"] == item_id), None) if item_id else None
            if item_id and not old:
                return self.send_json({"error": "not found"}, 404)
            item = clean_snippet(data, old)
            if not item:
                return self.send_json({"error": "need label and value"}, 400)
            if old:
                items = [item if i["id"] == item_id else i for i in items]
            else:
                item["id"] = uuid.uuid4().hex[:12]
                items.append(item)
            write_json(SNIPPETS, items)
        self.send_json(item, 200 if old else 201)

    def do_PUT(self):
        item_id = snippet_id(self.path)
        if not item_id:
            return self.send_json({"error": "not found"}, 404)
        self.write_snippet(item_id)

    def do_POST(self):
        if snippet_id(self.path) == "":
            return self.write_snippet("")
        if self.path != "/api/saved":
            return self.send_json({"error": "not found"}, 404)
        item = self.read_body()
        if not isinstance(item, dict) or not item.get("id") or not item.get("sv"):
            return self.send_json({"error": "need id and sv"}, 400)
        keep = {k: str(item.get(k) or "")[:500] for k in ("id", "sv", "en", "why", "image", "brand", "category")}
        with lock:
            saved = [s for s in read_json(SAVED, []) if s["id"] != keep["id"]]
            saved.append(keep)
            write_json(SAVED, saved)
        self.send_json(keep, 201)

    def do_DELETE(self):
        item_id = snippet_id(self.path)
        if item_id:
            with lock:
                write_json(SNIPPETS, [i for i in read_json(SNIPPETS, []) if i["id"] != item_id])
            return self.send_json({"ok": True})
        prefix = "/api/saved/"
        if not self.path.startswith(prefix):
            return self.send_json({"error": "not found"}, 404)
        item_id = urllib.parse.unquote(self.path[len(prefix):])
        with lock:
            saved = [s for s in read_json(SAVED, []) if s["id"] != item_id]
            write_json(SAVED, saved)
        self.send_json({"ok": True})

    def serve_static(self, path):
        rel = urllib.parse.unquote(path).lstrip("/")
        target = (WEB / rel).resolve()
        if target.is_dir():
            target = target / "index.html"
        if WEB not in target.parents or not target.is_file():
            return self.send_json({"error": "not found"}, 404)
        body = target.read_bytes()
        if target.suffix == ".html":
            # Cloudflare caches .css by extension and ignores redeploys, so tag
            # the stylesheet URL with a content hash: new CSS => new URL.
            css = (WEB / "style.css").read_bytes()
            v = hashlib.sha1(css).hexdigest()[:10]
            body = body.replace(b'href="/style.css"', f'href="/style.css?v={v}"'.encode())
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("javascript") else ctype)
        self.send_header("Content-Length", str(len(body)))
        # No validators are sent, so without this browsers/proxies heuristically
        # cache style.css and keep serving a stale copy after a redeploy.
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"Listening on :{port}, data in {DATA_DIR}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
