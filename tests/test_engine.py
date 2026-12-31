"""Unit tests for the engine. Standard library only, nothing goes online.

    python3 -m unittest discover -s tests

Every person, title and address in these tests is made up.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "skills" / "prospect" / "scripts"))

import sim  # noqa: E402
from btolib import plan  # noqa: E402
from btolib.core import Refused, catalog, profile_key  # noqa: E402

SERVICE = "Data & AI Strategy"
GOOD = {"kind": "contact", "company": 1, "name": "Fixture Person", "title": "Head of Data and AI",
        "linkedin": "https://www.linkedin.com/in/bto-fixture-unit-1", "source": "same",
        "evidence": "Leads the data and AI function and its platform.", "tier": "direct",
        "angle": "Support for the function this person leads"}


def start(count=10, **settings):
    home = tempfile.mkdtemp(prefix="bto-test-")
    extra = {"BTO_SETTING_" + name.upper(): str(value) for name, value in settings.items()}
    os.environ.update(extra)
    try:
        run, output, env = sim.new_run({"services": [SERVICE], "locations": ["Germany"], "company_count": count}, home)
    finally:
        for name in extra:
            del os.environ[name]
    env.update(extra)
    return run, output, env


def record(run, env, rows, stem="unit"):
    target = Path(run) / "found" / f"{stem}.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(rows), encoding="utf-8")
    return sim.bto("record", "--run", run, "--file", target, env=env)


class Checks(unittest.TestCase):
    def setUp(self):
        self.run_folder, self.started, self.env = start()

    def answer(self, **changes):
        return record(self.run_folder, self.env, [dict(GOOD, **changes)])

    def test_a_complete_contact_is_saved(self):
        self.assertIn("1 saved, 0 refused", self.answer())

    def test_a_company_page_is_not_a_profile(self):
        self.assertIn("is not a LinkedIn personal profile address", self.answer(linkedin="https://www.linkedin.com/company/some-company"))

    def test_an_address_on_another_site_is_refused(self):
        self.assertIn("refused", self.answer(linkedin="https://example.com/in/bto-fixture-unit-1"))

    def test_a_title_without_the_service_is_refused(self):
        answer = self.answer(title="Head of Purchasing", evidence="Leads purchasing for the whole group.")
        self.assertIn("Neither the title nor the evidence shows", answer)

    def test_a_missing_name_is_refused(self):
        self.assertIn("The person's name is missing", self.answer(name=""))

    def test_an_unknown_tier_is_refused(self):
        self.assertIn('"tier" must be direct, bridge or sponsor', self.answer(tier="boss"))

    def test_one_profile_belongs_to_one_company(self):
        self.answer()
        self.assertIn("already recorded for", self.answer(company=2))

    def test_a_miss_needs_a_known_reason(self):
        row = {"kind": "miss", "company": 3, "reason": "lazy", "note": "Searched the listed titles."}
        self.assertIn('"reason" must be not_found, blocked or no_search', record(self.run_folder, self.env, [row]))

    def test_a_refused_entry_saves_nothing(self):
        self.answer(tier="boss")
        self.assertFalse(list((Path(self.run_folder) / "contacts").glob("*.json")))

    def test_profile_key_ignores_address_variants(self):
        self.assertEqual(profile_key("https://de.linkedin.com/in/Some-Name/"), profile_key("https://www.linkedin.com/in/some-name"))
        with self.assertRaises(Refused):
            profile_key("http://www.linkedin.com/in/some-name")


class Brief(unittest.TestCase):
    def setUp(self):
        self.run_folder, self.started, self.env = start()
        self.text = sim.briefs_in(self.started)[0].read_text(encoding="utf-8")
        deep_run, deep_started, _ = start(wide_from_factor=10000)
        self.deep = sim.briefs_in(deep_started)[0].read_text(encoding="utf-8")

    def test_with_plenty_of_companies_each_gets_one_search(self):
        companies = self.text.count("\n**")
        self.assertGreater(companies, 0)
        self.assertEqual(self.text.count("\n   Search: "), companies)
        self.assertEqual(self.text.count("\n   Also: "), 0)
        self.assertIn("one search for every company", self.text)
        self.assertIn("Do not search again", self.text)

    def test_with_few_companies_each_gets_both_search_lines(self):
        companies = self.deep.count("\n**")
        self.assertEqual(self.deep.count("\n   Search: "), companies)
        self.assertEqual(self.deep.count("\n   Also: "), companies)
        self.assertIn("two searches for every company", self.deep)

    def test_the_rules_that_must_hold_are_in_every_brief(self):
        for text in (self.text, self.deep):
            for phrase in ("Never open a linkedin.com page", "Never use Firecrawl", "linkedin.com", "no_search", "from the link whose title shows this person's name"):
                self.assertIn(phrase, text)

    def test_the_brief_names_its_own_report_file_and_record_line(self):
        self.assertIn("found/batch-01.json", self.text)
        self.assertIn(" record --run ", self.text)

    def test_the_found_folder_exists_before_a_researcher_writes(self):
        self.assertTrue((Path(self.run_folder) / "found").is_dir())

    def test_legal_endings_are_dropped_from_the_search_name(self):
        self.assertEqual(plan.search_name("Example Works GmbH & Co. KG"), "Example Works")
        self.assertEqual(plan.search_name("Example eG"), "Example")
        self.assertEqual(plan.search_name("Example Media Holding Kommanditgesellschaft"), "Example Media")

    def test_every_service_has_its_search_words(self):
        for name, profile in catalog()["services"].items():
            self.assertTrue(profile.get("ask") and profile.get("search_words"), name)


class Rounds(unittest.TestCase):
    def test_enough_sends_more_than_the_bare_average(self):
        self.assertEqual(plan.enough(10, 0.95), 13)
        self.assertGreaterEqual(plan.enough(1, 0.5), 2)
        self.assertGreater(plan.enough(100, 0.5), 200)
        self.assertLess(plan.enough(100, 0.5), 260)
        self.assertGreater(plan.enough(8, 0.5), 16)

    def test_a_round_never_holds_more_briefs_than_the_setting(self):
        run, started, env = start(100, round_max_briefs=5)
        self.assertEqual(len(sim.briefs_in(started)), 5)

    def test_a_large_request_goes_out_in_one_round_of_one_search_each(self):
        run, started, env = start(100)
        briefs = sim.briefs_in(started)
        companies = sum(path.read_text(encoding="utf-8").count("\n**") for path in briefs)
        self.assertEqual(companies, 400)
        self.assertEqual(len(briefs), 25)
        self.assertTrue(all("\n   Also: " not in path.read_text(encoding="utf-8") for path in briefs))

    def test_only_the_first_window_of_briefs_searches_without_waiting(self):
        run, started, env = start(100)
        briefs = sim.briefs_in(started)
        gated = ["slot --file" in path.read_text(encoding="utf-8").replace('"', "") or " slot " in path.read_text(encoding="utf-8") for path in briefs]
        self.assertEqual(gated[:6], [False] * 6)
        self.assertTrue(all(gated[6:]))
        self.assertIn("up to 80 seconds", briefs[-1].read_text(encoding="utf-8"))

    def test_slot_holds_a_later_window_back(self):
        import time
        run, started, env = start(100, search_window=1)
        begun = time.time()
        self.assertEqual(sim.bto("slot", "--run", run, "--file", "batch-01", env=env).strip(), "go")
        self.assertLess(time.time() - begun, 0.9)
        begun = time.time()
        self.assertEqual(sim.bto("slot", "--run", run, "--file", "batch-14", env=env).strip(), "go")
        self.assertGreater(time.time() - begun, 1.5)
        self.assertEqual(sim.bto("slot", "--run", run, "--file", "batch-99", env=env).strip(), "go")

    def test_no_search_limit_means_no_waiting(self):
        run, started, env = start(100, search_burst=0)
        self.assertTrue(all(" slot " not in path.read_text(encoding="utf-8") for path in sim.briefs_in(started)))

    def test_a_whole_run_finishes(self):
        run, started, env = start(10)
        final, stats = sim.drive(run, SERVICE, env=env, first=started.split("\n", 1)[1], hit_rate=0.7)
        self.assertIn("state: done, 10 of 10 companies", final)
        for name in ("results.md", "results-chat.md", "results.csv", "results.xlsx", "results.html"):
            self.assertTrue((Path(run) / name).exists(), name)

    def test_a_large_run_with_mistakes_finishes(self):
        run, started, env = start(100)
        final, stats = sim.drive(run, SERVICE, env=env, first=started.split("\n", 1)[1], hit_rate=0.5, mistakes=0.1)
        self.assertIn("state: done, 100 of 100 companies", final)

    def test_refused_searches_pause_the_run_and_count_as_nothing(self):
        run, started, env = start(10)
        for path in sim.briefs_in(started):
            sim.research(run, path, SERVICE, env=env, refuse_first=99)
        paused = sim.bto("next", "--run", run, env=env)
        self.assertIn("state: paused", paused)
        self.assertIn(", 0 checked", paused)
        self.assertFalse(list((Path(run) / "misses").glob("*.json")))
        again = sim.bto("next", "--run", run, env=env)
        self.assertIn("state: research", again)
        first, second = sim.briefs_in(started)[0].read_text(encoding="utf-8"), sim.briefs_in(again)[0].read_text(encoding="utf-8")
        self.assertEqual([line for line in first.splitlines() if line.startswith("**1. ")],
                         [line for line in second.splitlines() if line.startswith("**1. ")])

    def test_a_met_request_finishes_even_when_one_search_was_refused(self):
        run, started, env = start(10)
        briefs = sim.briefs_in(started)
        for path in briefs[:-1]:
            sim.research(run, path, SERVICE, env=env, hit_rate=1.0)
        last = [int(n) for n in __import__("re").findall(r"^\*\*(\d+)\. ", briefs[-1].read_text(encoding="utf-8"), flags=__import__("re").M)]
        record(run, env, [{"kind": "miss", "company": n, "reason": "no_search", "note": "Fixture: refused."} for n in last], stem=briefs[-1].stem)
        self.assertIn("state: done, 10 of 10 companies", sim.bto("next", "--run", run, env=env))

    def test_a_run_carries_on_after_a_pause(self):
        run, started, env = start(10)
        final, stats = sim.drive(run, SERVICE, env=env, first=started.split("\n", 1)[1], hit_rate=0.7, refuse_first=2)
        self.assertEqual(stats["pauses"], 1)
        self.assertIn("state: done, 10 of 10 companies", final)

    def test_a_finished_run_teaches_the_next_one_its_hit_rate(self):
        run, started, env = start(10)
        sim.drive(run, SERVICE, env=env, first=started.split("\n", 1)[1], hit_rate=0.7)
        rates = json.loads((Path(env["BTO_SALES_HOME"]) / "store" / "rates.json").read_text(encoding="utf-8"))
        self.assertEqual(rates[0]["services"], [SERVICE])
        self.assertGreaterEqual(rates[0]["checked"], rates[0]["covered"])


class Pages(unittest.TestCase):
    """The two pages and the small server between them and the run's folder."""

    @classmethod
    def setUpClass(cls):
        import threading
        from http.server import ThreadingHTTPServer
        from btolib import server
        from btolib.run import Run
        cls.run_folder, started, cls.env = start(10)
        sim.drive(cls.run_folder, SERVICE, env=cls.env, first=started.split("\n", 1)[1], hit_rate=0.7)
        cls.old_home = os.environ.get("BTO_SALES_HOME")
        os.environ["BTO_SALES_HOME"] = cls.env["BTO_SALES_HOME"]
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(Run(cls.run_folder), "tok", [0]))
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}/tok/"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        if cls.old_home is None:
            del os.environ["BTO_SALES_HOME"]
        else:
            os.environ["BTO_SALES_HOME"] = cls.old_home

    def get(self, route):
        import urllib.request
        with urllib.request.urlopen(self.base + route, timeout=5) as response:
            return response.read().decode("utf-8")

    def post(self, route, body, origin=False):
        import urllib.request
        request = urllib.request.Request(self.base + route, data=json.dumps(body).encode("utf-8"), method="POST",
                                         headers={"Content-Type": "application/json", **({"Origin": self.base.split("/tok")[0]} if origin else {})})
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    def table(self):
        return json.loads((Path(self.run_folder) / "results.json").read_text(encoding="utf-8"))

    def test_account_actions(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        from btolib import integrations as api
        data = self.table()
        row = dict(zip(data["headers"], data["rows"][0]))
        url = row["LinkedIn"]
        body = {"linkedin": url, "email": "ignore@example.org"}
        with patch.dict(os.environ, BTO_HUBSPOT_TOKEN="fixture", BTO_APOLLO_API_KEY=""), patch.object(api, "request") as call:
            self.assertEqual(json.loads(self.get("connections")), {"hubspot": True, "apollo": False})
            with self.assertRaises(HTTPError) as error:
                self.post("hubspot", body)
            self.assertEqual(error.exception.code, 403)
            self.assertFalse(self.post("apollo", body, True)["ok"])
            self.assertFalse(self.post("hubspot", {"linkedin": "missing"}, True)["ok"])
            call.assert_not_called()
            call.side_effect = [{"total": 0, "results": []}, {"id": "42"}]
            answer = self.post("hubspot", body, True)
            self.assertEqual(answer.get("message"), "Created", answer)
            fields = call.call_args.args[2]["properties"]
            self.assertNotIn("ignore@example.org", fields.values())
            hit = {"id": "42", "properties": dict(fields, jobtitle="Keep")}
            match = {"total": 1, "results": [hit]}
            call.side_effect = [match, {"id": "42"}]
            self.assertIn("Filled", api.sync("fixture", row, "work@example.org"))
            self.assertEqual(call.call_args.args[2], {"properties": {"email": "work@example.org"}})
            hit["properties"]["company"] = "Different"
            call.side_effect = [match, {"total": 2, "results": [hit, hit]}]
            self.assertIn("review", api.sync("fixture", row, ""))
            self.assertIn("review", api.sync("fixture", row, ""))
            person = {"email": "work@example.org", "email_status": "verified", "linkedin_url": url}
            call.side_effect = None
            call.return_value = {"person": person}
            self.assertEqual(api.enrich("fixture", url, "example.org", row["Company"]), person["email"])
            from urllib.parse import parse_qs, urlsplit
            endpoint, headers, payload = call.call_args.args
            self.assertEqual(parse_qs(urlsplit(endpoint).query), {
                "linkedin_url": [url], "reveal_personal_emails": ["false"], "reveal_phone_number": ["false"]})
            self.assertEqual(headers, {"X-Api-Key": "fixture"})
            self.assertEqual(payload, {})
            self.assertIsNone(api.enrich("fixture", url, "different.org", row["Company"]))
            person["email_status"] = "guessed"
            self.assertIsNone(api.enrich("fixture", url, "example.org", row["Company"]))
            person.update(email_status="verified", linkedin_url="https://linkedin.com/in/other")
            self.assertIsNone(api.enrich("fixture", url, "example.org", row["Company"]))

            os.environ.update(BTO_HUBSPOT_TOKEN="", BTO_APOLLO_API_KEY="fixture")
            domain = data["domains"][url] or "example.org"
            person.update(linkedin_url=url, email="work@" + domain,
                          organization={"name": row["Company"], "primary_domain": domain})
            self.assertIsNone(api.enrich("fixture", url, "", "Other employer"))
            answer = self.post("apollo", body, True)
            self.assertEqual(answer.get("message"), "Verified work email added", answer.get("error"))
            self.assertIn(person["email"], self.table()["rows"][0])
            call.reset_mock()
            self.assertEqual(self.post("apollo", body, True)["message"], "Existing email")
            call.assert_not_called()

    def test_selected_exports(self):
        import csv
        import io
        import zipfile
        from btolib import render
        data = self.table()
        rows = data["rows"][:5]
        idx = data["headers"].index
        ids = [row[idx("LinkedIn")] for row in rows]
        rows[0][idx("Sales angle")] = "=1+2"
        def read(content):
            return list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
        self.assertEqual(len(read(render.download(data, "csv", ids[:1])[1])), 2)
        self.assertIn("'=1+2", read(render.download(data, "csv", ids[:1])[1])[1])
        with zipfile.ZipFile(io.BytesIO(render.download(data, "xlsx", ids)[1])) as book:
            self.assertIsNone(book.testzip())
            self.assertNotIn(b"<f>", book.read("xl/worksheets/sheet1.xml"))
        for keys in ([], ["missing"], ids[:1] + ["missing"]):
            with self.assertRaises(ValueError):
                render.download(data, "csv", keys)

    def test_both_pages_carry_the_shared_stylesheet_and_their_data(self):
        for page in (self.get(""), self.get("results")):
            self.assertNotIn("/*CSS*/", page)
            self.assertIn("--accent:", page)
            self.assertNotIn("/*BOOT*/null", page)
            self.assertNotIn("/*DATA*/null", page)

    def test_no_service_is_chosen_until_somebody_chooses_one(self):
        self.assertEqual(catalog()["defaults"]["services"], [])
        answer = self.post("count", {"locations": ["Germany"]})
        self.assertTrue(answer["ok"])
        self.assertIn("no service yet", answer["summary"])

    def test_the_page_never_has_to_say_where_to_look(self):
        listed = self.post("count", {"services": [SERVICE], "locations": ["Germany"]})
        other = self.post("count", {"services": [SERVICE], "geography": "Luxembourg"})
        self.assertEqual((listed["source"], other["source"]), ("database", "web"))

    def test_a_contact_marked_wrong_leaves_and_the_table_stays_in_place(self):
        before = self.table()
        company, linkedin, name = (before["rows"][0][before["headers"].index(key)] for key in ("Company", "LinkedIn", "Contact"))
        order = list(dict.fromkeys(row[0] for row in before["rows"]))
        answer = self.post("wrong", {"linkedin": linkedin})
        self.assertTrue(answer["ok"])
        after = answer["data"]
        self.assertNotIn(linkedin, [row[after["headers"].index("LinkedIn")] for row in after["rows"]])
        self.assertEqual([item["name"] for item in after["wrong"]], [name])
        rest = [name for name in order if name != company]
        self.assertEqual([name for name in dict.fromkeys(row[0] for row in after["rows"]) if name in rest], rest)
        self.assertNotIn(linkedin, (Path(self.run_folder) / "results.csv").read_text(encoding="utf-8-sig"))
        back = self.post("restore", {"linkedin": linkedin})["data"]
        self.assertEqual(back["wrong"], [])
        self.assertEqual([row[:13] for row in back["rows"]], [row[:13] for row in before["rows"]])

    def test_a_person_who_is_not_in_the_search_is_refused_in_plain_words(self):
        answer = self.post("wrong", {"linkedin": "https://www.linkedin.com/in/nobody-at-all"})
        self.assertEqual((answer["ok"], answer["error"]), (False, "That person is not in this search."))

    def test_the_timing_report_holds_the_persons_own_time(self):
        self.get("results")
        self.post("took", {})
        report = sim.bto("timing", "--run", self.run_folder, env=self.env)
        self.assertIn("results open until first copy or download:", report)


class Install(unittest.TestCase):
    def test_every_manifest_carries_the_catalog_version(self):
        version = catalog()["version"]
        for name in (".claude-plugin/plugin.json", "plugin.json", ".codex-plugin/plugin.json"):
            manifest = json.loads((ROOT / name).read_text(encoding="utf-8"))
            self.assertEqual(manifest["version"], version, name)
            self.assertEqual(manifest["name"], "bto-sales", name)

    def test_the_two_codex_manifests_are_the_same(self):
        self.assertEqual((ROOT / "plugin.json").read_text(encoding="utf-8"), (ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))

    def test_marketplaces_and_hooks_are_valid_json_and_name_the_plugin(self):
        for name in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
            self.assertEqual(json.loads((ROOT / name).read_text(encoding="utf-8"))["plugins"][0]["name"], "bto-sales", name)
        self.assertIn("PostToolUse", json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"])

    def test_the_researcher_names_a_model(self):
        head = (ROOT / "agents/researcher.md").read_text(encoding="utf-8").split("---")[1]
        self.assertIn("model: sonnet", head)


if __name__ == "__main__":
    unittest.main()
