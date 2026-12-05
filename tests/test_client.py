import io, json, tempfile, unittest, urllib.error
from compass.client import ApiError, Client
from compass.config import Settings


class FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


class ClientTest(unittest.TestCase):
    def make(self, responses, ttl=3600):
        calls = []
        def opener(req, timeout=0):
            calls.append(req.full_url)
            r = responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return FakeResp(json.dumps(r).encode())
        s = Settings(api_key="", cache_ttl=ttl)
        self.tmp = tempfile.TemporaryDirectory()
        return Client(s, self.tmp.name, opener=opener, sleep=lambda *_: None), calls

    def tearDown(self):
        if hasattr(self, 'tmp'):
            self.tmp.cleanup()

    def test_retry_then_cache(self):
        err = urllib.error.HTTPError("u", 429, "slow down", {}, None)
        c, calls = self.make([err, {"ok": 1}])
        self.assertEqual(c.get("/ping"), {"ok": 1})
        self.assertEqual(c.get("/ping"), {"ok": 1})       # second read from disk cache
        self.assertEqual(len(calls), 2)
        self.assertEqual((c.calls, c.cache_hits), (1, 1))

    def test_hard_error(self):
        c, _ = self.make([urllib.error.HTTPError("u", 401, "no", {}, None)])
        with self.assertRaises(ApiError):
            c.get("/onchain/x")

    def test_retry_after_header_is_honoured(self):
        waits = []
        err = urllib.error.HTTPError("u", 429, "slow down", {"Retry-After": "7"}, None)
        c, _ = self.make([err, {"ok": 1}])
        c._sleep = waits.append
        c.get("/ping")
        self.assertEqual(waits[0], 7)
        self.assertEqual(c.retries, 1)

    def test_time_budget_stops_retry_loop(self):
        c, calls = self.make([{"ok": 1}])
        c.deadline = 0          # already past: CI must fail fast, not hang on 429s
        with self.assertRaises(ApiError):
            c.get("/ping")
        self.assertEqual(calls, [])

    def test_key_header_never_in_url(self):
        s = Settings(api_key="SECRET", plan="pro")
        self.assertNotIn("SECRET", Client(s, "/tmp").url("/ping"))
        self.assertIn("pro-api", s.base_url)
        self.assertEqual(list(s.headers), ["x-cg-pro-api-key"])


if __name__ == "__main__":
    unittest.main()
