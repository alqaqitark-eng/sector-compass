import json, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from compass import build, config, report
from tests.fixtures import raw


def settings(**kw):
    s = config.Settings(api_key="", constituents_per_sector=8)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


class Compute(unittest.TestCase):
    def setUp(self):
        self.snap = build.compute(raw(), settings(), now=datetime(2026, 12, 5, tzinfo=timezone.utc))

    def test_scope_rules(self):
        ids = {t["id"] for t in self.snap["tokens"].values()}
        self.assertEqual(ids, {"alpha", "beta", "gamma"})       # meme, stable, multichain, SOL removed
        self.assertEqual(self.snap["multichain_left_out"], 1)

    def test_sectors(self):
        s = {x["name"]: x for x in self.snap["sectors"]}
        self.assertEqual(s["AI & agents"]["tokens"], 2)
        self.assertAlmostEqual(s["AI & agents"]["share"] + s["DePIN"]["share"], 100.0)
        self.assertEqual(s["AI & agents"]["trending_hits"], ["GAM"])
        self.assertEqual(s["AI & agents"]["signals"]["narrative"], "pos")
        self.assertGreater(s["AI & agents"]["rrg"]["x"], 100)   # outperforms the benchmark
        self.assertEqual(s["DePIN"]["rrg"]["quadrant"], "Lagging")
        self.assertIn(s["AI & agents"]["global"]["category"], {"AI"})

    def test_name_screen_removes_yield_perp_and_bridged_receipts(self):
        r = raw()
        for i in ("jupiter-perpetuals-liquidity-provider-token", "kyros-restaked-sol", "wrapped-ethereum-sollet"):
            r["coins_list"].append({"id": i, "platforms": {"solana": i + "Mint"}})
            r["ecosystem"].append(dict(r["ecosystem"][0], id=i, name=i))
        ids = {t["id"] for t in build.compute(r, settings())["tokens"].values()}
        self.assertEqual(ids, {"alpha", "beta", "gamma"})

    def test_include_multichain(self):
        snap = build.compute(raw(), settings(solana_only=False))
        self.assertIn("multi", {t["id"] for t in snap["tokens"].values()})

    def test_note_and_markdown(self):
        n = report.note(self.snap)
        kinds = [i["kind"] for i in n["items"]]
        for k in ("headline", "momentum", "rotation", "breadth", "narrative", "board"):
            self.assertIn(k, kinds)
        md = report.markdown(self.snap, n)
        self.assertIn("| AI & agents |", md)

    def test_write_outputs_is_idempotent_per_day(self):
        with tempfile.TemporaryDirectory() as d:
            build.write_outputs(self.snap, Path(d))
            build.write_outputs(self.snap, Path(d))
            hist = json.loads((Path(d) / "history.json").read_text())
            self.assertEqual(len(hist), 1)
            for f in ("latest.json", "note.json", "report.md"):
                self.assertTrue((Path(d) / f).exists())


if __name__ == "__main__":
    unittest.main()
