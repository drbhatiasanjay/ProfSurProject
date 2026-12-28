"""Exercise the production Nginx policy with disposable HTTP fixtures and no database."""

import http.client
import shutil
import socket
import subprocess
import threading
import time
import unittest
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "a" * 64


class Upstream(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/auth/gateway-session":
            allowed = self.headers.get("Cookie") in {"fixture=viewer", "fixture=admin"}
            self.send_response(204 if allowed else 401)
        else:
            self.send_response(200)
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *args):
        pass


def request(port, method, path, role=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request(method, path, headers={"Cookie": f"fixture={role}"} if role else {})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


@contextmanager
def run_gateway(tmp_path, enabled):
    nginx = shutil.which("nginx")
    assert nginx, "Install Nginx with auth_request support to run the gateway regression"
    with ExitStack() as stack:
        servers = [stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Upstream)) for _ in range(2)]
        for server in servers:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        profile = tmp_path / "profile.conf"
        profile.write_text(f"set $profsur_review_only {int(enabled)};\n", encoding="utf-8")
        production = (ROOT / "config/unified.nginx.conf").read_text(encoding="utf-8")
        config = (
            production.replace("listen 8080;", f"listen 127.0.0.1:{port};")
            .replace("127.0.0.1:8000", f"127.0.0.1:{servers[0].server_port}")
            .replace("127.0.0.1:8011", f"127.0.0.1:{servers[1].server_port}")
            .replace("include /run/profsur-review-mode.*.conf;", f"include {profile};")
        )
        site = tmp_path / "nginx.conf"
        paths = "".join(
            f"{kind}_temp_path {tmp_path}/{kind};\n"
            for kind in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi")
        )
        site.write_text(
            f"pid {tmp_path}/nginx.pid;\nerror_log stderr;\nevents {{}}\nhttp {{access_log off;\n{paths}{config}\n}}",
            encoding="utf-8",
        )
        process = subprocess.Popen(
            [nginx, "-e", "stderr", "-p", str(tmp_path), "-c", str(site), "-g", "daemon off;"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        try:
            for _ in range(40):
                if process.poll() is not None:
                    raise RuntimeError(process.stderr.read().decode())
                try:
                    request(port, "GET", "/api/version")
                    break
                except OSError:
                    time.sleep(.05)
            else:
                raise RuntimeError("Nginx did not start")
            yield port
        finally:
            process.terminate()
            process.communicate(timeout=8)


def verify_reads_and_exports(port, review):
    idf = f"/api/v1/export/idf?symbol=APPL_CONT&document_sha256={DIGEST}"
    assert request(port, "GET", idf + "&mode=diagnostic")[0] == 401
    for role in ("viewer", "admin"):
        for path in (
            "/api/v1/pre-ipo/APPL_CONT/financial-observations",
            f"/api/v1/pre-ipo/APPL_CONT/verified-filing-pdf?issuer_id=appl&document_sha256={DIGEST}",
            f"/api/v1/pre-ipo/APPL_CONT/reviewed-calculations?document_sha256={DIGEST}",
            idf + "&mode=diagnostic&fmt=yaml",
        ):
            assert request(port, "GET", path, role)[0] == 200
        for path in (idf, idf + "&mode=statutory", idf + "&mode=diagnostic&mode=statutory",
                     "/api/v1/export/excel"):
            status, body = request(port, "GET", path, role)
            assert status == (403 if review else 200)
            if review:
                assert b"REVIEW_ONLY_ACTION_BLOCKED" in body


def verify_writes_and_authentication(port, review):
    for role in ("viewer", "admin"):
        for path in (
            "/api/pre-ipo/offline/upload",
            "/api/pre-ipo/offline/load",
            "/api/v1/pre-ipo/APPL_CONT/peers/refresh-hybrid",
            "/api/v1/pre-ipo/APPL_CONT/evidence/review",
            "/api/ai/sessions",
        ):
            status, body = request(port, "POST", path, role)
            assert status == (403 if review else 200)
            if review:
                assert b"REVIEW_ONLY_ACTION_BLOCKED" in body
        assert request(port, "POST", "/api/auth/login")[0] == 200
        assert request(port, "POST", "/api/auth/logout", role)[0] == 200


class GatewayPolicyTests(unittest.TestCase):
    def verify_profile(self, review):
        with TemporaryDirectory() as directory, run_gateway(Path(directory), review) as port:
            verify_reads_and_exports(port, review)
            verify_writes_and_authentication(port, review)

    def test_read_only_profile(self):
        self.verify_profile(True)

    def test_normal_profile(self):
        self.verify_profile(False)


if __name__ == "__main__":
    unittest.main()
