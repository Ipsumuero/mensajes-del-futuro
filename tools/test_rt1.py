"""Tests for rt1.py. Run:  python3 -m unittest discover tools
The block data below is a synthetic FIXTURE, not real Bitcoin blocks."""
import datetime as dt
import hashlib
import json
import os
import tempfile
import unittest

import rt1

BASE_TIME = 1_800_000_000  # synthetic


def fake_hash(h):
    return ("0" * 19 + hashlib.sha256(b"fixture-%d" % h).hexdigest())[:64]


def make_fixture(tip=1300):
    blocks = {str(h): {"hash": fake_hash(h), "time": BASE_TIME + 600 * (h - 1000)} for h in range(1000, tip + 1)}
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump({"tip": tip, "blocks": blocks}, f)
    f.close()
    return f.name


class ParseTests(unittest.TestCase):
    def test_valid(self):
        m = rt1.parse_line("RT1 BTC 1200 ABCDEF0123456789 Hola desde 2061")
        self.assertEqual(m["height"], 1200)
        self.assertEqual(m["proof"], "abcdef0123456789")
        self.assertEqual(m["payload"], "Hola desde 2061")

    def test_wrappers(self):
        self.assertIsNotNone(rt1.parse_line("  `RT1 BTC 5 0123456789`  "))
        self.assertIsNotNone(rt1.parse_line("> RT1 BTC 5 0123456789"))

    def test_invalid(self):
        for s in ["RT1 BTC 5 012345678", "RT2 BTC 5 0123456789", "RT1 ETH 5 0123456789",
                  "RT1 BTC x 0123456789", "RT1 BTC 5 0123456789 " + "x" * 281, "hello"]:
            self.assertIsNone(rt1.parse_line(s), s)

    def test_find_lines(self):
        text = "RT1: hello\n\n### Tu línea\n\nRT1 BTC 1200 0123456789abcdef\n\nnoise\nRT1 BTC 1201 0123456789"
        self.assertEqual(len(rt1.find_lines(text)), 2)


class EvaluateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = make_fixture()
        cls.src = rt1.Cached(rt1.FixtureSource(cls.fx))

    @classmethod
    def tearDownClass(cls):
        os.unlink(cls.fx)

    def msg(self, h, n=16, wrong=False):
        proof = fake_hash(h)[-n:]
        if wrong:
            proof = ("f" if proof[0] != "f" else "e") + proof[1:]
        return rt1.parse_line("RT1 BTC %d %s" % (h, proof))

    def t(self, h):
        return dt.datetime.fromtimestamp(BASE_TIME + 600 * (h - 1000), dt.timezone.utc)

    def test_pending(self):
        self.assertEqual(rt1.evaluate(self.msg(1296), self.src, record_time=self.t(1100))["status"], rt1.PENDING)
        self.assertEqual(rt1.evaluate(self.msg(1295), self.src, record_time=self.t(1100))["status"], rt1.VERIFIED)

    def test_verified_offchain(self):
        r = rt1.evaluate(self.msg(1250), self.src, record_time=self.t(1250 - 145))
        self.assertEqual(r["status"], rt1.VERIFIED)

    def test_margin(self):
        # recorded after block (1250-144) was mined -> too late
        r = rt1.evaluate(self.msg(1250), self.src, record_time=self.t(1250 - 143))
        self.assertEqual(r["status"], rt1.TOO_LATE)

    def test_bitcoin_channel(self):
        self.assertEqual(rt1.evaluate(self.msg(1250), self.src, record_height=1249)["status"], rt1.VERIFIED)
        self.assertEqual(rt1.evaluate(self.msg(1250), self.src, record_height=1250)["status"], rt1.TOO_LATE)

    def test_no_match(self):
        r = rt1.evaluate(self.msg(1250, wrong=True), self.src, record_time=self.t(1000))
        self.assertEqual(r["status"], rt1.NO_MATCH)

    def test_untimed(self):
        self.assertEqual(rt1.evaluate(self.msg(1250), self.src)["status"], rt1.MATCH_UNTIMED)

    def test_strength(self):
        # 10 hex digits: fine for 1 candidate, weak for 10,000 candidates
        self.assertEqual(rt1.evaluate(self.msg(1250, 10), self.src, record_time=self.t(1000),
                                      candidates=1)["status"], rt1.VERIFIED)
        self.assertEqual(rt1.evaluate(self.msg(1250, 10), self.src, record_time=self.t(1000),
                                      candidates=10_000)["status"], rt1.WEAK_MATCH)


