"""Unit tests for BESS Market Hub v2 sanitization, routing, and schema integrity."""
import json
import os
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

# Allow tests to run even without optional runtime deps installed
if "feedparser" not in sys.modules:
    stub = types.ModuleType("feedparser")
    stub.parse = lambda x: types.SimpleNamespace(entries=[])
    sys.modules["feedparser"] = stub

import dedupe
import extract
import llm


class TestDedupe(unittest.TestCase):
    def test_unit_bug_1000x_fixed(self):
        rec = dedupe.fix({"developer": "Octopus Australia", "project_name": "Hanworth Battery Project", "mwh": 4_800_000, "country": "Australia"})
        self.assertEqual(rec["mwh"], 4800.0)

    def test_ratio_bug_fixed(self):
        rec = dedupe.fix({"developer": "TestDev", "mw": 200, "mwh": 800_000, "country": "Germany"})
        self.assertEqual(rec["mwh"], 800.0)
        self.assertEqual(rec["duration_hrs"], 4.0)

    def test_ldes_duration_preserved(self):
        rec = dedupe.fix({"developer": "Field", "mw": 200, "mwh": 3600, "country": "United Kingdom"})
        self.assertEqual(rec["duration_hrs"], 18.0)

    def test_pre_commission_and_decommission(self):
        self.assertIsNone(dedupe.canon("pre-commissioned", dedupe.STATUS_TABLE))
        self.assertIsNone(dedupe.canon("decommissioned", dedupe.STATUS_TABLE))
        self.assertEqual(dedupe.canon("Commissioned", dedupe.STATUS_TABLE), "Operational")

    def test_fixes_do_not_downgrade_operational(self):
        rec = dedupe.fix({
            "headline": "EDP secures grid connection for 450 MW/1.8 GWh BESS in Australia",
            "status": "Operational", "mw": 450, "mwh": 1800, "country": "Australia",
        })
        self.assertEqual(rec["status"], "Operational")

    def test_floats_idea_not_tender(self):
        rec = dedupe.fix({"headline": "Company floats ideas for 100 MW BESS", "type": "Project", "mw": 100, "country": "Germany"})
        self.assertEqual(rec["type"], "Project")

    def test_noise_dropped_and_missing_regions_mapped(self):
        self.assertTrue(dedupe.is_noise({"headline": "Germany awards 2.23 GW in oversubscribed solar auction"}))
        self.assertTrue(dedupe.is_noise({"headline": "EVN splashes out $5.6bn on power infrastructure as LNG projects lag"}))
        self.assertEqual(dedupe.fix({"country": "Rwanda", "mwh": 800, "type": "Tender"})["region"], "Sub-Saharan Africa")
        self.assertEqual(dedupe.fix({"country": "Kosovo", "mwh": 340, "type": "Tender"})["region"], "Europe")
        self.assertEqual(dedupe.fix({"country": "Azerbaijan", "mwh": 200})["region"], "Caucasus / Central Asia")

    def test_scope_classification(self):
        mega = dedupe.fix({"project_name": "Mega Eco Energy", "mw": 150, "mwh": 360, "headline": "PPC to acquire 2 GWh of Metlen batteries in southeastern Europe"})
        self.assertEqual(mega["record_scope"], "Single Project")
        nsw = dedupe.fix({"country": "Australia", "mwh": 15600, "headline": "New South Wales Awards 7.1 GW Renewable, 15.6 GWh Storage Projects"})
        self.assertEqual(nsw["record_scope"], "Portfolio / Auction Total")


    def test_verified_entity_fixes(self):
        nama = dedupe.fix({
            "country": "Saudi Arabia", "developer": "Nama", "project_name": "Duqm and Ibri", "mw": 1000,
            "headline": "Nama Holding and State Grid Sign Framework Agreement for 1 GW Battery Storage in Duqm and Ibri - Saudi Gulf Projects",
        })
        self.assertEqual(nama["country"], "Oman")
        self.assertEqual(nama["region"], "MENA")

        coal = dedupe.fix({
            "country": "India", "developer": "Coal India", "project_name": "Telangana BESS Project",
            "mw": 975, "mwh": 2540, "grid_zone": "Rajasthan",
            "headline": "Coal India Wins 975 MW Solar Project With 2,540 MWh BESS in Rajasthan - Saur Energy",
        })
        self.assertEqual(coal["mw"], 635.0)
        self.assertEqual(coal["mwh"], 2540.0)
        self.assertEqual(coal["duration_hrs"], 4.0)
        self.assertIn("Pugal", coal["project_name"])

        jsw = dedupe.fix({
            "country": "India", "developer": "JSW Energy", "grid_zone": "Tamil Nadu",
            "project_name": "Rajasthan Rajya Vidyut Utpadan Nigam Limited (RVUNL) project",
            "mw": 250, "mwh": 500,
        })
        self.assertEqual(jsw["grid_zone"], "Rajasthan")

        ap = dedupe.fix({
            "country": "India", "type": "Tender", "offtaker": "MSEDCL", "mw": 1000, "mwh": 4000,
            "headline": "APTRANSCO floats 4 GWh standalone BESS re-tender in Andhra Pradesh - Solarbytes",
        })
        self.assertEqual(ap["offtaker"], "APTRANSCO")
        self.assertEqual(ap["grid_zone"], "Andhra Pradesh")

        pugal = dedupe.fix({
            "country": "India", "mw": 1600, "mwh": 6400,
            "headline": "Rajasthan Awards 2,450 MW Pugal Solar Park Project With 1,600 MW/6,400 MWh BESS",
        })
        self.assertEqual(pugal["record_scope"], "Portfolio / Auction Total")

        rsdcl = dedupe.fix({
            "country": "India", "mw": 6400,
            "headline": "NIRL, Rama Reflection, Coal India, Leo Energies Win RSDCL’s 2.45 GW Solar Plus 6.4 GW BESS Auction",
        })
        self.assertIsNone(rsdcl["mw"])
        self.assertEqual(rsdcl["mwh"], 6400.0)
        self.assertEqual(rsdcl["record_scope"], "Portfolio / Auction Total")

    def test_schema_uniformity_in_projects_json(self):
        rows = json.loads((ROOT / "docs/data/projects.json").read_text(encoding="utf-8"))
        expected = set(dedupe.SCHEMA_KEYS)
        for r in rows:
            checks = {"extracted_by", "verify_status", "verified_by", "disputed", "verified_on"}  # optional
            self.assertEqual(set(r.keys()) - checks, expected - checks)
            self.assertLess(r["mwh"] or 0, 1_000_000)


