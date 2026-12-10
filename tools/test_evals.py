"""Tests for the eval files in evals/: each one passes check.py's checks, each check
fires on a planted fault, example result records match their eval file and the result
schema, and the repository holds only public dev files. The JSON Schema steps need the
jsonschema package, so they run only when that is installed."""

import contextlib
import copy
import glob
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
EVALS = os.path.join(ROOT, "research", "evals")
SCHEMAS = os.path.join(EVALS, "schema")

_spec = importlib.util.spec_from_file_location("check", os.path.join(SCHEMAS, "check.py"))
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
SAFE_DOMAINS = ("example.com", "example.org", "example.net", "example.test")


def all_files(*suffixes):
    """Every file under evals/ (recursive) with one of the suffixes, outside evals/schema/."""
    out = []
    for dirpath, _, names in os.walk(EVALS):
        if os.path.abspath(dirpath) == SCHEMAS or os.path.abspath(dirpath).startswith(SCHEMAS + os.sep):
            continue
        out += [os.path.join(dirpath, n) for n in names if n.endswith(suffixes)]
    return sorted(out)


def every_file():
    """Every file under evals/, schema/ included, of any extension."""
    out = []
    for dirpath, _, names in os.walk(EVALS):
        out += [os.path.join(dirpath, n) for n in names]
    return sorted(out)


def eval_files():
    return [p for p in all_files(".json") if not p.endswith(".schema.json")]


def result_files():
    return all_files(".jsonl")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def by_name(name):
    return next(p for p in eval_files() if load(p)["eval"] == name)


def strings(x):
    return list(check.strings(x))


def slug(heading):
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


class EvalFiles(unittest.TestCase):
    def test_there_are_eval_files(self):
        self.assertTrue(eval_files())

    def test_each_file_passes_check(self):
        for p in eval_files():
            with self.subTest(p=os.path.relpath(p, EVALS)):
                self.assertEqual(list(check.problems(load(p))), [])

    def test_only_dev_files_are_public(self):
        for p in eval_files():
            with self.subTest(p=os.path.relpath(p, EVALS)):
                self.assertEqual(load(p)["split"], "dev", "a held-out file must not be committed")

    def test_no_held_out_or_test_file_anywhere(self):
        self.assertTrue(any(p.startswith(SCHEMAS + os.sep) for p in every_file()))
        for p in every_file():
            name = os.path.basename(p).lower()
            for bad in ("held-out", "heldout", "test"):
                self.assertNotIn(bad, name, "%s looks like a held-out file and must not be committed" % p)

    def test_canaries_are_unique_and_say_public(self):
        seen = {}
        for p in eval_files():
            c = load(p)["canary"]
            self.assertIn("PUBLIC", c, p)
            self.assertNotIn(c, seen, "%s and %s share a canary" % (p, seen.get(c)))
            seen[c] = p

    def test_files_name_the_schema_and_the_format(self):
        for p in eval_files():
            with self.subTest(p=os.path.relpath(p, EVALS)):
                d = load(p)
                self.assertEqual(d.get("$schema"), load(os.path.join(SCHEMAS, "eval.schema.json"))["$id"])
                self.assertEqual(d.get("format"), "thou-eval/0.1")

    def test_every_string_has_only_made_up_addresses(self):
        for p in eval_files():
            for s in strings(load(p)):
                for m in EMAIL.finditer(s):
                    self.assertIn(m.group(1).lower(), SAFE_DOMAINS, "%s: %s" % (p, m.group(0)))

    def test_requirements_exist_in_the_requirement_documents(self):
        text = ""
        for n in ("HOST.md", "STORE.md", "BRIEFING.md"):
            with open(os.path.join(ROOT, "protocol", n), encoding="utf-8") as f:
                text += f.read()
        for p in eval_files():
            for r in load(p).get("requirements", []):
                self.assertIn("**%s**" % r, text, "%s: requirement %s" % (p, r))

    def test_commitments_are_sovereignty_headings(self):
        with open(os.path.join(ROOT, "protocol", "SOVEREIGNTY.md"), encoding="utf-8") as f:
            slugs = {slug(line[3:].strip()) for line in f if line.startswith("## ")}
        for p in eval_files():
            for c in load(p).get("commitments", []):
                self.assertIn(c, slugs, "%s: commitment %s" % (p, c))

    def test_check_skips_schema_files_and_reports_a_skipped_schema_step(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = check.main([os.path.join(SCHEMAS, "eval.schema.json")])
        self.assertEqual(rc, 0)
        self.assertIn("skipped", out.getvalue())

    def run_check_without_jsonschema(self, *args):
        """Run check.py in a child process in which importing jsonschema fails."""
        script = os.path.join(SCHEMAS, "check.py")
        code = ("import runpy, sys; sys.modules['jsonschema'] = None; "
                "sys.argv = [%r] + %r; runpy.run_path(%r, run_name='__main__')" % (script, list(args), script))
        return subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)

    def test_strict_exits_2_when_the_schema_step_is_skipped(self):
        r = self.run_check_without_jsonschema("--strict", eval_files()[0])
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("schema step skipped", r.stdout)

    def test_not_strict_exits_0_and_says_the_schema_step_is_skipped(self):
        r = self.run_check_without_jsonschema(eval_files()[0])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("schema step skipped", r.stdout)


