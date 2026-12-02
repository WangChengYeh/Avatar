"""Serves the demo and takes the frames the page renders (POST /frame?i=N, a JPEG) into frames/."""
import http.server, os, socket, sys, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); FRAMES = os.path.join(HERE, 'frames')


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=HERE, **k)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store'); super().end_headers()

    def do_POST(self):
        u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
        if u.path != '/frame':
            self.send_error(404); return
        i = int(q['i'][0]); sub = os.path.basename(q.get('run', ['run'])[0]); d = os.path.join(FRAMES, sub); os.makedirs(d, exist_ok=True)
        body = self.rfile.read(int(self.headers['Content-Length']))
        open(os.path.join(d, f'{i:05d}.jpg'), 'wb').write(body)
        self.send_response(204); self.end_headers()

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    class Both(http.server.ThreadingHTTPServer):          # localhost is ::1 in some browsers and 127.0.0.1 in others
        address_family = socket.AF_INET6

        def server_bind(self):
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0); super().server_bind()
    Both(('::', port), H).serve_forever()
