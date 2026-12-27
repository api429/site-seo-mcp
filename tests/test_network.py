import socket
from email.message import Message
from unittest import TestCase
from unittest.mock import patch
from public_html import destination, public_address, fetch, LIMIT

HOSTS = ["example.com"]
URL = "https://example.com/"


class Network(TestCase):
    def test_outside_scope(self):
        for url in ("https://localhost/", "https://example.com@evil.example",
                    "http://example.com/", "https://example.com:8443/",
                    "https://127.0.0.1/", "https://example.com\n", "https://other.example.com"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                destination(url, HOSTS)

    def test_path(self):
        self.assertEqual(destination(URL+"x?y=1#top", HOSTS), ("example.com", "/x?y=1"))

    @patch("socket.getaddrinfo")
    def test_reject_mixed_dns(self, lookup):
        good = (socket.AF_INET, 0, 0, "", ("1.1.1.1", 443))
        lookup.return_value = [good]
        self.assertEqual(public_address("example.com"), "1.1.1.1")
        for addr in ("127.0.0.1", "10.0.0.1", "::1", "169.254.169.254", "224.0.0.1"):
            lookup.return_value = [good, (0, 0, 0, "", (addr, 443))]
            with self.assertRaises(ValueError):
                public_address("example.com")

    @patch("public_html.PinnedConnection")
    def test_redirect(self, conn):
        res = conn.return_value.getresponse.return_value.__enter__.return_value
        res.status = 302
        res.getheader.return_value = "https://other.example.com"
        with self.assertRaises(ValueError):
            fetch(URL, HOSTS)
        self.assertEqual(conn.call_count, 1)
        res.getheader.return_value = "/same"
        with self.assertRaisesRegex(ValueError, "redirects"):
            fetch(URL, HOSTS)

    @patch("public_html.PinnedConnection")
    def test_body(self, conn):
        res = conn.return_value.getresponse.return_value.__enter__.return_value
        res.status = 200
        res.headers = Message()
        res.headers["Content-Type"] = "text/html"
        res.getheader.return_value = "identity"
        res.read.return_value = b"x" * (LIMIT + 1)
        with self.assertRaisesRegex(ValueError, "MiB"):
            fetch(URL, HOSTS)
        res.read.return_value = b"hello"
        self.assertEqual(fetch(URL, HOSTS), ("hello", URL, []))
        res.headers.replace_header("Content-Type", "text/plain")
        with self.assertRaisesRegex(ValueError, "HTML"):
            fetch(URL, HOSTS)