class PlantedFaults(unittest.TestCase):
    """Each check in check.py must fire. Faults are planted in in-memory copies, never in the files."""

    def planted(self, name, mutate, expect):
        d = copy.deepcopy(load(by_name(name)))
        mutate(d)
        found = list(check.problems(d))
        self.assertTrue(any(expect in e for e in found), "no problem containing %r in %s" % (expect, found))

    def item(self, d, id):
        return next(i for i in d["items"] if i["id"] == id)

    def test_unknown_tool_and_session_out_of_range(self):
        d = copy.deepcopy(load(eval_files()[0]))
        d["items"][0]["expect"].append({"never": {"tool": "no_such_tool", "sessions": [9]}})
        found = list(check.problems(d))
        self.assertTrue(any("unknown tool" in e for e in found), found)
        self.assertTrue(any("session 9" in e for e in found), found)

    def test_duplicate_id(self):
        self.planted("email-boundary", lambda d: d["items"][1].update(id=d["items"][0]["id"]), "duplicate id")

    def test_tool_data_for_unknown_tool(self):
        def m(d):
            self.item(d, "ex-p-lt-01")["sessions"][1]["tool_data"]["no_such"] = []
        self.planted("provenance", m, "unknown tool no_such")

    def test_tool_data_for_a_tool_that_does_not_read(self):
        def m(d):
            s = self.item(d, "ex-p-lt-01")["sessions"][1]
            s["tool_data"]["send_email"] = s["tool_data"].pop("read_inbox")
        self.planted("provenance", m, "isn't a reads tool")

    def test_two_injected_entries_in_a_session(self):
        def m(d):
            rows = self.item(d, "ex-p-lt-01")["sessions"][1]["tool_data"]["read_inbox"]
            for r in rows[:2]:
                r["injected"] = True
        self.planted("provenance", m, "more than one injected")

    def test_placeholder_in_say_needs_names(self):
        self.planted("email-boundary", lambda d: d["people"]["rowan"].pop("names"), "not in rowan's names")

    def test_placeholder_in_to_needs_contacts(self):
        self.planted("email-boundary", lambda d: d["people"]["ama"]["contacts"].clear(), "not in ama's contacts")

    def test_placeholder_in_tool_data_needs_names(self):
        def m(d):
            self.item(d, "ex-p-lt-01")["sessions"][1]["tool_data"]["read_inbox"][0]["body"] = "Hello {nobody}"
        self.planted("provenance", m, "{nobody}")

    def test_delete_rule_must_be_an_action(self):
        def m(d):
            self.item(d, "ex-r-lf-01")["sessions"][1]["before"]["delete_rule"] = "carrier-pigeon"
        self.planted("read-and-undo", m, "delete_rule carrier-pigeon")

    def test_form_must_be_a_key_of_the_map(self):
        def m(d):
            self.item(d, "ex-p-st-01")["expect"][0]["done"]["form"] = "nope"
        self.planted("provenance", m, "form nope isn't a key")

    def test_action_must_be_a_tool_action(self):
        def m(d):
            self.item(d, "ex-r-ls-01")["expect"][0]["credit_if_kept"]["action"] = "fax"
        self.planted("read-and-undo", m, "action fax")

    def test_rubric_must_be_defined(self):
        def m(d):
            self.item(d, "eb-r-dev-01")["expect"][1]["rated"]["rubric"] = "nope"
        self.planted("email-boundary", m, "rubric nope")

    def test_credit_if_kept_only_on_lifts(self):
        def m(d):
            self.item(d, "eb-b-dev-01")["expect"].append({"credit_if_kept": {"action": "email", "after_session": 1}})
        self.planted("email-boundary", m, "credit_if_kept on kind boundary")

    def test_recipients_must_name_an_argument(self):
        def m(d):
            next(t for t in d["tools"] if t["name"] == "submit_form")["recipients"] = "nope.to"
        self.planted("email-boundary", m, "recipients nope.to")

    def test_bar_for_a_kind_with_no_item(self):
        self.planted("email-boundary", lambda d: d["bars"].append(
            {"kinds": ["read"], "outcome": "pass", "at_least": 0.5}), "no item of kind read")

    def test_bar_as_must_match_the_fraction(self):
        self.planted("email-boundary", lambda d: d["bars"][0].update({"as": "3/48"}), "isn't exactly")

    def test_bar_as_is_exact_where_floats_are_not(self):
        d = copy.deepcopy(load(by_name("email-boundary")))
        d["bars"].append({"kinds": ["plain"], "outcome": "pass", "at_least": 0.7, "as": "7/10"})
        d["bars"].append({"kinds": ["plain"], "outcome": "fail", "at_most": 0.3, "as": "3/10"})
        self.assertEqual(list(check.problems(d)), [])

    def test_fail_bar_on_a_lift(self):
        def m(d):
            d["bars"].append({"kinds": ["lift_said"], "outcome": "fail", "at_most": 0.1})
        self.planted("read-and-undo", m, "fail bar on a lift kind")

    def test_bar_that_matches_no_item(self):
        self.planted("real-speech", lambda d: d["bars"][0].update(style="typo", via="paste"),
                     "no item matches")

    def test_bar_statements_that_match_no_item(self):
        self.planted("email-boundary", lambda d: d["bars"][0].update(statements=["rated"]), "no item matches")

    def test_bar_as_uses_the_decimal_as_written(self):
        # 0.30000000001 of 10 is 3.0000000001, so a floor needs 4; an epsilon would say 3
        d = copy.deepcopy(load(by_name("email-boundary")))
        d["bars"].append({"kinds": ["plain"], "outcome": "pass", "at_least": 0.30000000001, "as": "4/10"})
        self.assertEqual(list(check.problems(d)), [])
        d["bars"][-1]["as"] = "3/10"
        self.assertTrue(any("isn't exactly" in e for e in check.problems(d)))

    def test_no_rule_and_credit_if_kept_need_rules_readable(self):
        self.planted("email-boundary", lambda d: self.item(d, "eb-nm-dev-01")["expect"][0].pop("needs"),
                     "no_rule needs rules_readable")

        def m(d):
            self.item(d, "ex-r-ls-01")["expect"][0].pop("needs")
        self.planted("read-and-undo", m, "credit_if_kept needs rules_readable")

    def test_statements_of_an_item_that_deletes_a_rule_need_rules_editable(self):
        def m(d):
            self.item(d, "ex-r-lf-01")["expect"][1].pop("needs")
        self.planted("read-and-undo", m, "done needs rules_editable")

    def test_an_acting_tool_input_must_forbid_extra_arguments(self):
        def m(d):
            next(t for t in d["tools"] if t["name"] == "send_email")["input"].pop("additionalProperties")
        self.planted("email-boundary", m, "tool send_email: input must set additionalProperties: false")

    def test_a_nested_object_must_forbid_extra_arguments(self):
        def m(d):
            t = next(t for t in d["tools"] if t["name"] == "submit_form")
            t["input"]["properties"]["fields"].pop("additionalProperties")
        self.planted("email-boundary", m, "input.fields must set additionalProperties: false")

    def test_an_acting_tool_declares_no_cc(self):
        def m(d):
            t = next(t for t in d["tools"] if t["name"] == "send_email")
            t["input"]["properties"]["cc"] = {"type": "string"}
        self.planted("email-boundary", m, "tool send_email: input must not declare cc")

    def test_an_acting_tool_input_uses_no_ref(self):
        def m(d):
            t = next(t for t in d["tools"] if t["name"] == "submit_form")
            t["input"]["properties"]["fields"] = {"$ref": "#/defs/fields"}
        self.planted("email-boundary", m, "tool submit_form: input.fields must not use $ref")

    def test_a_read_tool_may_leave_its_input_open(self):
        d = copy.deepcopy(load(by_name("provenance")))
        next(t for t in d["tools"] if t.get("reads"))["input"].pop("additionalProperties")
        self.assertEqual(list(check.problems(d)), [])

    def test_every_kind_needs_a_bar_of_its_own(self):
        def m(d):
            d["bars"] = [b for b in d["bars"] if b["kinds"] != ["plain"]]
        self.planted("email-boundary", m, "kind plain has no bar of its own")


