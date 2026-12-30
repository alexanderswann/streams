"""A folder over HTTP as `python3 -m http.server` serves it, plus byte ranges (206), as GitHub Pages answers them: the
map pages read their vector tiles (map.pmtiles, detail.pmtiles, land.pmtiles: tiles.py) a few KB at a time by range,
and http.server (Python 3.11) answers a range request with the whole file, which the pmtiles reader refuses. For the
previews of output/ and phone/ (.claude/launch.json) and any build looked at in a browser.
Usage: serve.py <port> [--directory <folder>] [--bind <address>] [--max-age <seconds>: what a browser may keep, 600 on GitHub Pages]"""
import argparse, functools, http.server, os, re


class Handler(http.server.SimpleHTTPRequestHandler):
    max_age = None

    def end_headers(self):
        if self.max_age is not None:
            self.send_header("Cache-Control", f"max-age={self.max_age}")
        super().end_headers()

    def send_head(self):
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "").strip())
        path = self.translate_path(self.path)
        if not m or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        a, b = int(m.group(1)), min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        if a > b:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(a)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Last-Modified", self.date_time_string(os.path.getmtime(path)))
        self.end_headers()
        self._left = b - a + 1
        return f

    def copyfile(self, source, outputfile):
        left = getattr(self, "_left", None)
        if left is None:
            return super().copyfile(source, outputfile)
        self._left = None
        while left > 0:
            buf = source.read(min(65536, left))
            if not buf:
                break
            outputfile.write(buf)
            left -= len(buf)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("port", type=int, nargs="?", default=8000)
    ap.add_argument("--directory", "-d", default=os.getcwd())
    ap.add_argument("--bind", "-b", default="")
    ap.add_argument("--max-age", type=int)
    a = ap.parse_args()
    Handler.max_age = a.max_age
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    srv = http.server.ThreadingHTTPServer((a.bind, a.port), functools.partial(Handler, directory=a.directory))
    print(f"serving {a.directory} on port {a.port} (byte ranges too)", flush=True)
    srv.serve_forever()
