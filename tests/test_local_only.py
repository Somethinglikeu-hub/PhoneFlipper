import unittest

from backend.local_only import rejection_reason

HOST = "127.0.0.1:8765"
SHELL = "/api/adb/shell"


def allowed(path=SHELL, **headers):
    headers.setdefault("host", HOST)
    return rejection_reason(path, {k.replace("_", "-"): v for k, v in headers.items()}) is None


class LocalOnlyTests(unittest.TestCase):
    def test_own_page(self):
        self.assertTrue(allowed(origin=f"http://{HOST}", sec_fetch_site="same-origin"))
        self.assertTrue(allowed(host="localhost:8765", origin="http://localhost:8765"))

    def test_scripts_without_browser_headers(self):
        self.assertTrue(allowed("/health"))
        self.assertTrue(allowed("/api/capabilities"))

    def test_typed_address_and_link_to_the_page(self):
        self.assertTrue(allowed("/", sec_fetch_site="none"))
        self.assertTrue(allowed("/", sec_fetch_site="cross-site"))

    def test_foreign_origin(self):
        for origin in ("https://evil.example", "null", "", "http://127.0.0.1:9999",
                       "http://127.0.0.1:8765.evil.example", "http://["):
            with self.subTest(origin=origin):
                self.assertFalse(allowed(origin=origin))

    def test_foreign_request_without_origin(self):
        self.assertFalse(allowed(sec_fetch_site="cross-site"))
        self.assertFalse(allowed(sec_fetch_site="same-site"))

    def test_dns_rebinding(self):
        for host in ("evil.example:8765", "127.0.0.1.evil.example", "", "[", "evil@example"):
            with self.subTest(host=host):
                self.assertFalse(allowed("/health", host=host, origin=f"http://{host}"))


if __name__ == "__main__":
    unittest.main()