class LedgerTests(unittest.TestCase):
    def test_ingest_and_status(self):
        fx = make_fixture()
        d = tempfile.mkdtemp()
        ledger = os.path.join(d, "messages.jsonl")
        seals = os.path.join(d, "seals")
        created = dt.datetime.fromtimestamp(BASE_TIME + 600 * 100, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        good = "RT1 BTC 1280 %s Q5=Y" % fake_hash(1280)[-16:]
        event = {"action": "opened", "issue": {"number": 7, "title": "RT1: hola", "created_at": created,
                                               "html_url": "https://example.invalid/issues/7",
                                               "body": "### Tu línea\n\n" + good + "\nRT1 BTC 1281 00000000000000aa"}}
        new = rt1.ingest_github_event(event, ledger, seals, "owner/repo")
        self.assertEqual([e["id"] for e in new], ["gh-issue-7-1", "gh-issue-7-2"])
        self.assertEqual(rt1.ingest_github_event(event, ledger, seals, "owner/repo"), [])  # idempotent
        self.assertTrue(os.path.exists(os.path.join(seals, "gh-issue-7-1.txt")))
        src = rt1.Cached(rt1.FixtureSource(fx))
        s = rt1.summarize(rt1.evaluate_ledger(rt1.read_ledger(ledger), src), src.tip())
        self.assertEqual(s["messages"], 2)
        self.assertEqual(s["verified"], 1)
        self.assertEqual(s["counts"].get(rt1.NO_MATCH), 1)
        self.assertIn("gh-issue-7-1", rt1.status_markdown(s))
        os.unlink(fx)


class UptimeTests(unittest.TestCase):
    def test_ignite_heartbeats_ranges(self):
        fx = make_fixture()
        src = rt1.Cached(rt1.FixtureSource(fx))
        root = tempfile.mkdtemp()
        self.assertIsNone(rt1.heartbeat(src, root))                      # not on yet
        self.assertEqual(rt1.uptime_summary(root), {"switched_on": False})
        t0 = dt.datetime(2026, 12, 16, 18, 42, 7, tzinfo=dt.timezone.utc)
        path, rec = rt1.ignite(src, root, by="someone", note="Estamos escuchando", now=t0)
        self.assertEqual(rec["after_block"]["height"], 1300)
        self.assertEqual(rec["after_block"]["hash"], fake_hash(1300))
        with self.assertRaises(FileExistsError):                          # only once, ever
            rt1.ignite(src, root, now=t0)
        days = [0, 1, 2, 5, 6]                                            # a gap on days 3-4
        for d in days:
            self.assertIsNotNone(rt1.heartbeat(src, root, now=t0 + dt.timedelta(days=d)))
        self.assertIsNone(rt1.heartbeat(src, root, now=t0 + dt.timedelta(days=6, hours=2)))  # once per day
        up = rt1.uptime_summary(root)
        self.assertTrue(up["switched_on"])
        self.assertEqual(up["days_listening"], 5)
        self.assertEqual(up["ranges"], [["2026-12-16", "2026-12-18"], ["2026-12-21", "2026-12-22"]])
        self.assertTrue(os.path.exists(os.path.join(root, "uptime/2026/12/2026-12-21.json")))
        os.unlink(fx)


if __name__ == "__main__":
    unittest.main()
