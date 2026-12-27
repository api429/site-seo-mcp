"""Fetch one small public HTML document. No proxies, credentials or browser state."""
import http.client
import ipaddress
import re
import socket
import ssl
from urllib.parse import urljoin, urlsplit, quote

LIMIT = 1_048_576
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def hostname(name):
    labels = name.lower().split(".")
    if (len(name) > 253 or len(labels) < 2 or not labels[-1].isalpha()
            or labels[-1] in {"local", "internal", "localhost", "onion", "lan"}
            or not all(LABEL.fullmatch(label) for label in labels)):
        raise ValueError("Expected an ASCII DNS hostname, without a port")
    return name.lower()


def destination(url, allowed):
    if (len(url) > 4096 or "\\" in url
            or any(ord(c) <= 32 or ord(c) == 127 for c in url)):
        raise ValueError("Invalid URL")
    p = urlsplit(url)
    host = hostname(p.hostname or "")
    if (p.scheme != "https" or p.netloc.lower() not in {host, host + ":443"}
            or host not in allowed):
        raise ValueError("Expected an authorized HTTPS hostname on port 443")
    target = p.path or "/"
    if p.query:
        target += "?" + p.query
    return host, quote(target, safe="/?=&:+;@,$!~*'()%-._")


def public_address(host):
    # DNS is consulted once per hop. Never pass the name to connect().
    answers = socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM)
    ipv4 = []
    for family, _, _, _, sockaddr in answers:
        addr = ipaddress.ip_address(sockaddr[0])
        if (not addr.is_global or addr.is_multicast or addr.is_reserved
                or addr.is_loopback or addr.is_link_local or addr.is_unspecified):
            raise ValueError("Non-public DNS answer")
        if family == socket.AF_INET and addr.version == 4:
            ipv4.append(str(addr))
    if not ipv4:
        raise ValueError("Public IPv4 address required")
    return ipv4[0]


class PinnedConnection(http.client.HTTPSConnection):
    def connect(self):
        ip = public_address(self.host)
        context = ssl.create_default_context()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
            raw.settimeout(8)
            raw.connect((ip, 443))
            self.sock = context.wrap_socket(raw, server_hostname=self.host)


def fetch(url, allowed):
    for hop in range(4):
        host, path = destination(url, allowed)
        con = PinnedConnection(host, timeout=8)
        try:
            con.request("GET", path, headers={"User-Agent": "PublicHtmlCheck/1.0",
                                              "Accept": "text/html,application/xhtml+xml",
                                              "Accept-Encoding": "identity"})
            with con.getresponse() as res:
                if res.status in {301, 302, 303, 307, 308}:
                    location = res.getheader("Location")
                    if not location or hop == 3:
                        raise ValueError("Invalid redirect or more than three redirects")
                    url = urljoin(url, location)
                    continue
                if res.status != 200:
                    raise ValueError(f"HTTP {res.status}")
                if res.headers.get_content_type() not in {"text/html", "application/xhtml+xml"}:
                    raise ValueError("HTML required")
                if res.getheader("Content-Encoding", "identity").lower() != "identity":
                    raise ValueError("Compressed response refused")
                body = res.read(LIMIT + 1)
                if len(body) > LIMIT:
                    raise ValueError("Document exceeds 1 MiB")
                charset = res.headers.get_content_charset("utf-8")
                if charset not in {"utf-8", "utf8", "us-ascii", "windows-1251", "iso-8859-1"}:
                    raise ValueError("Unsupported encoding")
                return body.decode(charset), url, res.headers.get_all("X-Robots-Tag", [])
        except (OSError, http.client.HTTPException, UnicodeError):
            raise ValueError("Could not retrieve public HTML safely") from None
        finally:
            con.close()
