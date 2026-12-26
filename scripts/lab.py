"""Local failure lab: a tiny DNS resolver and web service, bound to 127.0.0.1 only.

    python -m scripts.lab                  # DNS on :15353, HTTP on :18080

Toggle faults while FaultLens is monitoring them:
    curl -X POST http://127.0.0.1:18080/lab/dns/servfail     # or timeout, nxdomain, ok
    curl -X POST http://127.0.0.1:18080/lab/web/500          # or 200
"""
import argparse
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import dns.message
import dns.rcode
import dns.rrset

DNS_MODES = ("ok", "servfail", "timeout", "nxdomain")


class Lab:
    def __init__(self, dns_port: int = 15353, http_port: int = 18080):
        self.dns_mode, self.web_status = "ok", 200
        self._stop = threading.Event()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", dns_port))
        self.sock.settimeout(0.2)
        self.dns_port = self.sock.getsockname()[1]
        lab = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status: int, text: str):
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(text)))
                self.end_headers()
                self.wfile.write(text.encode())

            def do_GET(self):
                if self.path == "/slow":
                    time.sleep(2)
                self.reply(lab.web_status, f"lab service {lab.web_status}\n")

            def do_POST(self):
                _, _, kind, value = (self.path + "///").split("/")[:4]
                if kind == "dns" and value in DNS_MODES:
                    lab.dns_mode = value
                elif kind == "web" and value in ("200", "500", "503"):
                    lab.web_status = int(value)
                else:
                    return self.reply(404, "unknown control\n")
                self.reply(200, f"dns={lab.dns_mode} web={lab.web_status}\n")

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", http_port), Handler)
        self.http_port = self.http.server_address[1]

    def _serve_dns(self):
        while not self._stop.is_set():
            try:
                wire, client = self.sock.recvfrom(4096)
                query = dns.message.from_wire(wire)
            except TimeoutError:
                continue
            except Exception:
                if self._stop.is_set():
                    return
                continue
            if self.dns_mode == "timeout":
                continue
            response = dns.message.make_response(query)
            question = query.question[0]
            if self.dns_mode == "servfail":
                response.set_rcode(dns.rcode.SERVFAIL)
            elif self.dns_mode == "nxdomain" or not str(question.name).endswith(".lab.test."):
                response.set_rcode(dns.rcode.NXDOMAIN)
            elif question.rdtype == 1:  # A
                response.answer.append(dns.rrset.from_text(question.name, 0, "IN", "A", "127.0.0.1"))
            self.sock.sendto(response.to_wire(), client)

    def start(self):
        threading.Thread(target=self._serve_dns, daemon=True).start()
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self._stop.set()
        self.http.shutdown()
        self.http.server_close()
        self.sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dns-port", type=int, default=15353)
    parser.add_argument("--http-port", type=int, default=18080)
    args = parser.parse_args()
    lab = Lab(args.dns_port, args.http_port).start()
    print(f"Lab DNS on 127.0.0.1:{lab.dns_port}, HTTP on http://127.0.0.1:{lab.http_port}  (Ctrl+C to stop)")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        lab.stop()
