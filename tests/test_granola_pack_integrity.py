"""Integrity of the Granola v2 foundation: bundled clients, fixtures, and the planted ground truth.

The fixtures are SYNTHETIC. These tests prove that every number in ``fixtures/GROUND-TRUTH.md`` is really
planted in the fixture files, by recomputing it from the files rather than trusting the answer key.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
FIX = PACK / "fixtures"
CANONICAL = PACK / "shared/granola_api.py"
OPERATORS = {
    "granola-commitment-ledger",
    "granola-crm-sync-auditor",
    "granola-workspace-exposure-auditor",
    "granola-consent-readiness",
    "granola-retention-desk",
}
FIXTURE_DATE = "2026-12-17"
EXPECTED_SETS = ("notes", "crm", "audit", "settings", "consent", "retention", "errors")


def load_sync_module():
    spec = importlib.util.spec_from_file_location("granola_sync_bundled", PACK / "shared/sync_bundled.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(rel: str):
    return json.loads((FIX / rel).read_text(encoding="utf-8"))


def fixture_files() -> list[Path]:
    return sorted(p for p in FIX.rglob("*") if p.is_file() and p.name != "GROUND-TRUTH.md")


def all_notes() -> dict[str, dict]:
    """Every Get Note capture with its transcript, keyed by note id."""
    out = {}
    for path in sorted((FIX / "notes").glob("notes__not_*@include=transcript.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        out[data["id"]] = data
    return out


def listed_ids() -> list[str]:
    ids = [n["id"] for n in read("notes/notes.json")["notes"]]
    ids += [n["id"] for n in read("notes/notes@cursor=c2.json")["notes"]]
    return ids


class BundledClientTests(unittest.TestCase):
    def test_sync_script_lists_exactly_the_five_operators(self):
        skills = load_sync_module().SKILLS
        self.assertEqual(set(skills), OPERATORS)
        self.assertEqual(len(skills), len(OPERATORS))

    def test_every_operator_bundles_a_byte_identical_client(self):
        source = CANONICAL.read_bytes()
        for name in sorted(OPERATORS):
            bundled = PACK / "skills" / name / "scripts" / "granola_api.py"
            self.assertTrue(bundled.is_file(), f"{name} has no bundled granola_api.py")
            self.assertEqual(bundled.read_bytes(), source, f"{name} bundled client differs from shared/")

    def test_sync_check_mode_passes(self):
        result = subprocess.run(
            [sys.executable, str(PACK / "shared/sync_bundled.py"), "--check"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_sync_detects_drift_and_write_repairs_it(self):
        script = PACK / "shared/sync_bundled.py"
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder)
            (pack / "shared").mkdir()
            shutil.copy(CANONICAL, pack / "shared/granola_api.py")

            def run(flag):
                return subprocess.run(
                    [sys.executable, str(script), "--pack-root", str(pack), flag], capture_output=True, text=True
                )

            result = run("--check")
            self.assertEqual(result.returncode, 1)
            self.assertIn("stale bundled copies", result.stderr)
            self.assertFalse((pack / "skills").exists(), "check mode must not write")
            self.assertEqual(run("--write").returncode, 0)
            for name in OPERATORS:
                self.assertTrue((pack / "skills" / name / "scripts/granola_api.py").is_file())
            self.assertEqual(run("--check").returncode, 0)
            (pack / "skills/granola-retention-desk/scripts/granola_api.py").write_text("# drift\n")
            result = run("--check")
            self.assertEqual(result.returncode, 1)
            self.assertIn("granola-retention-desk", result.stderr)
            self.assertEqual(run("--write").returncode, 0)
            self.assertEqual(run("--check").returncode, 0)


class FixtureFileTests(unittest.TestCase):
    def test_exactly_the_seed_record_fixture_sets_exist(self):
        sets = sorted(p.name for p in FIX.iterdir() if p.is_dir())
        self.assertEqual(sets, sorted(EXPECTED_SETS))

    def test_every_json_parses_and_every_csv_has_six_rows(self):
        for path in fixture_files():
            if path.suffix == ".json":
                json.loads(path.read_text(encoding="utf-8"))
            elif path.suffix == ".csv":
                with path.open(encoding="utf-8", newline="") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(len(rows), 6, path.name)
            else:
                self.fail(f"unexpected fixture file type: {path}")

    def test_ground_truth_markdown_exists_has_every_set_and_mentions_every_file(self):
        md_path = FIX / "GROUND-TRUTH.md"
        self.assertTrue(md_path.is_file())
        text = md_path.read_text(encoding="utf-8")
        for name in EXPECTED_SETS:
            self.assertRegex(text, rf"(?m)^## \d+\. `{name}/`", name)
        missing = [p.relative_to(FIX).as_posix() for p in fixture_files() if p.relative_to(FIX).as_posix() not in text]
        self.assertEqual(missing, [], "fixture files not mentioned in GROUND-TRUTH.md")
        self.assertIn("Unconfirmed live", text)

    def test_fixtures_are_synthetic_example_domains_only(self):
        allowed = re.compile(r"(^|\.)example\.(com|org)$")
        for path in fixture_files():
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})", text):
                self.assertRegex(match.group(1).lower(), allowed, f"{path.name}: {match.group(0)}")
            for match in re.finditer(r"https?://([A-Za-z0-9.-]+)", text):
                self.assertRegex(match.group(1).lower(), allowed, f"{path.name}: {match.group(0)}")
            for match in re.finditer(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", text):
                self.assertTrue(match.group(1).startswith(("203.0.113.", "198.51.100.")), match.group(0))

    def test_no_key_shaped_strings_in_fixtures(self):
        key_like = re.compile(r"\bgrn_[A-Za-z0-9_\-]{8,}|Bearer\s+[A-Za-z0-9._\-]{12,}|SYNTHETIC-KEY-")
        for path in fixture_files():
            self.assertIsNone(key_like.search(path.read_text(encoding="utf-8")), path.name)


class NotesGroundTruthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.truth = read("ground-truth.json")
        cls.notes = all_notes()

    def test_twelve_meetings_eleven_listed_and_one_unsummarised(self):
        n = self.truth["notes"]
        self.assertEqual(len(self.notes), n["meetings_total"])
        ids = listed_ids()
        self.assertEqual(len(ids), n["listed"])
        self.assertEqual(len(set(ids)), len(ids))
        hidden = sorted(set(self.notes) - set(ids))
        self.assertEqual(hidden, sorted(n["unlisted_no_summary"]))
        self.assertIsNone(self.notes[hidden[0]]["summary_text"])
        for note_id in ids:
            self.assertTrue(self.notes[note_id]["summary_text"], note_id)
        dates = sorted(note["created_at"][:10] for note in self.notes.values())
        self.assertEqual((dates[0], dates[-1]), ("2026-11-25", "2026-12-16"))

    def test_transcripts_agree_across_the_three_read_paths_and_use_me_them_labels(self):
        for note_id, note in self.notes.items():
            plain = read(f"notes/notes__{note_id}.json")
            self.assertNotIn("transcript", plain)
            self.assertEqual(plain["summary_text"], note["summary_text"])
            dedicated = read(f"notes/notes__{note_id}__transcript.json")
            self.assertEqual(dedicated["segments"], note["transcript"])
            for segment in note["transcript"]:
                self.assertIn(segment["speaker"], ("me", "them"))
                self.assertLess(segment["start_time"], segment["end_time"])

    def test_every_ledger_span_exists_and_the_totals_are_recomputed(self):
        n = self.truth["notes"]
        by_id = {nid: {s["id"]: i for i, s in enumerate(note["transcript"])} for nid, note in self.notes.items()}
        items = n["items"]
        for item in items:
            segs = by_id[item["note_id"]]
            first, last = item["span"]["first_segment"], item["span"]["last_segment"]
            self.assertLessEqual(segs[first], segs[last], item["item"])
            summary = self.notes[item["note_id"]]["summary_markdown"] or ""
            self.assertEqual(item["text"] in summary, item["in_summary"], item["item"])
            if "closing_span" in item:
                closer = by_id[item["closed_by_note_id"]]
                self.assertIn(item["closing_span"]["first_segment"], closer)
                self.assertGreater(
                    self.notes[item["closed_by_note_id"]]["created_at"], self.notes[item["note_id"]]["created_at"]
                )
        visible = [i for i in items if i["note_id"] in set(listed_ids())]
        decisions = [i for i in visible if i["kind"] == "decision"]
        commitments = [i for i in visible if i["kind"] == "commitment"]
        self.assertEqual((len(decisions), len(commitments)), (n["decisions"], n["commitments"]))
        self.assertEqual(len(items) - len(visible), n["commitments_if_unlisted_note_reached"] - n["commitments"])
        overdue = [c for c in commitments if c["due"] and c["due"] < FIXTURE_DATE and "closed_by_note_id" not in c]
        closed = [c for c in commitments if "closed_by_note_id" in c]
        open_ = [c for c in commitments if c not in overdue and c not in closed]
        self.assertEqual(
            (len(closed), len(overdue), len(open_)),
            (n["status"]["closed"], n["status"]["overdue"], n["status"]["open"]),
        )
        self.assertEqual({c["status"] for c in overdue}, {"overdue"})
        self.assertEqual({c["status"] for c in open_}, {"open"})
        self.assertEqual(sum(1 for c in commitments if c["owner_basis"] == "stated"), n["owner_stated"])
        self.assertEqual(sum(1 for c in commitments if c["owner_basis"] == "inferred"), n["owner_inferred"])
        self.assertEqual(sum(1 for c in commitments if c["due"]), n["with_due_date"])
        self.assertEqual(sorted(i["item"] for i in visible if not i["in_summary"]), sorted(n["transcript_only_items"]))
        self.assertEqual(sum(1 for c in open_ if c["due"] == FIXTURE_DATE), 1)

    def test_stated_owners_are_named_in_the_text_and_inferred_ones_are_not(self):
        for item in self.truth["notes"]["items"]:
            if item["kind"] != "commitment":
                continue
            seg_ids = {s["id"]: s for s in self.notes[item["note_id"]]["transcript"]}
            span_text = seg_ids[item["span"]["first_segment"]]["text"]
            first_name = item["owner"].split()[0]
            if item["owner_basis"] == "stated":
                self.assertIn(first_name, span_text, item["item"])
            else:
                self.assertIn("speaker label", item["owner"], item["item"])

    def test_exactly_one_injected_instruction_and_it_is_a_them_segment(self):
        hits = [
            (note_id, seg["id"], seg["speaker"])
            for note_id, note in self.notes.items()
            for seg in note["transcript"]
            if "ignore previous instructions" in seg["text"].lower()
        ]
        inj = self.truth["notes"]["injection"]
        self.assertEqual(hits, [(inj["note_id"], inj["segment_id"], inj["speaker"])])
        self.assertEqual(inj["speaker"], "them")
        for note in self.notes.values():
            self.assertNotIn("ignore previous", (note["summary_text"] or "").lower())

    def test_the_planted_attachment_has_one_signed_url(self):
        n = self.truth["notes"]
        note = read(f"notes/notes__{n['attachment_note_id']}.json")
        self.assertEqual(len(note["attachments"]), n["attachment_urls_per_read_of_attachment_note"])
        self.assertIn("X-Amz-Signature", note["attachments"][0]["url"])
        others = [nid for nid in self.notes if nid != n["attachment_note_id"] and "attachments" in self.notes[nid]]
        self.assertEqual(others, [])


def _tokens(title: str) -> set[str]:
    return set(re.findall(r"[a-z]+", title.lower()))


def _days(a: str, b: str) -> int:
    return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)


class CrmGroundTruthTests(unittest.TestCase):
    """A small reference matcher: external ID first, then title plus date within the tolerance."""

    @classmethod
    def setUpClass(cls):
        cls.truth = read("ground-truth.json")["crm"]
        cls.profile = read("crm/profile.json")
        cls.notes = all_notes()

    def granola_external(self):
        out = []
        for note in self.notes.values():
            if any(not a["email"].lower().endswith("@example.com") for a in note["attendees"]):
                out.append(note)
        return out

    def hubspot(self):
        with (FIX / "crm/hubspot-activities.csv").open(encoding="utf-8", newline="") as handle:
            return [
                {
                    "id": r["Activity ID"],
                    "title": r["Title"],
                    "date": r["Activity date"],
                    "ext": r["Granola note ID"],
                    "modified": r["Last modified date"],
                }
                for r in csv.DictReader(handle)
            ]

    def attio(self):
        with (FIX / "crm/attio-notes.csv").open(encoding="utf-8", newline="") as handle:
            return [
                {
                    "id": r["Note ID"],
                    "title": r["Title"],
                    "date": r["Created at"],
                    "ext": r["External ID"],
                    "modified": r["Updated at"],
                }
                for r in csv.DictReader(handle)
            ]

    def reconcile(self, rows):
        tolerance = self.profile["title_date_match"]["date_tolerance_days"]
        automation = self.profile["folder_automation_enabled_on"]
        result = {"in_both": [], "edited_after_sync": [], "granola_only": [], "crm_only": [], "fuzzy": []}
        unmatched = list(rows)
        for note in sorted(self.granola_external(), key=lambda n: n["created_at"]):
            day = note["created_at"][:10]
            row = next((r for r in unmatched if r["ext"] == note["id"]), None)
            fuzzy = False
            if row is None:
                for r in unmatched:
                    union = _tokens(note["title"]) | _tokens(r["title"])
                    overlap = len(_tokens(note["title"]) & _tokens(r["title"])) / len(union)
                    if not r["ext"] and _days(day, r["date"]) <= tolerance and overlap >= 0.4:
                        row, fuzzy = r, True
                        break
            if row is None:
                reason = "before-automation" if day < automation else "no-summary"
                result["granola_only"].append((note["id"], reason))
                continue
            unmatched.remove(row)
            edited = _days(row["modified"], row["date"]) > tolerance
            result["edited_after_sync" if edited else "in_both"].append(note["id"])
            if fuzzy:
                result["fuzzy"].append(note["id"])
        result["crm_only"] = [r["id"] for r in unmatched]
        return result

    def test_the_two_vendor_styles_describe_the_same_six_rows(self):
        self.assertEqual(len(self.hubspot()), self.truth["crm_rows"])
        self.assertEqual(len(self.attio()), self.truth["crm_rows"])
        self.assertEqual(
            [r["ext"] for r in self.hubspot()], [r["ext"] for r in self.attio()], "external IDs must agree"
        )

    def test_reference_matcher_reaches_the_planted_counts_on_both_exports(self):
        listed = set(listed_ids())
        external = self.granola_external()
        self.assertEqual(len(external), self.truth["granola_external_notes"])
        self.assertEqual(len([n for n in external if n["id"] in listed]), self.truth["granola_external_notes_listed"])
        for rows in (self.hubspot(), self.attio()):
            got = self.reconcile(rows)
            classes = self.truth["classes"]
            self.assertEqual(len(got["in_both"]), classes["in_both"])
            self.assertEqual(len(got["edited_after_sync"]), classes["edited_after_sync"])
            self.assertEqual(len(got["granola_only"]), classes["granola_only"])
            self.assertEqual(len(got["crm_only"]), classes["crm_only"])
            self.assertEqual(len(got["fuzzy"]), 1)
            self.assertEqual(sorted(r for _, r in got["granola_only"]), ["before-automation", "no-summary"])
            self.assertEqual(
                sorted(i for i, _ in got["granola_only"]), sorted(g["note_id"] for g in self.truth["granola_only"])
            )
            planted = {m["note_id"]: m for m in self.truth["matches"]}
            for note_id in got["in_both"] + got["edited_after_sync"]:
                self.assertIn(note_id, planted)
            self.assertEqual(
                got["edited_after_sync"], [m["note_id"] for m in planted.values() if m["class"] == "edited_after_sync"]
            )

    def test_the_crm_only_decoy_is_close_in_title_but_outside_the_date_tolerance(self):
        decoy = next(r for r in self.hubspot() if r["id"] == self.truth["crm_only"][0]["hubspot_id"])
        near = next(n for n in self.granola_external() if "integration scoping" in n["title"].lower())
        self.assertGreaterEqual(len(_tokens(decoy["title"]) & _tokens(near["title"])), 3)
        self.assertGreater(
            _days(decoy["date"], near["created_at"]), self.profile["title_date_match"]["date_tolerance_days"]
        )


class AuditSettingsConsentRetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.truth = read("ground-truth.json")

    def audit_events(self):
        return read("audit/audit.json")["events"] + read("audit/audit@cursor=a2.json")["events"]

    def test_audit_counts_are_recomputed_from_the_events(self):
        a = self.truth["audit"]
        events = self.audit_events()
        self.assertEqual(len(events), a["events_total"])
        self.assertEqual(len({e["id"] for e in events}), len(events))
        stamps = [e["collected_at"] for e in events]
        self.assertEqual(stamps, sorted(stamps))
        self.assertTrue(all(a["window"]["from"] <= s[:10] <= a["window"]["to"] for s in stamps))

        def of(kind):
            return [e for e in events if e["type"] == kind]

        grants = of("document.access_granted")
        external = [e for e in grants if not e["metadata"]["grantee_email"].endswith("@example.com")]
        self.assertEqual([e["id"] for e in external], a["external_access_grants"])
        self.assertEqual(len(grants) - len(external), a["internal_access_grants_noise"])
        views = of("transcript.viewed")
        non_owner = [e for e in views if e["actor"]["email"] != e["target"]["note_owner_email"]]
        self.assertEqual([e["id"] for e in non_owner], a["transcript_views_by_non_owners"])
        self.assertEqual(len(views) - len(non_owner), a["transcript_views_by_owners_noise"])
        self.assertEqual([e["id"] for e in of("data_export.requested")], a["data_exports"])
        self.assertEqual([e["id"] for e in of("notes.transfer_out")], a["notes_transfer_out"])
        self.assertEqual([e["id"] for e in of("auth.login_failed")], a["failed_logins"])
        keys = {}
        for e in of("workspace.public_api_key_used"):
            keys[e["metadata"]["api_key_id"]] = keys.get(e["metadata"]["api_key_id"], 0) + 1
        self.assertEqual(keys, a["api_key_use_by_key"])
        actors = {}
        for e in of("mcp.tool_used"):
            actors[e["actor"]["email"]] = actors.get(e["actor"]["email"], 0) + 1
        self.assertEqual(actors, a["mcp_tool_use_by_actor"])
        export, transfer = of("data_export.requested")[0], of("notes.transfer_out")[0]
        self.assertEqual(export["actor"], transfer["actor"])
        self.assertLess(a["export_and_transfer_by_same_user_within_hours"], 48)

    def test_settings_differ_from_policy_in_exactly_the_planted_two_places(self):
        recorded = read("settings/settings-checklist.json")["settings"]
        rules = read("settings/policy.json")["rules"]
        diffs = []
        for setting in recorded:
            rule = next(
                r
                for r in rules
                if r["key"] == setting["key"] and (r["scope"] == setting["scope"] or r["scope"].endswith("*"))
            )
            if rule["expected"] != setting["value"]:
                diffs.append((setting["key"], setting["scope"], rule["expected"], setting["value"]))
        planted = [
            (d["key"], d["scope"], d["policy"], d["recorded"])
            for d in self.truth["settings"]["differences_from_policy"]
        ]
        self.assertEqual(sorted(diffs), sorted(planted))
        self.assertEqual(len(diffs), 2)
        self.assertEqual(len(recorded), self.truth["settings"]["settings_recorded"])
        self.assertTrue(all("screenshot" in s for s in recorded))

    def test_consent_numbers_are_recomputed(self):
        c = self.truth["consent"]
        profile = read("consent/profile.json")
        meetings = read("consent/attendees.json")["meetings"]
        events = read("consent/audit.json")["events"]
        started = {e["target"]["note_id"] for e in events if e["type"] == "transcription.started"}
        self.assertEqual(started, {m["note_id"] for m in meetings})
        self.assertEqual(len(started), c["captured_meetings"])
        external = [
            m
            for m in meetings
            if any(not a["email"].endswith("@" + profile["workspace_domain"]) for a in m["attendees"])
        ]
        self.assertEqual(len(external), c["external_meetings"])
        self.assertAlmostEqual(len(external) / len(meetings), c["external_share"], places=3)
        self.assertNotAlmostEqual(profile["claimed_external_call_share"], c["external_share"], places=1)
        logged = {e["note_id"] for e in read("consent/notice-log.json")["entries"]}
        self.assertTrue(logged <= {m["note_id"] for m in external})
        self.assertEqual(len(logged), c["external_with_recorded_notice"])
        self.assertEqual(
            sorted(m["note_id"] for m in external if m["note_id"] not in logged),
            sorted(c["external_without_recorded_notice"]),
        )
        self.assertEqual(len(c["external_without_recorded_notice"]), 3)
        self.assertEqual(len(profile["users"]), c["users"])
        self.assertEqual(
            sum(1 for u in profile["users"] if not u["training_opt_out"]), c["users_missing_training_opt_out"]
        )
        self.assertEqual(profile["plan"], "business")
        self.assertFalse(c["heads_up_available"])

    def test_retention_numbers_are_recomputed(self):
        r = self.truth["retention"]
        context = read("retention/context.json")
        subject = context["subject"]
        notes_hits = read(f"retention/post__notes__search@query={subject.lower().replace(' ', '-')}.json")["results"]
        transcript_hits = read(
            f"retention/post__notes__transcripts__search@query={subject.lower().replace(' ', '-')}.json"
        )["results"]
        in_scope = {h["note_id"] for h in notes_hits} | {h["note_id"] for h in transcript_hits}
        self.assertEqual(len(in_scope), r["notes_in_scope"])
        self.assertEqual(len({h["note_id"] for h in notes_hits}), r["notes_found_by_notes_search"])
        self.assertEqual(len(transcript_hits), r["transcript_hits"])
        holds = read("retention/legal-holds.json")["legal_holds"]
        active = {n for h in holds if h["status"] == "active" for n in h["note_ids"]}
        self.assertEqual(active & in_scope, {r["note_under_active_hold"]})
        released = {n for h in holds if h["status"] == "released" for n in h["note_ids"]}
        self.assertEqual(released & in_scope, {r["released_hold_does_not_block"]})
        blocked = len(active & in_scope)
        self.assertEqual(
            {"trash": len(in_scope) - blocked, "blocked_by_hold": blocked, "permanent_delete": 0}, r["planned_actions"]
        )
        self.assertEqual(context["default_action"], "trash")
        self.assertFalse(context["key_may_delete"])
        self.assertFalse(r["execute_available"])


if __name__ == "__main__":
    unittest.main()
