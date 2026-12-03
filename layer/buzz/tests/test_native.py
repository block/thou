"""Synthetic temp stores only; never consult the user's store or model services.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s layer/buzz/tests -v
"""

from concurrent.futures import ThreadPoolExecutor
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
NATIVE = Path(__file__).resolve().parents[1] / "native.py"
spec = importlib.util.spec_from_file_location("buzz_native", NATIVE)
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
PID = "20261112T170301Z-7f3a"


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="buzz-native-test-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "store"
        self.environment = mock.patch.dict(os.environ, {
            "HOME": str(self.base / "unused-home"),
            "ME_HOME": str(self.base / "unused-env-store"),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def put(self, rel, data):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return path

    def store(self, policy=None, text="My own words.\n"):
        self.put("me.md", text)
        if policy is not None:
            self.put("policy.json", json.dumps(policy))

    def proposal(self, body="Prefer tea.\n", target="me.md", pid=PID):
        data = native.formats.new_proposal(target, body, "The person asked.",
                                           "fixture 1.0", "2026-11-12T17:03:01Z")
        self.put("proposals/" + pid + ".md", data)
        return native.formats.Proposal(pid + ".md", data).body

    def call(self, operation, **values):
        request = {"root": str(self.root)}
        request.update(values)
        return native.handle(operation, request)

    def good(self, operation, **values):
        answer = self.call(operation, **values)
        self.assertTrue(answer["ok"], answer)
        return answer["data"]

    def bad(self, operation, code, **values):
        answer = self.call(operation, **values)
        self.assertFalse(answer["ok"], answer)
        self.assertEqual(code, answer["error"]["code"], answer)
        return answer

    def files(self):
        if not self.root.exists():
            return {}
        return {str(p.relative_to(self.root)): (os.readlink(p) if p.is_symlink() else p.read_bytes())
                for p in self.root.rglob("*") if p.is_symlink() or p.is_file()}

    def decide(self, words, decision="accept", **extras):
        request = dict(approved=True, proposal=PID, decision=decision, words=words, target="me.md")
        request.update(extras)
        return self.call("decide", **request)

    def test_default_root_follows_s1_1_and_supports_explicit_override(self):
        # S1.1: omitting root resolves ME_HOME when set and non-empty.
        env_store = self.base / "unused-env-store"
        res_env = native.handle("status", {})
        self.assertTrue(res_env["ok"], res_env)
        self.assertEqual(str(env_store), res_env["data"]["root"])
        self.assertEqual("absent", res_env["data"]["memory"])
        self.assertFalse(env_store.exists())

        # S1.1: with ME_HOME unset/empty, omitting root resolves $HOME/.me (temp HOME).
        home_me = self.base / "unused-home" / ".me"
        with mock.patch.dict(os.environ, {"ME_HOME": ""}):
            res_home = native.handle("status", {})
            self.assertTrue(res_home["ok"], res_home)
            self.assertEqual(str(home_me), res_home["data"]["root"])
            self.assertEqual("absent", res_home["data"]["memory"])
            self.assertFalse(home_me.exists())

            # S2.2: unknown top-level entries at ~/.me are ignored with a notice, never rejecting the store.
            (home_me / "sources").mkdir(parents=True)
            (home_me / "extra.txt").write_text("EXTRA_CANARY", encoding="utf-8")
            (home_me / ".git").mkdir()
            res_unknown = native.handle("status", {})
            self.assertTrue(res_unknown["ok"], res_unknown)
            self.assertEqual("absent", res_unknown["data"]["memory"])
            self.assertIn("ignored: extra.txt, sources (S2.2)", res_unknown["data"]["notices"])
            self.assertNotIn(".git", json.dumps(res_unknown))
            self.assertNotIn("EXTRA_CANARY", json.dumps(res_unknown))

        # Explicit absolute root acts as an off-spec local override and never touches ME_HOME.
        result = self.good("status")
        self.assertEqual(str(self.root), result["root"])
        self.assertEqual("absent", result["memory"])
        self.assertFalse(self.root.exists())
        self.assertFalse(env_store.exists())

    def test_absence_reads_do_not_create(self):
        for existing_directory in (False, True):
            if existing_directory:
                self.root.mkdir()
            for operation in ("status", "context", "pending"):
                data = self.good(operation)
                self.assertEqual("absent", data["memory"])
                self.assertEqual([], data.get("entries", []))
                self.assertEqual([], data.get("proposals", []))
                self.assertEqual({}, self.files())
            self.assertEqual(existing_directory, self.root.exists())

    def test_missing_policy_is_public_document_mode(self):
        self.store()
        self.assertEqual("on", self.good("status")["memory"])
        self.assertEqual("My own words.\n", self.good("context")["entries"][0]["text"])
        before = self.files()
        result = self.good("policy", approved=True, state="on")
        self.assertEqual([], result["journal"])
        self.assertEqual(before, self.files())
        self.assertFalse((self.root / "policy.json").exists())

    def test_off_reads_only_policy_and_discloses_no_other_content(self):
        self.store(text="PERSON_CANARY\n")
        self.put("watches.md", "- WATCH_CANARY\n")
        self.proposal("PROPOSAL_CANARY\n")
        policies = [b'{"state":"off"}', b'broken', b'{"state":"ON"}', b'{}', b'',
                    b'{"state":"on","state":"off"}', b'{"state":"on","x":{"a":1,"a":2}}']
        original = native.StoreFS.read
        for policy in policies:
            self.put("policy.json", policy)
            reads = []

            def guarded(fs, rel):
                reads.append(rel)
                self.assertEqual("policy.json", rel)
                return original(fs, rel)

            with mock.patch.object(native.StoreFS, "read", guarded), mock.patch.object(
                    native, "_metadata", side_effect=AssertionError("No source metadata while off")):
                for operation in ("status", "context", "pending"):
                    data = self.good(operation)
                    self.assertEqual("off", data["memory"])
                    self.assertEqual([], data.get("entries", []))
                    self.assertEqual([], data.get("proposals", []))
                    self.assertNotIn("CANARY", json.dumps(data))
            self.assertTrue(reads)

    def test_off_revision_and_token_ignore_sources_and_unknown_entries(self):
        self.store({"state": "off"})
        before = self.good("context")
        self.put("me.md", "Different private words.\n")
        self.put("watches.md", "- Different private watch.\n")
        self.put("extra/private", "UNKNOWN_CANARY")
        self.assertEqual(before, self.good("context"))
        self.assertEqual([], self.good("pending")["proposals"])

    def test_links_are_not_followed_but_root_link_is_supported(self):
        self.root.mkdir()
        outside = self.base / "outside"
        outside.write_text("OUTSIDE_CANARY", encoding="utf-8")
        (self.root / "me.md").symlink_to(outside)
        self.assertEqual("absent", self.good("context")["memory"])
        (self.root / "me.md").unlink()
        self.store()
        (self.root / "watches.md").symlink_to(outside)
        data = self.good("context")
        self.assertEqual(["person"], [e["kind"] for e in data["entries"]])
        self.assertNotIn("OUTSIDE_CANARY", json.dumps(data))
        (self.root / "policy.json").symlink_to(outside)
        with mock.patch.object(native.StoreFS, "read", side_effect=AssertionError("Do not read links")):
            self.assertEqual("off", self.good("context")["memory"])
        (self.root / "policy.json").unlink()
        alias = self.base / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.assertEqual("on", self.good("status", root=str(alias))["memory"])

    def test_unknown_top_level_entries_are_ignored_with_notice(self):
        self.store()
        self.put("unrelated/private", "UNRELATED_CANARY")
        self.put("sources/notes.txt", "SOURCES_CANARY")
        self.put("scratch.txt", "SCRATCH_CANARY")
        self.put(".git/HEAD", "ref: refs/heads/main\n")
        self.put(".hidden", "HIDDEN_CANARY")
        (self.root / "dangling").symlink_to(self.base / "does-not-exist")
        before = self.files()
        for operation in ("status", "context", "pending"):
            data = self.good(operation)
            self.assertEqual("on", data["memory"])
            self.assertIn("ignored: dangling, scratch.txt, sources, unrelated (S2.2)", data["notices"])
            dump = json.dumps(data)
            self.assertNotIn("CANARY", dump)
            self.assertNotIn(".git", dump)
            self.assertNotIn(".hidden", dump)
        self.assertEqual(before, self.files())

    def test_unknown_top_level_entries_do_not_block_start(self):
        self.root.mkdir()
        self.put("sources/private", "SOURCES_CANARY")
        (self.root / "dangling").symlink_to(self.base / "does-not-exist")
        result = self.good("start", approved=True, text="Own words.")
        self.assertEqual(str(self.root), result["root"])
        self.assertEqual(b"Own words.\n", (self.root / "me.md").read_bytes())
        self.assertEqual("SOURCES_CANARY", (self.root / "sources/private").read_text(encoding="utf-8"))
        self.assertTrue((self.root / "dangling").is_symlink())

    def test_start_uses_exact_person_words_and_buzz_journal_identity(self):
        text = "Café on Mondays.\nKeep this [unparsed] line."
        data = self.good("start", approved=True, text=text)
        self.assertEqual((text + "\n").encode("utf-8"), (self.root / "me.md").read_bytes())
        journal = (self.root / "journal.md").read_text(encoding="utf-8")
        self.assertIn("| host: buzz-thou 0.1.0 (native-ui) | authority: person direct", journal)
        self.assertNotIn("Café", journal)
        self.assertNotIn("unparsed", journal)
        self.assertEqual("on", data["memory"])
        self.assertFalse((self.root / "policy.json").exists())
        self.assertFalse((self.root / ".me.lock").exists())
        self.assertEqual("thou-layer", native.Host(root=str(self.root)).host()["name"])
        self.assertEqual(0o700, self.root.stat().st_mode & 0o777)
        self.assertEqual(0o600, (self.root / "me.md").stat().st_mode & 0o777)
        before = self.files()
        self.bad("start", "exists", approved=True, text="Replacement")
        self.assertEqual(before, self.files())

    def test_start_preserves_public_new_file_line_ending_rules(self):
        self.good("start", approved=True, text="First.\r\nSecond.\r\n\r\n")
        self.assertEqual(b"First.\nSecond.\n", (self.root / "me.md").read_bytes())

    def test_start_never_creates_parent_directories(self):
        self.root = self.base / "missing-parent" / "store"
        self.bad("start", "bad_path", approved=True, text="Own words.")
        self.assertFalse(self.root.parent.exists())

    def test_all_mutations_require_literal_true(self):
        self.store()
        words = self.proposal()
        for operation, values in (("start", {"text": "Own words."}),
                                  ("policy", {"state": "off"}),
                                  ("decide", {"proposal": PID, "decision": "accept", "words": words, "target": "me.md"})):
            before = self.files()
            self.bad(operation, "approval_required", **values)
            for approved in (False, None, 1, "true", [], {}):
                self.bad(operation, "approval_required", approved=approved, **values)
            self.assertEqual(before, self.files())

    def test_unsupported_spec_blocks_writes_but_off_remains_possible(self):
        self.store()
        words = self.proposal()
        for version in ("9.0", "0.2", "0.1.0", 1, None, {}):
            self.put("policy.json", json.dumps({"state": "on", "spec": version, "keep": ["original"]}))
            before = self.files()
            self.assertTrue(self.good("status")["notices"])
            self.assertEqual("unsupported_spec", self.decide(words)["error"]["code"])
            self.bad("policy", "unsupported_spec", approved=True, state="on")
            self.assertEqual(before, self.files())
            self.good("policy", approved=True, state="off")
            policy = json.loads((self.root / "policy.json").read_bytes())
            self.assertEqual({"state": "off", "spec": version, "keep": ["original"]}, policy)
            self.bad("policy", "unsupported_spec", approved=True, state="on")

    def test_start_unsupported_spec_and_off_do_not_write(self):
        self.put("policy.json", '{"state":"on","spec":"0.2"}')
        before = self.files()
        self.bad("start", "unsupported_spec", approved=True, text="Person text")
        self.assertEqual(before, self.files())
        self.put("policy.json", '{"state":"off","spec":"0.1"}')
        before = self.files()
        self.bad("start", "memory_off", approved=True, text="Person text")
        self.assertEqual(before, self.files())

    def test_supported_spec_and_policy_receipts(self):
        self.store({"state": "on", "spec": "0.1", "unknown": {"keep": True}})
        words = self.proposal()
        self.assertTrue(self.decide(words)["ok"])
        self.good("policy", approved=True, state="off")
        self.good("policy", approved=True, state="on")
        policy = json.loads((self.root / "policy.json").read_bytes())
        self.assertEqual({"keep": True}, policy["unknown"])
        journal = (self.root / "journal.md").read_text(encoding="utf-8")
        self.assertIn("turned memory off", journal)
        self.assertIn("turned memory on", journal)
        self.assertNotIn(words.strip(), journal)

    def test_no_missing_words_or_target_reaches_layer_decide(self):
        self.store()
        words = self.proposal()
        valid = dict(root=str(self.root), approved=True, proposal=PID,
                     decision="accept", words=words, target="me.md")
        with mock.patch.object(native.Host, "decide", side_effect=AssertionError("Must not call")) as call:
            for key in ("words", "target", "proposal", "decision"):
                for value in (None, 42, []):
                    request = dict(valid, **{key: value})
                    self.assertEqual("bad_request", native.handle("decide", request)["error"]["code"])
                request = dict(valid)
                del request[key]
                self.assertEqual("bad_request", native.handle("decide", request)["error"]["code"])
            call.assert_not_called()

    def test_pending_returns_exact_body_and_decision_receipts(self):
        self.store(text="Original.\r\n")
        words = self.proposal("Prefer tea.\nstatus: accepted\n")
        pending = self.good("pending")["proposals"]
        self.assertEqual(words, pending[0]["body"])
        self.assertEqual(PID, pending[0]["id"])
        result = self.decide(pending[0]["body"])
        self.assertTrue(result["ok"], result)
        self.assertEqual("accepted", result["data"]["status"])
        self.assertEqual(2, len(result["data"]["journal"]))
        self.assertEqual(b"Original.\r\nPrefer tea.\r\nstatus: accepted\r\n", (self.root / "me.md").read_bytes())
        self.assertEqual([], self.good("pending")["proposals"])
        before = self.files()
        self.assertEqual("not_pending", self.decide(words)["error"]["code"])
        self.assertEqual(before, self.files())

    def test_changed_words_or_target_refuse_without_content_in_error(self):
        self.store()
        words = self.proposal()
        self.proposal("CHANGED_CANARY\n")
        before = self.files()
        for decision in ("accept", "refuse"):
            result = self.decide(words, decision)
            self.assertEqual("words_differ", result["error"]["code"])
            self.assertNotIn("CHANGED_CANARY", json.dumps(result))
        self.assertEqual(before, self.files())
        words = self.proposal(target="topics/travel.md")
        self.assertEqual("target_differs", self.decide(words)["error"]["code"])
        self.assertFalse((self.root / "topics").exists())

    def test_display_equivalent_whitespace_is_still_stale(self):
        self.store()
        words = self.proposal("Prefer tea.\n")
        self.proposal("Prefer tea. \n")
        self.assertEqual("words_differ", self.decide(words)["error"]["code"])
        self.assertEqual(b"My own words.\n", (self.root / "me.md").read_bytes())

    def test_invalid_proposal_and_paths_do_not_mutate(self):
        self.store()
        words = self.proposal()
        before = self.files()
        for target in ("../escape.md", "/tmp/escape.md", "watches.md", "topics/../../escape.md", "me.md\n"):
            self.assertEqual("bad_request", self.decide(words, target=target)["error"]["code"])
        for proposal in ("../" + PID, "proposals/" + PID + ".md", PID + "\x00", "x"):
            self.assertEqual("bad_request", self.decide(words, proposal=proposal)["error"]["code"])
        self.assertEqual(before, self.files())
        proposal = self.root / "proposals" / (PID + ".md")
        proposal.write_bytes(proposal.read_bytes().replace(b"status: pending", b"status: pending\nstatus: accepted"))
        before = self.files()
        self.assertEqual("invalid_proposal", self.decide(words)["error"]["code"])
        self.assertEqual(before, self.files())

    def test_hidden_characters_are_never_silently_applied_or_recalled(self):
        self.bad("start", "hidden_characters", approved=True, text="Visible\u200bhidden")
        self.assertFalse(self.root.exists())
        self.store()
        words = self.proposal("Visible\u202ehidden\n")
        self.assertIn("hidden", self.good("pending")["proposals"][0])
        before = self.files()
        self.assertEqual("hidden_characters", self.decide(words)["error"]["code"])
        self.assertEqual(before, self.files())
        self.assertTrue(self.decide(words, "refuse")["ok"])
        for data in ("PERSON_CANARY\u200b", "\ufeffPERSON_CANARY"):
            self.put("me.md", data)
            before = self.files()
            result = self.bad("context", "hidden_characters")
            self.assertNotIn("PERSON_CANARY", json.dumps(result))
            self.assertEqual(before, self.files())

    def test_context_is_exact_read_only_deterministic_and_not_manufactured(self):
        text = "No template or headings required.  \r\nMy own aims: café.\r\n"
        self.store(text=text)
        watches = ("# Watches\r\nNot a watch.\r\n- First question?  \r\n  continuation\r\n"
                   "* Second question?\r\n- \r\n```text\r\n- Fenced, ignored.\r\n```\r\n"
                   "~~~\r\n* Also ignored.\r\n~~~\r\n  - Not top level.\r\n- Last question?")
        self.put("watches.md", watches)
        self.put("topics/private.md", "UNRELATED_CANARY")
        self.proposal("PROPOSAL_CANARY")
        before = self.files()
        metadata = {p: (p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in self.root.rglob("*")}
        with mock.patch.object(native.StoreFS, "lock", side_effect=AssertionError("Read must not lock")):
            first = self.good("context")
            self.assertEqual(first, self.good("context"))
        self.assertEqual(text, first["entries"][0]["text"])
        self.assertEqual(["- First question?  \r\n  continuation\r\n", "* Second question?\r\n", "- Last question?"],
                         [entry["text"] for entry in first["entries"][1:]])
        self.assertEqual(["person", "watch", "watch", "watch"], [e["kind"] for e in first["entries"]])
        self.assertNotIn("CANARY", json.dumps(first))
        self.assertEqual(before, self.files())
        self.assertEqual(metadata, {p: (p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in self.root.rglob("*")})

    def test_watch_ids_are_unique_and_stable_across_unrelated_insertions(self):
        self.store()
        self.put("watches.md", "- First.\n- Same.\n- Same.\n")
        original = self.good("context")["entries"]
        self.assertEqual(len(original), len({e["id"] for e in original}))
        self.put("watches.md", "- New.\n- First.\n- Same.\n- Same.\n")
        changed = self.good("context")["entries"]
        self.assertEqual(original[1:], changed[2:])

    def test_context_token_binds_bytes_policy_and_root_not_only_metadata(self):
        self.store({"state": "on", "spec": "0.1"})
        self.put("watches.md", "- First.\n")
        first = self.good("context")
        path = self.root / "me.md"
        old = path.stat()
        self.put("me.md", "Changed words.\n")
        os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
        second = self.good("context")
        self.assertNotEqual(first["context_token"], second["context_token"])
        self.put("watches.md", "- Next.\n")
        third = self.good("context")
        self.assertNotEqual(second["context_token"], third["context_token"])
        self.put("policy.json", '{"state":"on","spec":"0.1","note":"changed"}')
        fourth = self.good("context")
        self.assertNotEqual(third["context_token"], fourth["context_token"])
        alias = self.base / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.assertNotEqual(fourth["context_token"], self.good("context", root=str(alias))["context_token"])
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1000000000))
        touched = self.good("context")
        self.assertNotEqual(fourth["revision"], touched["revision"])
        self.assertEqual(fourth["context_token"], touched["context_token"])
        self.put("topics/unrelated.md", "irrelevant")
        self.assertEqual(touched["context_token"], self.good("context")["context_token"])
        self.assertEqual(touched["revision"], self.good("status")["revision"])

    def test_revision_tracks_proposal_metadata_without_reading_bodies(self):
        self.store()
        first = self.good("context")
        self.proposal("PROPOSAL_CANARY\n")
        original = native.StoreFS.read

        def no_proposals(fs, rel):
            self.assertFalse(rel.startswith("proposals/"))
            return original(fs, rel)

        with mock.patch.object(native.StoreFS, "read", no_proposals):
            second = self.good("context")
            status = self.good("status")
        self.assertNotEqual(first["revision"], second["revision"])
        self.assertEqual(second["revision"], status["revision"])
        self.assertEqual(first["context_token"], second["context_token"])
        self.assertNotIn("PROPOSAL_CANARY", json.dumps(second))
        self.assertTrue(self.decide("PROPOSAL_CANARY\n", "refuse")["ok"])
        self.assertNotEqual(second["revision"], self.good("status")["revision"])

    def test_write_rechecks_policy_after_acquiring_the_layer_lock(self):
        self.store()
        words = self.proposal()
        original = native.StoreFS.lock
        for policy, code in (({"state": "off"}, "memory_off"),
                             ({"state": "on", "spec": "9.0"}, "unsupported_spec")):
            self.put("policy.json", '{"state":"on","spec":"0.1"}')
            proposal_before = (self.root / "proposals" / (PID + ".md")).read_bytes()

            def change_while_waiting(fs, host, wait=None):
                self.put("policy.json", json.dumps(policy))
                return original(fs, host, wait)

            with mock.patch.object(native.StoreFS, "lock", change_while_waiting):
                self.assertEqual(code, self.decide(words)["error"]["code"])
            self.assertEqual(proposal_before, (self.root / "proposals" / (PID + ".md")).read_bytes())
            self.assertEqual(b"My own words.\n", (self.root / "me.md").read_bytes())
            self.assertFalse((self.root / "journal.md").exists())
            self.assertFalse((self.root / ".me.lock").exists())

    def test_policy_change_during_recall_suppresses_previously_read_text(self):
        self.store(text="PERSON_CANARY\n")
        original = native.BuzzHost.recall

        def turn_off(host, paths, purpose):
            self.put("policy.json", '{"state":"off"}')
            return original(host, paths, purpose)

        with mock.patch.object(native.BuzzHost, "recall", turn_off):
            data = self.good("context")
        self.assertEqual("off", data["memory"])
        self.assertEqual([], data["entries"])
        self.assertNotIn("PERSON_CANARY", json.dumps(data))

    def test_context_changed_mid_read_returns_no_excerpts(self):
        self.store()
        original = native.BuzzHost.recall

        def change(host, paths, purpose):
            result = original(host, paths, purpose)
            self.put("me.md", "NEW_CANARY\n")
            return result

        with mock.patch.object(native.BuzzHost, "recall", change):
            result = self.bad("context", "context_changed")
        self.assertNotIn("CANARY", json.dumps(result))
        self.assertNotIn("entries", result)

    def test_shared_layer_lock_is_respected_and_never_stolen(self):
        self.store()
        words = self.proposal()
        self.put(".me.lock", "somebody-elses-lock\n")
        before = self.files()
        with mock.patch.dict(os.environ, {"THOU_LOCK_WAIT": "0"}):
            self.assertEqual("locked", self.decide(words)["error"]["code"])
        self.assertEqual(before, self.files())

    def test_concurrent_decisions_use_the_existing_store_lock(self):
        self.store()
        first = self.proposal("First accepted.\n")
        other = "20261112T170302Z-abcd"
        second = self.proposal("Second accepted.\n", pid=other)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda item: self.decide(item[1], proposal=item[0]), [(PID, first), (other, second)]))
        self.assertTrue(all(result["ok"] for result in results), results)
        text = (self.root / "me.md").read_text(encoding="utf-8")
        self.assertEqual(1, text.count("First accepted."))
        self.assertEqual(1, text.count("Second accepted."))
        self.assertEqual(4, len((self.root / "journal.md").read_text(encoding="utf-8").splitlines()))
        self.assertFalse((self.root / ".me.lock").exists())

    def test_bad_roots_requests_and_operations_are_controlled(self):
        for root in (None, "", ".", "relative", "~/store", str(self.base / ".." / "store"),
                     str(self.root) + "\x00", str(self.root) + "\n", str(self.root) + "\u202e", 42, []):
            self.bad("status", "bad_root", root=root)
        path = self.base / "file-not-directory"
        path.write_text("content", encoding="utf-8")
        self.bad("status", "bad_root", root=str(path))
        for request in (None, [], "text", 42):
            self.assertEqual("bad_request", native.handle("status", request)["error"]["code"])
        self.assertEqual("bad_operation", native.handle("unknown\n", {})["error"]["code"])
        self.bad("status", "bad_request", extra="ignored? no")
        self.bad("policy", "bad_request", approved=True, state="ON")
        self.bad("start", "bad_request", approved=True)
        self.bad("start", "empty_body", approved=True, text=" \n\t")
        self.assertFalse(self.root.exists())

    def cli(self, raw, argv=None):
        output = io.StringIO()
        code = native.main(["status"] if argv is None else argv, io.BytesIO(raw), output)
        lines = output.getvalue().splitlines()
        self.assertEqual(1, len(lines))
        return code, json.loads(lines[0])

    def test_json_is_bounded_strict_one_object(self):
        for raw in (b'', b'{', b'[]', b'null', b'1', b'{} {}', b'{"x":NaN}', b'{"x":Infinity}',
                    b'{"root":"a","root":"b"}', b'{"x":{"y":1,"y":2}}', b'\xff',
                    b'[' * 2000 + b']' * 2000):
            with self.subTest(raw=raw[:30]):
                code, answer = self.cli(raw)
                self.assertEqual(1, code)
                self.assertIn(answer["error"]["code"], ("bad_json", "bad_request"))
        code, answer = self.cli(b' ' * (native.MAX_INPUT_BYTES + 1))
        self.assertEqual(1, code)
        self.assertEqual("input_too_large", answer["error"]["code"])
        for argv in ([], ["unknown"], ["status", "extra"]):
            self.assertEqual("bad_operation", self.cli(b'{}', argv)[1]["error"]["code"])
        self.assertFalse(self.root.exists())

    def test_cli_executes_from_unrelated_directory_and_stderr_has_no_contents(self):
        result = subprocess.run([sys.executable, "-B", str(NATIVE), "status"],
                                input=json.dumps({"root": str(self.root)}).encode("utf-8"),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(self.base), check=False)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(b"", result.stderr)
        self.assertEqual("absent", json.loads(result.stdout)["data"]["memory"])
        result = subprocess.run([sys.executable, "-B", str(NATIVE), "status"],
                                input=b'{"CANARY_INVALID_JSON"', stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=str(self.base), check=False)
        self.assertEqual(1, result.returncode)
        self.assertEqual(b"", result.stderr)
        self.assertNotIn(b"CANARY", result.stdout)

    def test_import_never_executes_main(self):
        output = io.StringIO()
        with mock.patch("sys.argv", [str(NATIVE), "start"]), mock.patch("sys.stdin") as stream:
            stream.buffer.read.side_effect = AssertionError("Import must not consume stdin")
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                runpy.run_path(str(NATIVE), run_name="import_only")
        self.assertEqual("", output.getvalue())
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