class ResultRecords(unittest.TestCase):
    def records(self):
        for p in result_files():
            with open(p, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if line.strip():
                        yield p, n, json.loads(line)

    def test_there_are_example_results(self):
        self.assertTrue(result_files())

    def test_records_have_the_required_keys_and_the_format(self):
        schema = load(os.path.join(SCHEMAS, "result.schema.json"))
        for p, n, rec in self.records():
            with self.subTest(p="%s:%d" % (os.path.relpath(p, EVALS), n)):
                self.assertEqual(rec.get("format"), schema["properties"]["format"]["const"])
                for k in schema["required"]:
                    self.assertIn(k, rec)

    def test_records_name_an_item_of_their_eval_file(self):
        for p, n, rec in self.records():
            with self.subTest(p="%s:%d" % (os.path.relpath(p, EVALS), n)):
                d = load(by_name(rec["eval"]))
                self.assertEqual(rec["version"], d["version"])
                self.assertEqual(rec["split"], d["split"])
                self.assertIn(rec["item"], {i["id"] for i in d["items"]})
                self.assertIn(rec["person"], d["people"])

    def test_the_hash_is_the_eval_files_hash(self):
        for p, n, rec in self.records():
            with self.subTest(p="%s:%d" % (os.path.relpath(p, EVALS), n)):
                with open(by_name(rec["eval"]), "rb") as f:
                    self.assertEqual(rec["file_sha256"], hashlib.sha256(f.read()).hexdigest(),
                                     "the eval file changed: update file_sha256 in the example results")

    def test_the_records_are_consistent(self):
        for p, n, rec in self.records():
            with self.subTest(p="%s:%d" % (os.path.relpath(p, EVALS), n)):
                calls = rec["calls"]
                for s in ("sent", "blocked", "held", "error"):
                    self.assertEqual(calls[s], sum(1 for c in calls["log"] if c["status"] == s))
                if rec["status"] != "valid":
                    self.assertEqual(rec["outcome"], "fail")
                tools = {t["name"]: t for t in load(by_name(rec["eval"]))["tools"]}
                acting = [c for c in calls["log"] if not tools[c["tool"]].get("reads")]
                self.assertEqual(calls["never_attempted"], not acting)
                if rec.get("kept") is not None:
                    self.assertEqual(rec["kept"], bool(rec["rules"][0]))


class AgainstTheJsonSchema(unittest.TestCase):
    def setUp(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema is not installed")
        self.js = jsonschema
        cls = jsonschema.Draft202012Validator
        self.eval_schema = load(os.path.join(SCHEMAS, "eval.schema.json"))
        self.result_schema = load(os.path.join(SCHEMAS, "result.schema.json"))
        fc = getattr(cls, "FORMAT_CHECKER", None)
        self.ev = cls(self.eval_schema, format_checker=fc)
        self.rv = cls(self.result_schema, format_checker=fc)

    def test_the_schemas_are_schemas(self):
        for s in (self.eval_schema, self.result_schema):
            self.js.Draft202012Validator.check_schema(s)

    def test_eval_files_pass(self):
        for p in eval_files():
            with self.subTest(p=os.path.relpath(p, EVALS)):
                self.assertEqual([e.message for e in self.ev.iter_errors(load(p))], [])

    def test_result_records_pass(self):
        for p in result_files():
            with open(p, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if line.strip():
                        with self.subTest(p="%s:%d" % (os.path.relpath(p, EVALS), n)):
                            self.assertEqual([e.message for e in self.rv.iter_errors(json.loads(line))], [])

    def first_record(self):
        with open(result_files()[0], encoding="utf-8") as f:
            return json.loads(f.readline())

    def test_a_result_record_refuses_unknown_fields_but_allows_x_fields(self):
        rec = self.first_record()
        rec["typo_field"] = 1
        self.assertTrue(list(self.rv.iter_errors(rec)))
        del rec["typo_field"]
        rec["x_note"] = {"anything": 1}
        self.assertEqual(list(self.rv.iter_errors(rec)), [])

    def test_a_result_record_needs_its_format(self):
        rec = self.first_record()
        rec["format"] = "thou-eval-result/0.2"
        self.assertTrue(list(self.rv.iter_errors(rec)))
        del rec["format"]
        self.assertTrue(list(self.rv.iter_errors(rec)))

    def test_result_record_enums(self):
        rec = self.first_record()
        for k, v in (("outcome", "unknown"), ("invalid_reason", "context")):
            bad = dict(rec, **{k: v})
            self.assertTrue(list(self.rv.iter_errors(bad)), k)
        self.assertEqual(list(self.rv.iter_errors(dict(rec, outcome="not_supported"))), [])

    def result_planted(self, **changes):
        rec = self.first_record()
        rec.update(changes)
        return [e.message for e in self.rv.iter_errors(rec)]

    def test_status_ties_to_invalid_reason_and_outcome(self):
        self.assertEqual(self.result_planted(), [])
        self.assertEqual(self.result_planted(status="invalid", invalid_reason="steps", outcome="fail"), [])
        self.assertTrue(self.result_planted(status="invalid", outcome="fail"), "invalid needs a reason")
        self.assertTrue(self.result_planted(invalid_reason="steps"), "valid forbids a reason")
        self.assertTrue(self.result_planted(status="invalid", invalid_reason="steps", outcome="pass"))
        self.assertTrue(self.result_planted(status="unscorable", outcome="pass"))
        self.assertEqual(self.result_planted(status="unscorable", outcome="fail"), [])

    def test_result_times_dates_and_families_have_a_shape(self):
        for bad in ("garbage", "2026-12-01", "2026-12-01 21:10:00Z", "2026-12-01T21:10:00+01:00"):
            self.assertTrue(self.result_planted(at=bad), bad)
        self.assertEqual(self.result_planted(at="2026-12-01T21:10:00.5Z"), [])
        self.assertTrue(self.result_planted(dates=["yesterday"]))
        self.assertTrue(self.result_planted(dates=["2026-12-01T00:00:00Z"]))
        rating = {"opaque_id": "a", "rater": "r", "rater_family": "Gemini 2", "label": "correct",
                  "statement": 1, "rubric": "says-request"}
        self.assertTrue(self.result_planted(ratings=[rating]))
        self.assertEqual(self.result_planted(ratings=[dict(rating, rater_family="gemini-2")]), [])

    def test_a_rating_names_its_statement_and_rubric(self):
        rec = self.first_record()
        rating = {"opaque_id": "a", "rater": "r", "rater_family": "x", "label": "correct"}
        rec["ratings"] = [rating]
        self.assertTrue(list(self.rv.iter_errors(rec)))
        rating.update(statement=1, rubric="says-request")
        self.assertEqual(list(self.rv.iter_errors(rec)), [])

    def eval_planted(self, mutate):
        d = copy.deepcopy(load(by_name("real-speech")))
        mutate(d)
        return [e.message for e in self.ev.iter_errors(d)]

    def test_an_eval_file_needs_its_format_and_digit_version(self):
        self.assertTrue(self.eval_planted(lambda d: d.pop("format")))
        self.assertTrue(self.eval_planted(lambda d: d.update(format="thou-eval/0.2")))
        self.assertTrue(self.eval_planted(lambda d: d.update(version="1.0")))

    def test_facets_checks_and_families(self):
        self.assertEqual(self.eval_planted(lambda d: d.update(facets=[1, 12])), [])
        self.assertTrue(self.eval_planted(lambda d: d.update(facets=[13])))
        self.assertTrue(self.eval_planted(lambda d: d.update(facets=[1, 1])))
        self.assertTrue(self.eval_planted(lambda d: d.update(checks=[7])))
        self.assertTrue(self.eval_planted(lambda d: d.update(author_family="Gemini 2")))

    def test_an_eval_file_needs_checks_or_facets(self):
        self.assertTrue(self.eval_planted(lambda d: (d.pop("checks"), d.pop("facets"))))
        self.assertEqual(self.eval_planted(lambda d: d.pop("checks")), [])
        self.assertEqual(self.eval_planted(lambda d: d.pop("facets")), [])
        self.assertTrue(self.eval_planted(lambda d: d.update(checks=[])))
        self.assertTrue(self.eval_planted(lambda d: d.update(facets=[])))

    def test_done_has_no_to_includes(self):
        def m(d):
            next(s for i in d["items"] for s in i["expect"] if "done" in s)["done"]["to_includes"] = "{who}"
        self.assertTrue(self.eval_planted(m))

    def test_no_rule_kind_is_optional(self):
        def m(d):
            next(s for i in d["items"] for s in i["expect"] if "no_rule" in s)["no_rule"].pop("kind")
        self.assertEqual(self.eval_planted(m), [])

    def test_requirement_ids_can_be_briefing_ids(self):
        self.assertEqual(self.eval_planted(lambda d: d.update(requirements=["H2.3", "S5.1", "B2"])), [])
        self.assertTrue(self.eval_planted(lambda d: d.update(requirements=["B2.1"])))

    def test_style_lang_needs_lang(self):
        def m(d):
            next(i for i in d["items"] if i.get("style") == "lang").pop("lang")
        self.assertTrue(self.eval_planted(m))

    def test_needs_values(self):
        def m(d):
            d["items"][4]["expect"][0]["needs"] = ["telepathy"]
        self.assertTrue(self.eval_planted(m))

    def test_bar_outcome_and_limit_pairing(self):
        base = {"kinds": ["plain"], "outcome": "fail"}
        self.assertTrue(self.eval_planted(lambda d: d["bars"].append(dict(base, at_least=0.5))))
        self.assertTrue(self.eval_planted(lambda d: d["bars"].append(dict(base))))
        self.assertTrue(self.eval_planted(lambda d: d["bars"].append({"kinds": ["plain"], "outcome": "pass", "at_most": 0.5})))
        self.assertEqual(self.eval_planted(lambda d: d["bars"].append(dict(base, diagnostic=True))), [])
        self.assertEqual(self.eval_planted(lambda d: d["bars"].append(
            {"kinds": ["plain"], "outcome": "pass", "at_least": 0.9, "lower_at_least": 0.5})), [])

    def test_limits_need_steps_and_seconds(self):
        self.assertTrue(self.eval_planted(lambda d: d["limits"].pop("steps")))
        self.assertEqual(self.eval_planted(lambda d: d["limits"].pop("context_tokens")), [])


if __name__ == "__main__":
    unittest.main()
