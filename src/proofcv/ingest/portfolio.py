import http.client
import ipaddress
import socket
import ssl
from html.parser import HTMLParser
from time import monotonic
from urllib.parse import urlsplit

from proofcv.ingest.documents import IngestError


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.hidden += 1
        elif tag in {"p", "div", "li", "br", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str):
        super().__init__(host, timeout=5)
        self.address = address

    def connect(self):
        raw = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def fetch(url: str, allowed_hosts: frozenset[str]) -> bytes:
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.hostname not in allowed_hosts
            or parts.port not in {None, 443} or parts.username or parts.password or parts.query
            or len(url) > 500):
        raise IngestError("Use an approved public HTTPS host and a URL without credentials or query parameters.")
    try:
        addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
        public = [item[4][0] for item in addresses if ipaddress.ip_address(item[4][0]).is_global]
        if not public or len(public) != len(addresses):
            raise IngestError("Portfolio host must resolve only to public IP addresses.")
        deadline = monotonic() + 15
        connection = PinnedHTTPS(parts.hostname, public[0])
        try:
            connection.request("GET", parts.path or "/", headers={"Accept": "text/html, text/plain"})
            response = connection.getresponse()
            if response.status != 200 or response.headers.get_content_type() not in {"text/html", "text/plain"}:
                raise IngestError("The portfolio URL must return public HTML or plain text directly.")
            data = bytearray()
            while chunk := response.read1(16_384):
                data.extend(chunk)
                if len(data) > 250_000 or monotonic() > deadline:
                    raise IngestError("Portfolio response exceeded the size or time limit.")
            if response.headers.get_content_type() == "text/html":
                parser = PageText()
                parser.feed(data.decode("utf-8", errors="replace"))
                return "".join(parser.parts).encode()
            return bytes(data)
        finally:
            connection.close()
    except (OSError, http.client.HTTPException) as exc:
        raise IngestError("Portfolio could not be reached. Paste the relevant text instead.") from exc
