"""Tests for thou_lint: every conformance fixture, plus cases built at runtime
(symlinks, BOM, invalid UTF-8) so no symlink or odd bytes live in git."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, "thou_lint.py")
FIXTURES = os.path.join(HERE, "..", "protocol", "conformance", "fixtures")

ME = "# About me\n\nA fictional person.\n"


def run_lint(store, *extra):
    proc = subprocess.run([sys.executable, LINT, store] + list(extra),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return proc.returncode, proc.stdout, proc.stderr


def lint_json(store):
    code, out, _ = run_lint(store, "--json")
    return code, json.loads(out)


def flat(findings):
    return ["%s: %s" % (f["path"], f["message"]) for f in findings]


class FixtureTests(unittest.TestCase):
    def check_fixture(self, name):
        base = os.path.join(FIXTURES, name)
        with open(os.path.join(base, "expect.json")) as handle:
            expect = json.load(handle)
        store = os.path.join(base, "store")
        code, report = lint_json(store)
        self.assertEqual(code, expect["exit"])
        self.assertEqual(run_lint(store)[0], expect["exit"])
        if "present" in expect:
            self.assertEqual(report["present"], expect["present"])
        if "policy_state" in expect:
            state = report["policy"]["state"] if report["policy"] else None
            self.assertEqual(state, expect["policy_state"])
        for bucket in ("errors", "warnings", "notes"):
            lines = flat(report[bucket])
            for wanted in expect.get(bucket + "_contain", []):
                self.assertTrue(any(wanted in line for line in lines), (wanted, lines))
            singular = bucket[:-1] + "_count"
            if singular in expect:
                self.assertEqual(len(lines), expect[singular], lines)
        for key, value in expect.get("counts", {}).items():
            self.assertEqual(report["counts"][key], value, key)


def add_fixture_tests():
    for name in sorted(os.listdir(FIXTURES)):
        if os.path.isfile(os.path.join(FIXTURES, name, "expect.json")):
            setattr(FixtureTests, "test_fixture_" + name.replace("-", "_"),
                    lambda self, name=name: self.check_fixture(name))


add_fixture_tests()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = os.path.join(self._tmp.name, "store")
        os.mkdir(self.root)
        self.put("me.md", ME)

    def put(self, rel, content, mode="w"):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode) as handle:
            handle.write(content)
        return path

    def errors(self):
        code, report = lint_json(self.root)
        return code, flat(report["errors"])

    def test_clean_store(self):
        self.assertEqual(self.errors(), (0, []))

    def test_symlink_inside_store(self):
        self.put("topics/real.md", "x\n")
        os.symlink("real.md", os.path.join(self.root, "topics", "link.md"))
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("topics/link.md" in e and "symlink" in e for e in errors), errors)

    def test_symlink_pointing_outside_is_not_followed(self):
        outside = os.path.join(self._tmp.name, "outside.md")
        with open(outside, "wb") as handle:
            handle.write(b"\xff\xfe not utf-8")
        os.symlink(outside, os.path.join(self.root, "watches.md"))
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("watches.md" in e and "symlink" in e for e in errors), errors)
        self.assertFalse(any("UTF-8" in e for e in errors), errors)

    def test_symlinked_folder_is_not_descended(self):
        elsewhere = os.path.join(self._tmp.name, "elsewhere")
        os.mkdir(elsewhere)
        with open(os.path.join(elsewhere, "bad.md"), "wb") as handle:
            handle.write(b"\xff")
        os.symlink(elsewhere, os.path.join(self.root, "topics"))
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertEqual(len(errors), 1, errors)

    def test_symlinked_root_is_allowed(self):
        link = os.path.join(self._tmp.name, "link-to-store")
        os.symlink(self.root, link)
        self.assertEqual(lint_json(link)[0], 0)

    def test_bom(self):
        self.put("topics/travel.md", b"\xef\xbb\xbf# Travel\n", mode="wb")
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("topics/travel.md" in e and "BOM" in e for e in errors), errors)

    def test_forgotten_salt_is_whole_bytes(self):
        """S10.1: the salt is 16 to 32 bytes in hex, so an odd number of characters is an error."""
        item = {"id": "20261120T153000Z-3f9a2c", "at": "2026-11-20T15:30:00Z", "method": "thou-stems-1",
                "lines": [["0123456789abcdef"]]}
        for salt, bad in (("ab" * 16, False), ("ab" * 32, False), ("ab" * 16 + "c", True), ("ab" * 15, True)):
            self.put("forgotten.json", json.dumps({"salt": salt, "items": [item]}))
            code, errors = self.errors()
            self.assertEqual(any("salt" in e for e in errors), bad, (salt, errors))
            self.assertEqual(code, 1 if bad else 0, (salt, errors))

    def test_invalid_utf8(self):
        self.put("projects/trip.md", b"caf\xe9\n", mode="wb")
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("projects/trip.md" in e and "UTF-8" in e for e in errors), errors)

    def test_unknown_top_level_entries_are_not_read(self):
        self.put("notes.md", b"\xff", mode="wb")
        self.put(".git/config", b"\xff", mode="wb")
        self.assertEqual(self.errors(), (0, []))

    def test_status_comes_only_from_front_matter(self):
        text = ("---\nstatus: refused\ntarget: me.md\nproposed-by: examplehost 1.0\n"
                "proposed-at: 2026-11-12T17:03:01Z\nbasis: you said so\n---\n\nstatus: accepted\n")
        self.put("proposals/20261112T170301Z-7f3a.md", text)
        code, report = lint_json(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"]["proposals_refused"], 1)
        self.assertEqual(report["counts"]["proposals_accepted"], 0)

    def test_front_matter_grammar_is_strict(self):
        for index, fm in enumerate(("status: pending\n  nested: yes\n", "Status: pending\n",
                                    'status: "pen\\ding"\n', "status: pending\nstatus: pending\n")):
            text = "---\n%starget: me.md\nproposed-by: h\nproposed-at: 2026-11-12T17:03:01Z\nbasis: b\n---\nbody\n" % fm
            self.put("proposals/20261112T17030%dZ-7f3a.md" % index, text)
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertEqual(len(errors), 4, errors)

    def report(self):
        return lint_json(self.root)

    def proposal(self, status="pending", proposed_at="2026-11-12T17:03:01Z", body="Prefers aisle seats.\n",
                 extra=""):
        return ("---\nstatus: %s\ntarget: topics/travel.md\nproposed-by: examplehost 1.0\n"
                "proposed-at: %s\nbasis: you said so\n%s---\n\n%s" % (status, proposed_at, extra, body))

    def test_symlinked_policy_means_off(self):
        on = os.path.join(self._tmp.name, "on.json")
        with open(on, "w") as handle:
            handle.write('{"state": "on"}\n')
        os.symlink(on, os.path.join(self.root, "policy.json"))
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(report["policy"]["state"], "off")
        self.assertTrue(any("symbolic link" in w for w in flat(report["warnings"])))

    def test_symlinked_me_means_absent(self):
        os.remove(os.path.join(self.root, "me.md"))
        real = os.path.join(self._tmp.name, "real-me.md")
        with open(real, "w") as handle:
            handle.write(ME)
        os.symlink(real, os.path.join(self.root, "me.md"))
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertFalse(report["present"])
        self.assertTrue(any("store as absent" in w for w in flat(report["warnings"])))
        self.assertIn("store as absent", run_lint(self.root)[1])

    def test_non_ascii_digits_are_rejected(self):
        arabic = "٢٠٢٦"  # 2026 in Arabic-Indic digits
        self.put("proposals/20261112T170301Z-7f3a.md", self.proposal(proposed_at=arabic + "-11-12T17:03:01Z"))
        self.put("journal.md", "- %s-11-12T17:03:01Z | me.md | added an aim | host: h | authority: person direct\n"
                 % arabic)
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("proposed-at must be RFC 3339" in e for e in errors), errors)
        self.assertTrue(any("journal.md: line 1: time" in e for e in errors), errors)

    def test_key_with_no_value(self):
        text = self.proposal().replace("basis: you said so\n", "basis:\n")
        self.put("proposals/20261112T170301Z-7f3a.md", text)
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("basis has no value" in e for e in errors), errors)

    def test_white_space_body_is_empty(self):
        self.put("proposals/20261112T170301Z-7f3a.md", self.proposal(body=" \n\t\n"))
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("body is empty" in e for e in errors), errors)

    def test_watches_are_top_level_items_outside_fences(self):
        self.put("watches.md", "- one\n  - nested, part of one\n  wrapped line\n* two\n"
                               "```\n- not a watch\n~~~\n- still code\n```\n~~~\n* not a watch either\n~~~\n- three\n")
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"]["watches"], 3)

    def test_decisions_need_journal_entries(self):
        decided = "decided-at: 2026-11-12T17:05:00Z\n"
        self.put("proposals/20261112T170301Z-7f3a.md", self.proposal(status="accepted", extra=decided))
        code, report = self.report()
        warnings = flat(report["warnings"])
        self.assertEqual(code, 0)
        self.assertTrue(any("no journal entry records this decision" in w for w in warnings), warnings)
        self.assertTrue(any("records the change this proposal made" in w for w in warnings), warnings)
        decision = ("- 2026-11-12T17:05:00Z | proposals/20261112T170301Z-7f3a.md | accepted | host: h | "
                    "authority: person direct\n")
        change = ("- 2026-11-12T17:05:00Z | topics/travel.md | added a preference | host: h | "
                  "authority: accepted proposal 20261112T170301Z-7f3a\n")
        self.put("journal.md", decision + change)
        self.assertEqual(flat(self.report()[1]["warnings"]), [])

    def test_the_decision_comes_first_and_sets_decided_at(self):
        """S8.6: a host sets decided-at with the status, then appends the decision entry, then the content entry."""
        decision = ("- 2026-11-12T17:05:00Z | proposals/20261112T170301Z-7f3a.md | accepted | host: h | "
                    "authority: person direct\n")
        change = ("- 2026-11-12T17:05:00Z | topics/travel.md | added a preference | host: h | "
                  "authority: accepted proposal 20261112T170301Z-7f3a\n")
        self.put("proposals/20261112T170301Z-7f3a.md",
                 self.proposal(status="accepted", extra="decided-at: 2026-11-12T17:05:00Z\n"))
        self.put("journal.md", change + decision)
        self.assertEqual(flat(self.report()[1]["warnings"]),
                         ["proposals/20261112T170301Z-7f3a.md: journal.md records the change this proposal made, "
                          "on line 1, before the decision, on line 2; a host appends the decision first (S8.6)"])
        self.put("journal.md", decision + change)
        self.put("proposals/20261112T170301Z-7f3a.md", self.proposal(status="accepted"))
        self.assertEqual(flat(self.report()[1]["warnings"]),
                         ["proposals/20261112T170301Z-7f3a.md: journal.md line 1 records this decision, but the "
                          "proposal has no decided-at, which a host sets with the status (S8.6)"])
        self.put("journal.md", "")
        self.assertFalse(any("decided-at" in w for w in flat(self.report()[1]["warnings"])))  # decided by hand

    def test_a_proposal_cannot_target_rules(self):
        self.put("proposals/20261112T170301Z-7f3a.md",
                 self.proposal().replace("target: topics/travel.md", "target: rules.md"))
        code, errors = self.errors()
        self.assertEqual(code, 1)
        self.assertTrue(any("target must not be rules.md" in e for e in errors), errors)

    def test_journal_names_rules_md(self):
        sys.path.insert(0, HERE)
        import thou_lint
        self.assertTrue(thou_lint.JOURNAL_PATH_RE.fullmatch("rules.md"))
        for path in ("rules.markdown", "Rules.md", "topics/rules", "rules.md.bak"):
            self.assertFalse(thou_lint.JOURNAL_PATH_RE.fullmatch(path), path)

    def test_rules_lines_typed_by_hand(self):
        self.put("rules.md", "# Standing rules\n\n"
                             "- stop:email|tools:|since 2026-11-22T20:30:00Z|\"No email.\"\n"
                             "-  stop: email\n"
                             "a note\n"
                             "- stop: sms | tools: | since 2026-11-22T20:30:00Z | \"No texts.\"\r\r\n")
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(report["counts"]["rules"], 1)
        self.assertEqual(flat(report["warnings"]),
                         ["rules.md: line 4: not a rule line, so hosts keep it and don't apply it (S11.1)",
                          "rules.md: line 6: not a rule line, so hosts keep it and don't apply it (S11.1)"])

    def test_pending_proposed_before_refusal_is_a_warning(self):
        self.put("proposals/20261112T170301Z-aaaa.md",
                 self.proposal(status="refused", extra="decided-at: 2026-11-12T18:00:00Z\n"))
        self.put("proposals/20261112T170500Z-bbbb.md", self.proposal(proposed_at="2026-11-12T17:05:00Z"))
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertTrue(any("proposed before that refusal" in w for w in flat(report["warnings"])))

    def test_lock_and_missing_final_line_break_are_notes(self):
        self.put(".me.lock", "examplehost 1.0 2026-11-12T17:03:01Z\n")
        self.put("journal.md", "- 2026-11-12T17:03:01Z | me.md | added an aim | host: h | authority: person direct")
        code, report = self.report()
        notes = flat(report["notes"])
        self.assertEqual(code, 0)
        self.assertTrue(any(n.startswith(".me.lock: the store lock exists") for n in notes), notes)
        self.assertTrue(any("does not end with a line break" in n for n in notes), notes)

    def test_badly_named_proposal_is_invalid_and_counts_as_refused(self):
        self.put("proposals/no-aisle.md", self.proposal(status="refused"))
        self.put("proposals/notes.txt", "not a proposal\n")
        self.put("proposals/20261112T180000Z-bbbb.md", self.proposal(proposed_at="2026-11-12T18:00:00Z"))
        code, report = self.report()
        self.assertEqual(code, 1)
        self.assertTrue(any("no-aisle.md: name must be" in e for e in flat(report["errors"])))
        warnings = flat(report["warnings"])
        self.assertTrue(any("same body as invalid proposal no-aisle.md" in w for w in warnings), warnings)
        self.assertTrue(any("notes.txt: ignored by hosts" in w for w in warnings), warnings)
        self.assertEqual(report["counts"]["proposals_invalid"], 1)

    def test_policy_rejects_non_standard_constants(self):
        self.put("policy.json", '{"state": "on", "x": NaN}\n')
        self.assertEqual(self.report()[1]["policy"]["state"], "off")

    def test_usage_errors_exit_2(self):
        self.assertEqual(run_lint(os.path.join(self._tmp.name, "missing"))[0], 2)
        self.assertEqual(subprocess.run([sys.executable, LINT], stderr=subprocess.PIPE).returncode, 2)


class RequirementTests(RuntimeTests):
    """Each requirement that TRACEABILITY.md checks by lint: a value that breaks it, and one that keeps it."""

    def findings(self, bucket="errors"):
        return flat(self.report()[1][bucket])

    def assert_found(self, text, bucket="errors", found=True):
        lines = self.findings(bucket)
        self.assertEqual(any(text in line for line in lines), found, (text, lines))

    def journal(self, *lines):
        self.put("journal.md", "".join("- 2026-11-12T17:03:01Z | %s\n" % line for line in lines))

    def test_policy_gone_needs_a_journal_file_that_says_so(self):
        """S5.1: a linked journal has no entry; a journal that can't be read means off."""
        entry = "- 2026-11-12T18:20:02Z | policy.json | turned memory off | host: h | authority: person direct\n"
        outside = os.path.join(self._tmp.name, "journal.md")
        with open(outside, "w") as handle:
            handle.write(entry)
        os.symlink(outside, os.path.join(self.root, "journal.md"))
        self.assertEqual(self.report()[1]["policy"]["state"], "on")
        os.remove(os.path.join(self.root, "journal.md"))
        path = self.put("journal.md", entry)
        self.assertEqual(self.report()[1]["policy"]["state"], "off")
        self.put("journal.md", "- 2026-11-12T18:20:02Z | me.md | added an aim | host: h | authority: person direct\n")
        self.assertEqual(self.report()[1]["policy"]["state"], "on")
        if hasattr(os, "geteuid") and os.geteuid() != 0:  # root reads any file
            os.chmod(path, 0)
            self.addCleanup(os.chmod, path, 0o600)
            self.assertEqual(self.report()[1]["policy"]["state"], "off")

    def test_policy_off_in_every_other_case(self):
        """S5.2: not an object, no state, or a member twice at any depth."""
        for text, reason in (('[{"state": "on"}]', "not a JSON object"), ('"on"', "not a JSON object"),
                             ("{}", "no state"), ('{"spec": "0.2"}', "no state"),
                             ('{"state": "on", "x": {"a": 1, "a": 2}}', 'member "a" more than once'),
                             ('{"state": "on", "x": [{"b": 1, "b": 1}]}', 'member "b" more than once')):
            self.put("policy.json", text)
            policy = self.report()[1]["policy"]
            self.assertEqual(policy["state"], "off", text)
            self.assertIn(reason, policy["reason"], text)
        self.put("policy.json", '{"state": "on", "x": {"a": 1, "b": {"a": 2}}}')
        self.assertEqual(self.report()[1]["policy"]["state"], "on")

    def test_a_missing_spec_is_a_warning(self):
        """S5.4: a missing spec means 0.1, which v0.2 hosts must not write to until upgraded. Off by choice is a note."""
        self.put("policy.json", '{"state": "on"}')
        report = self.report()[1]
        self.assertIs(report["policy"]["writable"], False)
        self.assert_found("no spec: hosts read the store as version 0.1", "warnings")
        self.put("policy.json", '{"state": "on", "spec": "0.2"}')
        self.assertEqual(self.findings("warnings"), [])
        self.assertEqual(self.findings("notes"), [])
        self.put("policy.json", '{"state": "off", "spec": "0.2"}')
        self.assert_found("policy.json: memory is off by the person's choice", "notes")

    def test_a_file_that_goes_is_reported(self):
        """A file that is gone when lint looks, as when a host removes it meanwhile, is an error, not a crash."""
        sys.path.insert(0, HERE)
        import thou_lint
        report = thou_lint.Report()
        self.assertIsNone(thou_lint.read_text(report, self.root, "topics/gone.md"))
        self.assertEqual(flat(report.errors), ["topics/gone.md: cannot stat: No such file or directory"])

    def test_journal_entry_fields(self):
        """S7.1 and S7.2: each field in its form; no '|' inside a field."""
        good = "me.md | added an aim | host: h | authority: person direct"
        self.journal(good, "proposals/20261112T170301Z-7f3a.md | accepted | host: h 1.0 (a) | authority: person direct",
                     "- | moved the store | host: h | authority: external edit",
                     "topics/travel.md | added a line | host: h | authority: accepted proposal 20261112T170301Z-7f3a")
        self.assertEqual(self.errors(), (0, []))
        for line, problem in (("me.md | added an aim | host: h | authority: the agent", "authority must be"),
                              ("me.md | added an aim | host: h | authority: accepted proposal 7f3a", "authority must be"),
                              ("me.md | added an aim | host:   | authority: person direct", "host field"),
                              ("me.md |    | host: h | authority: person direct", "change is empty"),
                              ("notes.md | added an aim | host: h | authority: person direct", "path must be"),
                              ("topics/Travel.md | added an aim | host: h | authority: person direct", "path must be"),
                              ("me.md | added a|aim | host: h | authority: person direct", "contains '|'"),
                              ("me.md | added an aim | host: h|1 | authority: person direct", "contains '|'")):
            self.journal(good, line)
            code, errors = self.errors()
            self.assertEqual(code, 1, line)
            self.assertEqual(len(errors), 1, (line, errors))
            self.assertTrue(errors[0].startswith("journal.md: line 2: "), errors)
            self.assertIn(problem, errors[0])

    def test_names_in_topics_and_projects(self):
        """S2.1: lowercase, at most 64 characters before .md; the spec's own Travel.md is ignored."""
        self.put("topics/" + "a" * 64 + ".md", "x\n")
        self.put("projects/trip-2026_v2.md", "x\n")
        self.assertEqual(self.findings("warnings"), [])
        for name in ("topics/" + "a" * 65 + ".md", "topics/Travel.md", "projects/trip plan.md", "topics/-a.md"):
            path = self.put(name, "x\n")
            self.assert_found(name + ": ignored by hosts", "warnings")
            os.remove(path)

    def test_proposal_ids(self):
        """S6.1: a valid UTC time, then 4 to 47 lowercase letters and digits."""
        self.put("proposals/20261112T170301Z-" + "a" * 47 + ".md", self.proposal())
        self.put("proposals/20261112T170302Z-7f3a.md", self.proposal())
        self.assertEqual(self.errors(), (0, []))
        for name, problem in (("20261112T170303Z-" + "a" * 48, "name must be"), ("20261112T170303Z-7f3", "name must be"),
                              ("20261112T170303Z-7F3A", "name must be"), ("20261332T170303Z-7f3a", "filename id does not start with a valid UTC time"),
                              ("20261112T250303Z-7f3a", "filename id does not start with a valid UTC time")):
            path = self.put("proposals/%s.md" % name, self.proposal())
            self.assert_found("proposals/%s.md: %s" % (name, problem))
            os.remove(path)

    def test_proposal_fields(self):
        """S6.4: required keys with values, a known status, a store target, RFC 3339 times, a known words-from."""
        name = "proposals/20261112T170301Z-7f3a.md"
        self.put(name, self.proposal(extra="words-from: pasted\n"))
        self.assertEqual((self.findings(), self.findings("warnings")), ([], []))
        for old, new, problem in (("basis: you said so", 'basis: ""', "required key is empty: basis"),
                                  ("status: pending", "status: maybe", "status must be one of"),
                                  ("target: topics/travel.md", "target: notes.md", "target must be me.md"),
                                  ("target: topics/travel.md", "target: topics/Travel.md", "target must be me.md"),
                                  ("proposed-at: 2026-11-12T17:03:01Z", "proposed-at: 2026-11-12 17:03:01",
                                   "proposed-at must be RFC 3339"),
                                  ("basis: you said so", "basis: you said so\ndecided-at: yesterday",
                                   "decided-at must be RFC 3339")):
            self.put(name, self.proposal().replace(old, new))
            self.assert_found(name + ": " + problem)
        self.put(name, self.proposal(extra="words-from: me\n"))
        self.assertEqual(self.findings(), [])
        self.assert_found("words-from must be person, pasted or agent", "warnings")

    def test_refusal_bodies_compare_in_nfc(self):
        """S6.11: the comparison normalizes Unicode, so the same words in another form are the same body."""
        self.put("proposals/20261112T170301Z-aaaa.md",
                 self.proposal(status="refused", body="Café at noon.\n", extra="decided-at: 2026-11-12T17:04:00Z\n"))
        self.put("proposals/20261112T170500Z-bbbb.md",
                 self.proposal(proposed_at="2026-11-12T17:05:00Z", body="Café  at noon.\n"))
        self.assert_found("proposes again the body of refused proposal 20261112T170301Z-aaaa.md")

    def test_an_invalid_proposal_is_its_whole_file(self):
        """S6.14: with no front matter, the whole file is the body that counts as refused."""
        self.put("proposals/20261112T170301Z-aaaa.md", "Prefers aisle seats.\n")
        self.put("proposals/20261112T170500Z-bbbb.md", self.proposal(proposed_at="2026-11-12T17:05:00Z"))
        self.assert_found("same body as invalid proposal 20261112T170301Z-aaaa.md", "warnings")

    def forgotten(self, **item):
        entry = {"id": "20261120T153000Z-3f9a2c", "at": "2026-11-20T15:30:00Z", "method": "thou-stems-1",
                 "lines": [["0123456789abcdef"]]}
        entry.update(item)
        self.put("forgotten.json", json.dumps({"salt": "ab" * 16, "items": [entry]}))

    def test_forgotten_names_hold_no_words(self):
        """S10.1: id and method are strings, and names: a sentence in either is text about the person."""
        self.forgotten(id="x", method="m.2_b")
        self.assertEqual((self.findings(), self.findings("warnings")), ([], []))
        for item in ({"id": 5}, {"method": ""}, {"id": None}):
            self.forgotten(**item)
            self.assert_found("id and method must be strings")
        for item in ({"id": "I am vegetarian and live at 12 Elm Street"}, {"method": "vegetarian words"},
                     {"id": "a" * 65}, {"method": "-x"}):
            self.forgotten(**item)
            self.assertEqual(self.findings(), [], item)
            self.assert_found("id and method should be short names", "warnings")

    def test_forgotten_shape(self):
        """S10.1 and S10.6: an object with only salt and items; each item with only id, at, method and lines."""
        salt = '"%s"' % ("ab" * 16)
        item = '{"id": "a", "at": "2026-11-20T15:30:00Z", "method": "m", "lines": [["%s"]]%s}'
        for text, problem in (('{"salt": %s, "items": [' % salt, "not valid JSON"),
                              ('[]', "an object with only salt and items"),
                              ('{"salt": %s, "items": [], "note": "x"}' % salt, "an object with only salt and items"),
                              ('{"salt": %s, "items": {}}' % salt, "items must be a list"),
                              ('{"salt": %s, "items": [%s]}' % (salt, item % ("0" * 16, ', "words": "x"')),
                               "item 1 must have only id, at, method and lines"),
                              ('{"salt": %s, "items": [%s]}' % (salt, item.replace("15:30:00Z", "15:30Z") % ("0" * 16, "")),
                               "item 1: at must be RFC 3339")):
            self.put("forgotten.json", text)
            self.assert_found(problem)
        self.put("forgotten.json", '{"salt": %s, "items": [%s]}' % (salt, item % ("0" * 16, "")))
        self.assertEqual(self.errors(), (0, []))
        os.remove(os.path.join(self.root, "forgotten.json"))
        os.symlink(os.path.join(self._tmp.name, "elsewhere.json"), os.path.join(self.root, "forgotten.json"))
        self.assert_found("forgotten.json: forgotten.json is a symbolic link", "warnings")

    def test_files_and_folders_that_cant_be_read(self):
        """S2.1: a folder that is a file, an entry that is a folder, and files lint can't open are reported."""
        self.put("projects", "not a folder\n")
        os.makedirs(os.path.join(self.root, "topics", "travel.md"))
        self.assert_found("projects: expected a directory")
        self.assert_found("topics/travel.md: ignored by hosts: not a regular file", "warnings")
        os.remove(os.path.join(self.root, "me.md"))
        os.mkdir(os.path.join(self.root, "me.md"))
        self.assert_found("me.md: not a regular file")
        if not hasattr(os, "geteuid") or os.geteuid() == 0:  # root reads any file
            return
        os.rmdir(os.path.join(self.root, "me.md"))
        self.put("me.md", ME)
        os.chmod(self.put("watches.md", "- one\n"), 0)
        self.assert_found("watches.md: cannot read")
        os.rmdir(os.path.join(self.root, "topics", "travel.md"))
        self.put("topics/food.md", "x\n")
        os.chmod(os.path.join(self.root, "topics"), 0o600)  # names can be listed, not looked up
        self.addCleanup(os.chmod, os.path.join(self.root, "topics"), 0o700)
        self.assert_found("topics/food.md: cannot stat")

    def test_forgotten_hashes_are_hex_of_16_to_64(self):
        """S10.1: every line is a list of hashes."""
        for line, bad in ((["0" * 16], False), (["f" * 64, "1" * 20], False), (["0" * 15], True), (["0" * 65], True),
                          (["0123456789ABCDEF"], True), ([], True), (["0" * 16, 7], True)):
            self.forgotten(lines=[line])
            self.assertEqual(any("lines must be lists of hashes" in e for e in self.findings()), bad, line)

    def test_forgotten_keeps_at_most_500(self):
        """S10.5: a host drops the oldest item past 500."""
        item = {"id": "a", "at": "2026-11-20T15:30:00Z", "method": "thou-stems-1", "lines": [["0" * 16]]}
        for count, warned in ((500, False), (501, True)):
            self.put("forgotten.json", json.dumps({"salt": "ab" * 16, "items": [item] * count}))
            self.assert_found("items: a host keeps at most 500", "warnings", found=warned)

    def test_rule_values_in_form(self):
        """S11.1: what is named, the words are at most 300 characters and hold no '"'."""
        line = '- stop: email | tools: | since 2026-11-22T20:30:00Z | "%s"\n'
        self.put("rules.md", line % ("x" * 300))
        self.assertEqual(self.findings("warnings"), [])
        for text, problem in ((line % ("x" * 301), "the words are over 300 characters"),
                              (line % 'Say "no" to email.', "the words hold a"),
                              ('- stop:  | tools: send_email | since 2026-11-22T20:30:00Z | "No email."\n',
                               "the rule doesn't say what it is about")):
            self.put("rules.md", text)
            self.assert_found("rules.md: line 1: " + problem, "warnings")

    def test_the_journal_never_copies_the_content(self):
        """S7.1 and HOST.md H4.2: an entry describes the change, never the content, here or in rules.md."""
        self.put("me.md", ME + "## On email\n\n- I am vegetarian and live at 12 Elm Street.\n")  # two words are too few
        self.put("rules.md", '- stop: email | tools: send_email | since 2026-11-22T20:30:00Z | "Stop using email '
                             'for me."\n')
        self.put("topics/food.md", "## Lunch\n\nNo onions on anything.\n")
        self.journal("me.md | added a preference | host: h | authority: person direct",
                     "rules.md | added a standing rule on email | host: h | authority: person direct",
                     "topics/food.md | created the file | host: h | authority: person direct")
        self.assertEqual(self.findings("warnings"), [])
        for change in ("added I am vegetarian and live at 12 Elm Street", 'added a standing rule: "Stop using email '
                       'for me."', "added: no onions on anything", "added a fictional person",
                       'moved "No onions on anything" to the top'):
            self.journal("me.md | %s | host: h | authority: person direct" % change)
            self.assertEqual(self.findings("warnings"),
                             ["journal.md: line 1: the change holds a whole line of the store's content; an entry "
                              "describes the change and never copies the content (S7.1)"], change)
        for change in ("added a line tomorrow", "added two words: no onions", "a fictional"):  # whole words, whole lines
            self.put("topics/notes.md", "- added a line to\n")
            self.journal("me.md | %s | host: h | authority: person direct" % change)
            self.assertEqual(self.findings("warnings"), [], change)


if __name__ == "__main__":
    unittest.main()
