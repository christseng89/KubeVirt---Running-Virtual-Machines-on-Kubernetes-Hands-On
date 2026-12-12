import collections
import fcntl
import hmac
import json
import os
import pathlib
import re
import ssl
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, urlopen

Path = pathlib.Path
APP = Path("/app")
SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")


def scale(count):
    endpoint = ("https://kubernetes.default.svc/apis/kubevirt.io/v1/namespaces/"
                "autoqa/virtualmachineinstancereplicasets/autoqa/scale")
    req = Request(endpoint, json.dumps({"spec": {"replicas": count}}).encode(),
                  {"Authorization": "Bearer " + (SA / "token").read_text().strip(),
                   "Content-Type": "application/merge-patch+json"}, method="PATCH")
    with urlopen(req, context=ssl.create_default_context(cafile=str(SA / "ca.crt")),
                 timeout=10) as response:
        # The Scale API omits replicas when the desired count is zero.
        actual = json.load(response)["spec"].get("replicas", 0)
        if actual != count:
            raise RuntimeError(f"Requested {count} workers, API returned {actual}")
        print("Desired workers", actual)


class Queue:
    def __init__(self, cases, directory):
        if not cases or len(set(cases)) != len(cases) or any(
                not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", c) for c in cases):
            raise ValueError("Expected unique, safe case IDs")
        self.pending = collections.deque(cases)
        self.directory = directory
        self.active = {}
        self.attempts = collections.Counter()
        self.results = {}

    def finish(self, case, code, output):
        (self.directory / (case + ".log")).write_text(output)
        with (self.directory / "results.jsonl").open("a") as stream:
            print(json.dumps(dict(case=case, code=code, attempts=self.attempts[case])), file=stream)
        self.results[case] = code
        del self.active[case]
        print(case, code, "remaining", len(self.pending) + len(self.active))

    def expire(self):
        for case, (_, deadline) in list(self.active.items()):
            if time.monotonic() >= deadline:
                if self.attempts[case] >= 3:
                    self.finish(case, 125, "Worker lease expired three times")
                else:
                    del self.active[case]
                    self.pending.append(case)

    def claim(self):
        if not self.pending:
            return {}
        case = self.pending.popleft()
        lease = uuid.uuid4().hex
        self.active[case] = (lease, time.monotonic() + 1020)
        self.attempts[case] += 1
        return dict(case=case, lease=lease)

    def submit(self, data):
        case = data["case"]
        if case in self.active and self.active[case][0] == data["lease"]:
            self.finish(case, int(data["code"]), str(data["output"]))


class SecureServer(HTTPServer):
    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(5)
        return self.tls.wrap_socket(conn, server_side=True), addr


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("Authorization", ""), self.server.auth):
            return self.send_error(403)
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 524288:
            return self.send_error(400)
        try:
            data = json.loads(self.rfile.read(size))
            if self.path == "/result":
                self.server.queue.submit(data)
                reply = {}
            elif self.path == "/claim":
                reply = self.server.queue.claim()
            else:
                return self.send_error(404)
        except (ValueError, KeyError, TypeError):
            return self.send_error(400)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


def main():
    if sys.argv[1:] == ["stop"]:
        scale(0)
        return 0
    lock = open("/reports/.lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    directory = Path("/reports") / os.environ["HOSTNAME"]
    directory.mkdir()
    cases = (APP / "cases.txt").read_text().splitlines()
    queue = Queue(cases, directory)
    (directory / "cases.txt").write_text("\n".join(cases) + "\n")
    print("Run", directory, "cases", len(cases))
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain("/tls/tls.crt", "/tls/tls.key")
    with SecureServer(("", 8443), Handler) as server:
        server.auth = "Bearer " + Path("/tls/token").read_text().strip()
        server.queue = queue
        server.tls = tls
        server.timeout = 1
        end = time.monotonic() + 37800
        try:
            scale(2)
            while queue.pending or queue.active:
                if time.monotonic() >= end:
                    raise TimeoutError("Suite incomplete")
                queue.expire()
                server.handle_request()
        finally:
            scale(0)
    failed = sum(code != 0 for code in queue.results.values())
    print("Total", len(cases), "failed", failed)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