class TestLLMHelpers(unittest.TestCase):
    def test_openrouter_models_free_only(self):
        for slug in llm.OPENROUTER_FREE_MODELS:
            self.assertTrue(slug == "openrouter/free" or slug.endswith(":free"), f"Non-free slug: {slug}")

    def test_extract_json_handles_citation_brackets(self):
        raw = 'Based on source [1]:\n{"items": [{"article_id": 0, "mw": 100}]}'
        parsed = json.loads(llm._extract_json_text(raw))
        self.assertEqual(parsed["items"][0]["mw"], 100)

    def test_parse_schema_coerces_sloppy_numbers(self):
        raw = '{"items": [{"article_id": "2", "mw": "100 MW", "mwh": "null", "country": "Italy"}]}'
        parsed = llm._parse_schema(raw, extract.Project, is_list=True)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].article_id, 2)
        self.assertEqual(parsed[0].mw, 100.0)
        self.assertIsNone(parsed[0].mwh)


class TestFrontendIntegrity(unittest.TestCase):
    def test_no_corrupt_bytes_in_docs(self):
        for rel in ("docs/index.html", "docs/analysis.js", "docs/finance.js", "docs/extras.js", "docs/scope.js", "docs/sw.js"):
            raw = (ROOT / rel).read_bytes()
            text = raw.decode("utf-8")
            self.assertNotIn("\ufffd", text, rel)
            self.assertNotIn("\r", text, rel)
            self.assertNotIn("\x08", text, rel)
            self.assertNotIn("\ufeff", text, rel)

    def test_finance_regex_word_boundary(self):
        fin = (ROOT / "docs/finance.js").read_text(encoding="utf-8")
        self.assertEqual(fin.count(r"million|m\b"), 2)

    def test_markets_json_valid(self):
        mk = json.loads((ROOT / "docs/markets.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(mk), 12)
        de = next(m for m in mk if m["country"] == "Germany")
        self.assertIn("GBK-25-01-1#3", de["operation"])


if __name__ == "__main__":
    unittest.main()
