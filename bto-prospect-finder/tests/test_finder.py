import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import finder
from xlsx_table import write_xlsx


class FinderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = finder.read_json(ROOT / "data/catalog.json")
        cls.companies = finder.companies(cls.catalog)
        cls.ids = {c["company_id"] for c in cls.companies}
        cls.today = date(2026, 12, 11)
        cls.choices = {"country": "Germany", "industry": "All industries", "service": "Data & AI Strategy", "revenue_range": "All recorded revenue", "company_count": 15}

    def empty(self):
        return {"schema_version": 1, "contacts": [], "email_patterns": [], "research_attempts": []}

    def person(self, company_id=None, number=0):
        # Deliberately synthetic; never included in the live cache or packaged results.
        return {"company_id": company_id or self.companies[0]["company_id"], "name": "Test Person" + str(number), "title": "Chief Information Officer", "linkedin_url": "https://www.linkedin.com/in/synthetic-test-person-" + str(number), "services": ["Data & AI Strategy"], "role_source_url": "https://example.org/team", "role_evidence": "Synthetic test evidence only.", "checked_on": self.today.isoformat(), "email": None}

    def check(self, cache):
        return finder.validate_cache(cache, self.catalog, self.ids, self.today)

    def test_service_worklist_and_shared_evidence(self):
        self.assertEqual(self.catalog["company_counts"], [10, 25, 50, 100])
        self.assertEqual(finder.category("Pharma und Biotechnologie", self.catalog), "Healthcare & Pharma")
        self.assertNotEqual(finder.category("Verlag (Datenbanken)", self.catalog), "Financial Services")
        def select(service):
            return finder.select(self.companies, dict(self.choices, service=service, company_count=100),
                                 self.empty(), self.catalog, self.today)
        selection = select("AI Act")
        self.assertNotEqual([c["company_id"] for c in selection["companies"]],
                            [c["company_id"] for c in select("Data & AI Strategy")["companies"]])
        self.assertEqual(len(selection["companies"]), 100)
        self.assertIn("100 " + selection["companies"][-1]["company_name"], finder.worklist(selection))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "research.tsv"
            path.write_text("@a\thttps://example.org/team\n" + "".join(
                f"{i}\tTest {i}\tAI Director\thttps://linkedin.com/in/test-{i}\t@a\tSynthetic example\n"
                for i in [100, 1, 1]), encoding="utf8")
            cache = self.check(finder.live_rows(selection, path, self.today))
            rows = finder.output_rows(selection, cache, self.today)
            self.assertEqual([r[1] for r in rows], ["Test 1", "Test 100"])

    def test_database_and_stable_ids(self):
        self.assertEqual(len(self.companies), 2756)
        self.assertEqual(len(self.ids), 2756)
        raw = finder.read_json(ROOT / "data/companies.json")
        changed = copy.deepcopy(raw[:1])
        changed[0]["annual_revenue_eur"] = 100
        changed[0]["city"] = "Elsewhere"
        with tempfile.TemporaryDirectory() as target:
            path = Path(target) / "database.json"
            finder.write_json(path, changed + changed)
            processed = finder.companies(self.catalog, path)
        self.assertEqual(len(processed), 1)
        self.assertEqual(processed[0]["company_id"], self.companies[0]["company_id"])

    def test_fifteen_german_companies(self):
        selected = finder.select(self.companies, self.choices, self.empty(), self.catalog, self.today)
        self.assertEqual(len(selected["companies"]), 15)
        self.assertTrue(all(c["country"] == "Germany" for c in selected["companies"]))
        self.assertEqual(len(selected["research_queue"]), 15)
        self.assertEqual(selected["companies"][0]["company_name"], "Volkswagen AG")

    def test_countries_and_barcelona_are_separate(self):
        for country in self.catalog["countries"]:
            selected = finder.select(self.companies, {**self.choices, "country": country}, self.empty(), self.catalog, self.today)
            self.assertEqual(len(selected["companies"]), 15)
            if country == "Barcelona":
                self.assertEqual(selected["eligible_count"], 167)
                self.assertTrue(all(c["country"] == "Spain" and c["city"] == "Barcelona" for c in selected["companies"]))
            else:
                self.assertTrue(all(c["country"] == country for c in selected["companies"]))

    def test_industry_and_role_selection(self):
        choices = {**self.choices, "industry": "Automotive"}
        selected = finder.select(self.companies, choices, self.empty(), self.catalog, self.today)
        self.assertTrue(all(c["industry_group"] == "Automotive" for c in selected["companies"]))
        company = {**self.companies[0], "industry_group": "Energy & Utilities"}
        self.assertIn("Head of OT Security", finder.buyer_roles(company, "Cybersecurity / Penetration Testing", self.catalog))
        self.assertNotEqual(finder.buyer_roles(company, "AI Act", self.catalog), finder.buyer_roles(company, "Data & AI Strategy", self.catalog))

    def test_revenue_endpoints_and_unknown(self):
        choices = {**self.choices, "revenue_range": "EUR 100m–250m"}
        company = self.companies[0]
        for revenue, expected in [(100000000, True), (250000000, True), (99999999, False), (250000001, False), (None, False), (float("nan"), False), (True, False)]:
            self.assertEqual(finder.eligible({**company, "annual_revenue_eur": revenue}, choices, self.catalog), expected)
        self.assertTrue(finder.eligible({**company, "annual_revenue_eur": 100000000, "revenue_verification_status": "estimated"}, choices, self.catalog))

    def test_invalid_briefs(self):
        for update in [{"company_count": 201}, {"company_count": True}, {"company_count": 1.5}, {"country": "Spain"}, {"service": "Imaginary service"}, {"industry": "Imaginary industry"}]:
            with self.assertRaises(ValueError):
                finder.brief({**self.choices, **update}, self.catalog)
        catalog = copy.deepcopy(self.catalog)
        catalog["revenue_ranges"]["All recorded revenue"] = [500, 100]
        with self.assertRaises(ValueError):
            finder.brief(self.choices, catalog)

    def test_numeric_revenue_bounds_and_legacy_normalization(self):
        choices = {k: v for k, v in self.choices.items() if k != "revenue_range"}
        choices.update(min_revenue_eur=250000000, max_revenue_eur=2000000000)
        normalized = finder.brief(choices, self.catalog)
        for value, expected in [(249999999, False), (250000000, True), (2000000000, True), (2000000001, False)]:
            self.assertEqual(finder.eligible({**self.companies[0], "annual_revenue_eur": value}, normalized, self.catalog), expected)
        normalized["max_revenue_eur"] = None
        self.assertTrue(finder.eligible(self.companies[0], normalized, self.catalog))
        for low, high in [(500000000, 250000000), (-1, None), (True, None), (100000000, True), (100000000, "500000000")]:
            with self.assertRaises(ValueError):
                finder.brief({**choices, "min_revenue_eur": low, "max_revenue_eur": high}, self.catalog)
        old = finder.brief({**self.choices, "revenue_range": "EUR 250m–500m"}, self.catalog)
        self.assertEqual((old["min_revenue_eur"], old["max_revenue_eur"]), (250000000, 500000000))
        self.assertNotIn("revenue_range", old)

    def test_cache_hit_and_negative_cache(self):
        cache = self.empty()
        selected = finder.select(self.companies, self.choices, cache, self.catalog, self.today)
        for i, company in enumerate(selected["companies"]):
            cache["contacts"].append(self.person(company["company_id"], i))
            cache["research_attempts"].append({"company_id": company["company_id"], "service": self.choices["service"], "checked_on": self.today.isoformat(), "outcome": "partial", "note": "Synthetic search completed."})
        self.check(cache)
        warm = finder.select(self.companies, self.choices, cache, self.catalog, self.today)
        self.assertFalse(warm["research_queue"])
        self.assertEqual(len(finder.output_rows(warm, cache, self.today)), 15)
        refreshed = finder.select(self.companies, self.choices, cache, self.catalog, self.today, refresh=True)
        self.assertEqual(len(refreshed["research_queue"]), 15)
        cache["contacts"][0]["checked_on"] = "2026-08-01"
        expired = finder.select(self.companies, self.choices, cache, self.catalog, self.today)
        self.assertEqual(len(expired["research_queue"]), 1)

    def test_multiple_locations_and_industries_are_unions(self):
        choices = {"locations": ["Germany", "Austria", "Barcelona", "Germany"], "industries": ["Automotive", "Energy & Utilities", "Automotive"], "service": "AI Act", "company_count": 15, "min_revenue_eur": 100000000, "max_revenue_eur": None}
        normalized = finder.brief(choices, self.catalog)
        self.assertEqual(normalized["locations"], ["Germany", "Austria", "Barcelona"])
        self.assertEqual(normalized["industries"], ["Automotive", "Energy & Utilities"])
        expected = [c for c in self.companies if (c["country"] in ["Germany", "Austria"] or (c["country"] == "Spain" and c["city"] == "Barcelona")) and c["industry_group"] in ["Automotive", "Energy & Utilities"] and c["annual_revenue_eur"] >= 100000000]
        actual = [c for c in self.companies if finder.eligible(c, normalized, self.catalog)]
        self.assertEqual({c["company_id"] for c in actual}, {c["company_id"] for c in expected})
        selected = finder.select(self.companies, normalized, self.empty(), self.catalog, self.today)
        self.assertEqual(len(selected["companies"]), 15)
        self.assertEqual(len({c["company_id"] for c in selected["companies"]}), 15)
        self.assertEqual(selected["brief"]["locations"], normalized["locations"])

    def test_empty_unknown_scopes_and_all_industries(self):
        choices = finder.brief(self.choices, self.catalog)
        for update in [{"locations": []}, {"industries": []}, {"locations": ["Spain"]}, {"industries": ["Unknown sector"]}, {"locations": "Germany"}]:
            with self.assertRaises(ValueError):
                finder.brief({**choices, **update}, self.catalog)
        normalized = finder.brief({**choices, "industries": ["All industries", "Automotive"]}, self.catalog)
        self.assertEqual(normalized["industries"], ["All industries"])
        self.assertEqual(choices["locations"], ["Germany"])
        self.assertEqual(choices["industries"], ["All industries"])

    def test_pmo_brief_queue_and_form_preserve_service(self):
        service = "PMO / Project & Programme Management"
        choices = {**self.choices, "service": service, "company_count": 1}
        selected = finder.select(self.companies, choices, self.empty(), self.catalog, self.today)
        self.assertEqual(selected["brief"]["service"], service)
        self.assertIn("Head of IT PMO", selected["research_queue"][0]["roles"])
        self.assertEqual(selected["research_queue"][0]["remaining_slots"], 2)
        with tempfile.TemporaryDirectory() as target:
            output = Path(target) / "form.html"
            finder.prepare_form(self.catalog, self.companies, output, choices)
            self.assertIn("PMO / Project &amp; Programme Management", output.read_text(encoding="utf-8"))

    def test_service_mismatch_not_reused(self):
        cache = self.empty()
        cache["contacts"] = [self.person()]
        self.assertFalse(finder.cache_contacts(cache, self.companies[0]["company_id"], "AI Act", self.today))

    def test_dedup_limit_and_grouping(self):
        cache = self.empty()
        cache["contacts"] = [self.person(number=i) for i in range(5)]
        duplicate = {**self.person(), "linkedin_url": "https://de.linkedin.com/in/synthetic-test-person-0/de", "services": ["AI Act", "Data & AI Strategy"]}
        cache["contacts"].append(duplicate)
        selected = finder.select(self.companies, {**self.choices, "company_count": 1}, cache, self.catalog, self.today)
        rows = finder.output_rows(selected, cache, self.today)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({finder.profile_key(r[3]) for r in rows}), 2)
        cache["contacts"] = [self.person()]
        self.assertEqual(len(finder.output_rows(selected, cache, self.today)), 1)

    def test_no_contact_means_no_placeholder_or_status_row(self):
        selected = finder.select(self.companies, {**self.choices, "company_count": 1}, self.empty(), self.catalog, self.today)
        self.assertEqual(finder.output_rows(selected, self.empty(), self.today), [])

    def test_cli_without_or_with_empty_contact_files(self):
        with tempfile.TemporaryDirectory() as target:
            target = Path(target)
            choices = target / "brief.json"
            finder.write_json(choices, self.choices)
            for content in [None, "", "  \n", "{}", "[]", json.dumps(self.empty())]:
                cache_path = target / ("cache-" + str(len(str(content))) + ".json")
                if content is not None:
                    cache_path.write_text(content, encoding="utf-8")
                for cache_args in [[], ["--cache", str(cache_path)]]:
                    result = subprocess.run([sys.executable, str(ROOT / "scripts/finder.py"), "--as-of", self.today.isoformat(), "select", "--brief", str(choices), "--output", str(target / "selection.json"), *cache_args], capture_output=True, text=True, cwd=target)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    selection = finder.read_json(target / "selection.json")
                    self.assertEqual(len(selection["companies"]), 15)
                    self.assertEqual(len(selection["research_queue"]), 15)
                    self.assertTrue(all(not c["cached_contacts"] for c in selection["companies"]))
                if content is None:
                    self.assertFalse(cache_path.exists())

            incoming = self.empty()
            incoming["contacts"] = [self.person(selection["companies"][0]["company_id"])]
            finder.write_json(target / "findings.json", incoming)
            result = subprocess.run([sys.executable, str(ROOT / "scripts/finder.py"), "--as-of", self.today.isoformat(), "merge", "--incoming", str(target / "findings.json"), "--output", str(target / "merged.json")], capture_output=True, text=True, cwd=target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(finder.read_json(target / "merged.json")["contacts"]), 1)
            for data_args in [[], ["--cache", str(target / "missing.json")], ["--contacts", str(target / "findings.json")]]:
                result = subprocess.run([sys.executable, str(ROOT / "scripts/finder.py"), "--as-of", self.today.isoformat(), "export", "--selection", str(target / "selection.json"), "--output-dir", str(target / "results"), *data_args], capture_output=True, text=True, cwd=target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["contacts"], 1 if "--contacts" in data_args else 0)
                self.assertNotIn("Not found", (target / "results/results.md").read_text(encoding="utf-8"))
                self.assertFalse((target / "results/results.xlsx").exists())
                self.assertFalse((target / "results/results.csv").exists())

    def test_chat_table_default_and_explicit_file_formats(self):
        cache = self.pattern_cache()
        selection = finder.select(self.companies, {**self.choices, "company_count": 1}, cache, self.catalog, self.today)
        with tempfile.TemporaryDirectory() as target:
            target = Path(target)
            finder.write_json(target / "selection.json", selection)
            finder.write_json(target / "findings.json", cache)
            for formats in [[], ["xlsx"], ["csv"], ["xlsx", "csv"]]:
                output = target / ("-".join(formats) or "chat")
                args = [sys.executable, str(ROOT / "scripts/finder.py"), "--as-of", self.today.isoformat(), "export", "--selection", str(target / "selection.json"), "--contacts", str(target / "findings.json"), "--output-dir", str(output)]
                result = subprocess.run(args + (["--files", *formats] if formats else []), capture_output=True, text=True, cwd=target)
                self.assertEqual(result.returncode, 0, result.stderr)
                table = (output / "results.md").read_text(encoding="utf-8")
                self.assertEqual(table.splitlines()[0], " | ".join(finder.HEADERS))
                profile = cache["contacts"][0]["linkedin_url"]
                self.assertIn("[" + profile + "](" + profile + ")", table)
                self.assertIn("unverified (pattern inferred)", table)
                self.assertNotIn("```", table)
                for kind in ["xlsx", "csv"]:
                    self.assertEqual((output / ("results." + kind)).exists(), kind in formats)

    def test_zero_contact_attempts_do_not_suppress_live_research(self):
        cache = self.empty()
        selection = finder.select(self.companies, self.choices, cache, self.catalog, self.today)
        cache["research_attempts"] = [{"company_id": c["company_id"], "service": self.choices["service"], "checked_on": self.today.isoformat(), "outcome": "not_found", "note": "Synthetic prior attempt with no reusable contacts."} for c in selection["companies"]]
        self.assertEqual(len(finder.select(self.companies, self.choices, cache, self.catalog, self.today)["research_queue"]), 15)

    def test_person_without_profile_does_not_count_or_appear_in_output(self):
        cache = self.empty()
        cache["contacts"] = [{**self.person(), "linkedin_url": ""}]
        self.check(cache)
        selected = finder.select(self.companies, {**self.choices, "company_count": 1}, cache, self.catalog, self.today)
        rows = finder.output_rows(selected, cache, self.today)
        self.assertEqual(rows, [])
        self.assertEqual(selected["research_queue"][0]["remaining_slots"], 2)
        cache["contacts"].extend(self.person(number=i) for i in [1,2,3])
        selected = finder.select(self.companies, {**self.choices, "company_count": 1}, cache, self.catalog, self.today)
        self.assertFalse(selected["research_queue"])
        rows = finder.output_rows(selected, cache, self.today)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row[3].startswith("https://www.linkedin.com/in/") for row in rows))

    def pattern_cache(self):
        cache = self.empty()
        person = self.person()
        person["name"] = "Alice Smith"
        person["email"] = {"address": "alice.smith@example.org", "status": "inferred", "pattern_id": "test", "first": "Alice", "last": "Smith", "checked_on": self.today.isoformat()}
        cache["contacts"] = [person]
        cache["email_patterns"] = [{"id": "test", "company_id": person["company_id"], "domain": "example.org", "domain_source_url": "https://example.org/legal", "format": "{first}.{last}", "examples": [{"first": first, "last": last, "address": first.lower()+"."+last.lower()+"@example.org", "source_url": "https://example.org/team", "checked_on": self.today.isoformat()} for first, last in [("Bob", "Jones"), ("Carol", "Miller")]]}]
        return cache

    def test_pattern_requires_proof_and_label(self):
        cache = self.pattern_cache()
        self.check(cache)
        self.assertIn("unverified (pattern inferred)", finder.email_display(cache["contacts"][0], cache, self.today))
        cache["email_patterns"][0]["examples"].pop()
        with self.assertRaises(ValueError):
            self.check(cache)

    def test_wrong_pattern_company_and_personal_email(self):
        cache = self.pattern_cache()
        cache["email_patterns"][0]["company_id"] = self.companies[1]["company_id"]
        with self.assertRaises(ValueError):
            self.check(cache)
        for address in ["anyone@gmail.com", "info@example.org", "invalid"]:
            with self.assertRaises(ValueError):
                finder.email_address(address)

    def test_email_expiry_and_public_provenance(self):
        cache = self.empty()
        person = self.person()
        person["email"] = {"address": "alice@example.org", "status": "public", "source_url": "https://example.org/team", "checked_on": "2026-08-01"}
        cache["contacts"] = [person]
        self.check(cache)
        self.assertEqual(finder.email_display(person, cache, self.today), "")

    def test_invalid_evidence_is_rejected(self):
        for update in [{"company_id": "unknown"}, {"linkedin_url": "https://linkedin.com/company/example"}, {"role_source_url": "javascript:alert(1)"}, {"checked_on": "2099-01-01"}, {"title": ""}]:
            cache = self.empty()
            cache["contacts"] = [{**self.person(), **update}]
            with self.assertRaises(ValueError):
                self.check(cache)

    def test_merge_never_downgrades_newer_contacts(self):
        previous, incoming = self.empty(), self.empty()
        previous["contacts"] = [self.person()]
        incoming["contacts"] = [{**self.person(), "checked_on": "2026-12-01", "title": "Old title"}]
        merged = finder.merge_cache(previous, incoming)
        self.assertEqual(merged["contacts"][0]["title"], "Chief Information Officer")
        incoming["contacts"] = [{**self.person(), "services": ["AI Act"]}]
        merged = finder.merge_cache(previous, incoming)
        self.assertEqual(len(merged["contacts"]), 1)
        self.assertEqual(set(merged["contacts"][0]["services"]), {"AI Act", "Data & AI Strategy"})

    def test_scale_200_companies_400_linkedin_contacts(self):
        choices = {**self.choices, "company_count": 200}
        cache = self.empty()
        selection = finder.select(self.companies, choices, cache, self.catalog, self.today)
        for i, company in enumerate(selection["companies"]):
            cache["contacts"].extend(self.person(company["company_id"], i*3+j) for j in range(3))
        self.check(cache)
        warm = finder.select(self.companies, choices, cache, self.catalog, self.today)
        self.assertFalse(warm["research_queue"])
        self.assertEqual(len(finder.output_rows(warm, cache, self.today)), 400)

    def test_form_prefill_and_inert_data(self):
        with tempfile.TemporaryDirectory() as target:
            output = Path(target) / "form.html"
            finder.prepare_form(self.catalog, self.companies, output, {"country": "Barcelona", "company_count": 200})
            text = output.read_text(encoding="utf-8")
        self.assertNotIn("{{COUNTRIES}}", text)
        self.assertIn('value="Barcelona" checked', text)
        self.assertNotIn("https://cdn", text)
        self.assertEqual(text.count("<select "), 2)
        self.assertIn('value="200" checked', text)

    def test_form_does_not_load_company_or_contact_database(self):
        import forms
        html = forms.render_form(self.catalog, inline=True)
        self.assertNotIn("<html", html)
        self.assertNotIn("Volkswagen", html)
        self.assertNotIn("fetch(", html)
        self.assertLess(len(html.encode()), 16000)
        with tempfile.TemporaryDirectory() as target:
            path = Path(target) / "instant.html"
            with patch.object(finder, "companies", side_effect=AssertionError("Database accessed before display")), patch.object(finder, "validate_cache", side_effect=AssertionError("Cache accessed before display")), patch.object(sys, "argv", ["finder.py", "form", "--output", str(path)]):
                finder.main()
            self.assertTrue(path.exists())

    def test_xlsx_exact_columns_links_and_formula_safety(self):
        rows = [["=HYPERLINK(\"bad\")", "Alice Smith", "CIO", "https://www.linkedin.com/in/synthetic-test", "", "Portfolio governance"]]
        with tempfile.TemporaryDirectory() as target:
            output = Path(target) / "results.xlsx"
            write_xlsx(output, finder.HEADERS, rows)
            with ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())
                sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
                ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                cells = sheet.findall("s:sheetData/s:row/s:c", ns)
                self.assertEqual(len(cells), 12)
                self.assertEqual([x.find("s:is/s:t", ns).text for x in cells[:6]], finder.HEADERS)
                self.assertEqual(cells[6].attrib["t"], "inlineStr")
                self.assertEqual(sheet.find("s:autoFilter", ns).attrib["ref"], "A1:F2")
                self.assertFalse(sheet.findall(".//s:f", ns))
                self.assertEqual(sheet.find("s:sheetViews/s:sheetView/s:pane", ns).attrib["topLeftCell"], "A2")
                self.assertIn(rows[0][3], archive.read("xl/worksheets/_rels/sheet1.xml.rels").decode())


    def fitted_person(self, company_id, number, tier="direct", scope="IT"):
        return {**self.person(company_id, number), "services": [finder.PMO_SERVICE], "fit_tier": tier,
                "responsibility_scope": scope, "fit_evidence": "Synthetic: owns IT portfolio governance.",
                "sales_angle": "Portfolio governance and programme delivery support"}

    def test_pool_spreads_discovery_and_preserves_filters(self):
        choices = {"locations": ["Germany", "Austria", "Switzerland", "Barcelona"], "industries": ["All industries"], "service": finder.PMO_SERVICE, "company_count": 15, "min_revenue_eur": 100000000, "max_revenue_eur": 250000000}
        pool = finder.select(self.companies, choices, self.empty(), self.catalog, self.today, research_pool=True)
        self.assertEqual(len(pool["candidate_pool"]), 45)
        self.assertEqual(len(pool["research_queue"]), 45)
        self.assertEqual({c["country"] for c in pool["candidate_pool"][:4]}, {"Germany", "Austria", "Switzerland", "Spain"})
        self.assertTrue(all(finder.eligible(c, choices, self.catalog) for c in pool["candidate_pool"] + pool["reserve_candidates"]))

    def test_role_priority_and_service_specific_evidence(self):
        for service, cfg in self.catalog["services"].items():
            for title in [cfg["roles"][0], *(names[0] for names in cfg["local_roles"].values())]:
                person = dict(title=title, fit_tier="direct", fit_evidence="Leads the team")
                self.assertGreater(finder.buyer_priority(person, service), 0, title)
        generic = dict(title="CIO", fit_tier="direct", fit_evidence="Responsible for digital transformation")
        self.assertEqual(finder.buyer_priority(generic, "AI Act"), 0)
        generic["fit_evidence"] = "Owns AI risk reviews"
        head = dict(generic, title="Head of Responsible AI")
        self.assertGreater(finder.buyer_priority(head, "AI Act"), finder.buyer_priority(generic, "AI Act"))

    def test_market_match_respects_pool_and_returns_ambiguity(self):
        pool = {"companies": [{"company_name": "Acme Retail S.A."}],
                "reserve_candidates": [{"company_name": "ACME Software GmbH"}]}
        brand, exact, outside = finder.match_employers(pool, ["Acme", "Acme Software", "Other"])
        self.assertEqual(brand["count"], 2)
        self.assertEqual(exact["candidates"], [(2, "ACME Software GmbH")])
        self.assertEqual(outside["count"], 0)

    def test_company_coverage_and_replacements(self):
        choices = dict(self.choices, service=finder.PMO_SERVICE, company_count=100)
        pool = finder.select(self.companies, choices, self.empty(), self.catalog, self.today, research_pool=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "live.tsv"
            def line(i, j):
                return f"{i}\tTest {j}\tPMO Head\thttps://linkedin.com/in/synthetic-{j}\t=\tTest IT governance\tdirect\tIT\tTest angle\n"
            def check():
                cache = self.check(finder.live_rows(pool, path, self.today))
                final = finder.finalize(pool, cache, self.catalog, self.today)
                return final, finder.output_rows(final, cache, self.today)
            notes = line(1, 1) + line(1, 2) + "2\tnot_found\tTest miss\n"
            path.write_text(notes, encoding="utf8")
            final, _ = check()
            self.assertEqual((final["selection_stage"], final["shortfall"]), ("research", 99))
            self.assertEqual(final["research_queue"][0]["number"], 3)
            # One distinct profile at every remaining employer, including a reserve.
            notes += line(3, 1) + "".join(line(i, i) for i in range(3, 101)) + line(301, 301)
            path.write_text(notes, encoding="utf8")
            final, rows = check()
            self.assertEqual(final["coverage"], "complete")
            self.assertEqual(len({r[0] for r in rows}), 100)
            self.assertEqual(len(rows), 101)
            self.assertFalse(final["research_queue"])

    def test_finalize_replaces_weak_company_from_reserves(self):
        choices = {**self.choices, "service": finder.PMO_SERVICE, "company_count": 1}
        pool = finder.select(self.companies, choices, self.empty(), self.catalog, self.today, research_pool=True)
        weak, strong = pool["candidate_pool"][0], pool["reserve_candidates"][0]
        cache = self.empty()
        cache["contacts"] = [self.fitted_person(weak["company_id"], 0, "sponsor"), self.fitted_person(strong["company_id"], 1), self.fitted_person(strong["company_id"], 2)]
        result = finder.finalize(pool, self.check(cache), self.catalog, self.today)
        self.assertEqual([c["company_id"] for c in result["companies"]], [strong["company_id"]])
        rows = finder.output_rows(result, cache, self.today)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][5], cache["contacts"][1]["sales_angle"])
        self.assertTrue(result["unresearched_company_ids"])

    def test_finalize_excludes_legacy_and_physical_project_roles(self):
        choices = {**self.choices, "service": finder.PMO_SERVICE, "company_count": 1}
        pool = finder.select(self.companies, choices, self.empty(), self.catalog, self.today, research_pool=True)
        cid = pool["companies"][0]["company_id"]
        cache = self.empty()
        cache["contacts"] = [self.fitted_person(cid, 0, scope="Construction"), {**self.person(cid, 1), "services": [finder.PMO_SERVICE]}]
        self.assertFalse(finder.finalize(pool, cache, self.catalog, self.today)["companies"])
        cache["contacts"].append(self.fitted_person(cid, 2, "bridge", "IT-business bridge"))
        result = finder.finalize(pool, cache, self.catalog, self.today)
        self.assertEqual(len(finder.output_rows(result, cache, self.today)), 1)

    def test_finalize_rejects_out_of_scope_replacement(self):
        pool = finder.select(self.companies, {**self.choices, "company_count": 1}, self.empty(), self.catalog, self.today, research_pool=True)
        pool["reserve_candidates"][0] = {**pool["reserve_candidates"][0], "country": "Austria"}
        with self.assertRaises(ValueError):
            finder.finalize(pool, self.empty(), self.catalog, self.today)

    def test_pool_cli_requires_finalization_and_exports_sales_angle(self):
        choices = {**self.choices, "service": finder.PMO_SERVICE, "company_count": 1}
        with tempfile.TemporaryDirectory() as target:
            target = Path(target)
            finder.write_json(target / "brief.json", choices)
            command = [sys.executable, str(ROOT / "scripts/finder.py"), "--as-of", self.today.isoformat()]
            def run(*args):
                return subprocess.run(command + list(args), capture_output=True, text=True)
            self.assertEqual(run("select", "--brief", str(target / "brief.json"), "--research-pool", "--output", str(target / "pool.json")).returncode, 0)
            pool = finder.read_json(target / "pool.json")
            blocked = run("export", "--selection", str(target / "pool.json"), "--output-dir", str(target / "out"))
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn("Finalize", blocked.stderr)
            cache = self.empty()
            cid = pool["reserve_candidates"][0]["company_id"]
            cache["contacts"] = [self.fitted_person(cid, 1), self.fitted_person(cid, 2)]
            finder.write_json(target / "findings.json", cache)
            self.assertEqual(run("finalize", "--selection", str(target / "pool.json"), "--contacts", str(target / "findings.json"), "--output", str(target / "final.json")).returncode, 0)
            self.assertEqual(run("export", "--selection", str(target / "final.json"), "--contacts", str(target / "findings.json"), "--output-dir", str(target / "out")).returncode, 0)
            table = (target / "out/results.md").read_text(encoding="utf-8")
            self.assertIn("Primary Sales Angle", table)
            self.assertIn(cache["contacts"][0]["sales_angle"], table)
            self.assertEqual(len(table.splitlines()), 4)
            self.assertFalse((target / "out/results.csv").exists())

if __name__ == "__main__":
    unittest.main()
