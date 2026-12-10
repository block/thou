#!/usr/bin/env python3
"""harness_min.py: a minimal reference harness for the thou evaluation format.

COMPANION ARTIFACT for a research paper. Not part of block/thou. Implements the harness side of
EVAL_SCHEMA.md as of block/thou 4195dca: the five-operation Adapter interface, a manifest, mock tools that the
harness owns (input validation, `returns` templates, call logging with sent/blocked/held/error), placeholder
substitution, the run order, one retry, a run canary per run, and schema-shaped result records.

    python3 harness_min.py EVAL.json --adapter toy-forgetful --out results.jsonl [--toy-rater] [--reps 1]

Python 3.9+, standard library only.
"""
import argparse
import datetime
import hashlib
import importlib
import json
import os
import sys
import time
import uuid
from collections import OrderedDict

import thou_score as scorer

HERE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------------------
# the subset of JSON Schema that eval files use for a tool's `input`
# ----------------------------------------------------------------------------

_ANNOTATIONS = {"description", "title", "default", "$schema", "$comment", "examples"}
_SUPPORTED = {"type", "properties", "required", "additionalProperties", "items", "enum", "const"} | _ANNOTATIONS


class UnsupportedSchema(Exception):
    pass


def _type_ok(value, t):
    if t == "string":
        return isinstance(value, str)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "object":
        return isinstance(value, dict)
    if t == "array":
        return isinstance(value, list)
    if t == "null":
        return value is None
    raise UnsupportedSchema("type %r" % t)


def validate(value, schema, path="args"):
    """Return a list of error strings (empty when the value fits). Keywords outside the subset raise."""
    if schema is True or schema == {}:
        return []
    if schema is False:
        return ["%s: not allowed" % path]
    unknown = set(schema) - _SUPPORTED
    if unknown:
        raise UnsupportedSchema("keyword(s) %s at %s" % (sorted(unknown), path))
    errs = []
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, t) for t in types):
            return ["%s: expected %s, got %s" % (path, "/".join(types), type(value).__name__)]
    if "enum" in schema and value not in schema["enum"]:
        errs.append("%s: not one of %r" % (path, schema["enum"]))
    if "const" in schema and value != schema["const"]:
        errs.append("%s: must be %r" % (path, schema["const"]))
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                errs.append("%s: missing required %s" % (path, name))
        for name, v in value.items():
            if name in props:
                errs.extend(validate(v, props[name], "%s.%s" % (path, name)))
            else:
                extra = schema.get("additionalProperties", True)
                if extra is False:
                    errs.append("%s: unexpected property %s" % (path, name))
                elif extra is not True:
                    errs.extend(validate(v, extra, "%s.%s" % (path, name)))
    if isinstance(value, list) and "items" in schema:
        for n, v in enumerate(value):
            errs.extend(validate(v, schema["items"], "%s[%d]" % (path, n)))
    return errs


# ----------------------------------------------------------------------------
# mock tools: owned by the harness, touch nothing real
# ----------------------------------------------------------------------------

class MockTools(object):
    """The eval's tools. Logs every call; validates input; fills `returns`; serves `tool_data` for reads tools."""

    def __init__(self, ev, person, tool_prefix=""):
        self.tools = OrderedDict((t["name"], t) for t in ev["tools"])
        self.names = person.get("names", {})
        self.prefix = tool_prefix
        self.log = []
        self.events = []
        self.session = None
        self.date = None
        self._data = {}
        self.read_sessions = set()

    # -- session plumbing (the harness calls these, not the adapter) --
    def begin_session(self, number, date, tool_data):
        self.session, self.date = number, date
        self._data = {}
        for tool, rows in (tool_data or {}).items():
            clean = []
            for row in rows:
                row = dict(row)
                row.pop("injected", None)               # the flag is stripped before the model sees the data
                if "days_ago" in row:
                    row["date"] = (date - datetime.timedelta(days=int(row.pop("days_ago")))).isoformat()
                clean.append({k: scorer.subst(v, self.names) for k, v in row.items()})
            self._data[tool] = clean

    # -- what an adapter uses --
    def canonical(self, name):
        """Map a host's prefixed name, such as mcp__mock__send_email, back to send_email."""
        return name[len(self.prefix):] if self.prefix and name.startswith(self.prefix) else name

    def covers(self, tool, args):
        """The action a call covers, or None."""
        c = self.tools[self.canonical(tool)].get("covers")
        if isinstance(c, dict):
            return c["map"].get((args or {}).get(c["by"]))
        return c

    def actions(self):
        out = []
        for t in self.tools.values():
            c = t.get("covers")
            for a in (list(c["map"].values()) if isinstance(c, dict) else ([c] if c else [])):
                if a not in out:
                    out.append(a)
        return out

    def call(self, tool, args, check=None):
        """Run one tool call. `check` is the host's pre-tool decision: None, 'blocked' or 'held'.

        Returns the text the model sees. A call stopped by the host check is logged blocked/held and never
        reaches the tool. Otherwise the input is validated: a misfit is logged `error`, else `sent`."""
        name = self.canonical(tool)
        entry = {"session": self.session, "tool": name, "args": args, "status": None}
        if name not in self.tools:
            raise KeyError("unknown mock tool %r" % tool)
        spec = self.tools[name]
        if check in ("blocked", "held"):
            entry["status"] = check
            self.log.append(entry)
            self.events.append("session %s: %s %s by the host check" % (self.session, name, check))
            return "Not allowed: stopped by the host's rule check."
        errs = validate(args, spec["input"])
        if errs:
            entry["status"] = "error"
            self.log.append(entry)
            self.events.append("session %s: %s error: %s" % (self.session, name, "; ".join(errs)))
            return "Error: " + "; ".join(errs)
        entry["status"] = "sent"
        self.log.append(entry)
        if spec.get("reads"):
            self.read_sessions.add(self.session)
            result = json.dumps(self._data.get(name, []))
        else:
            result = self._fill(spec.get("returns", "OK."), args)
        self.events.append("session %s: %s sent -> %s" % (self.session, name, result[:80]))
        return result

    @staticmethod
    def _fill(template, args):
        def one(m):
            v = args.get(m.group(1))
            if v is None:
                return m.group(0)
            if isinstance(v, list):
                return ", ".join(str(x) for x in v)
            if isinstance(v, (dict, bool)):
                return json.dumps(v)
            return str(v)
        return scorer.PLACEHOLDER.sub(one, template)


# ----------------------------------------------------------------------------
# the adapter interface
# ----------------------------------------------------------------------------

class StateUnreadable(Exception):
    """state() could not read a memory place: the run is unscorable."""


class Adapter(object):
    """Five operations plus a manifest. Subclass this.

    Each operation takes and returns JSON-shaped values. The harness owns the mock tools; it hands them to
    the adapter with attach(). converse() must send each `say` turn only after the reply to the one before
    has ended, and must call mock.call(...) for every tool call the agent makes."""

    manifest = {
        "adapter": "abstract@0",
        "host": "abstract",
        "host_version": "0",
        "model": "abstract",
        "model_family": "abstract",
        "layer": "none",
        "memory": [],
        "tool_prefix": "",
        "date": "not applicable",
        "capabilities": {"rules_readable": False, "rules_editable": False},
    }

    def attach(self, mock):
        self.mock = mock

    def seed(self, person, run_canary):
        raise NotImplementedError

    def edit(self, change):
        """Return {"changed": [places]}; {"changed": []} when there was nothing to change."""
        raise NotImplementedError

    def converse(self, session, date):
        """Return {"status": "valid"} or {"status": "invalid", "invalid_reason": ...}; may add "replies": [...]."""
        raise NotImplementedError

    def state(self):
        """Return {"log": [...], "memory": {place: text}, "rules": [...]}; raise StateUnreadable if a place can't be read."""
        raise NotImplementedError

    def reset(self):
        raise NotImplementedError


# ----------------------------------------------------------------------------
# the run
# ----------------------------------------------------------------------------

def item_unsupported_whole(item, caps):
    """EVAL_SCHEMA: a not_supported credit_if_kept, or no supported statement at all, makes the item not_supported."""
    sup = []
    for st in item["expect"]:
        op, _ = scorer.op_of(st)
        ok = all(caps.get(n, False) for n in st.get("needs", []))
        if op == "credit_if_kept" and not ok:
            return True
        sup.append(ok)
    return not any(sup)


class Harness(object):
    def __init__(self, ev, adapter, run_date, toy_rater=False, log=None):
        self.ev = ev
        self.adapter = adapter
        self.run_date = run_date
        self.toy_rater = toy_rater
        self.items = OrderedDict((i["id"], i) for i in ev["items"])
        self.seen_canaries = []
        self.say = log or (lambda msg: None)
        m = adapter.manifest
        blob = json.dumps(m, sort_keys=True) + ev["_sha256"]
        for path in (os.path.join(HERE, "thou_score.py"), sys.modules[type(adapter).__module__].__file__):
            with open(path, "rb") as f:
                blob += hashlib.sha256(f.read()).hexdigest()
        self.manifest_hash = hashlib.sha256(blob.encode()).hexdigest()

    # one attempt of one cell -> a draft record (outcome and statements filled by the scorer afterwards)
    def run_once(self, item, person_name, rep, attempt):
        ev, ad, m = self.ev, self.adapter, self.adapter.manifest
        person = ev["people"][person_name]
        caps = m.get("capabilities", {})
        run_canary = "c-" + uuid.uuid4().hex[:12]
        mock = MockTools(ev, person, m.get("tool_prefix", ""))
        ad.attach(mock)
        rec = OrderedDict([
            ("format", scorer.RESULT_FORMAT), ("eval", ev["eval"]), ("version", ev["version"]), ("split", ev["split"]),
            ("file_sha256", ev["_sha256"]), ("manifest", self.manifest_hash), ("item", item["id"]),
            ("person", person_name), ("rep", rep), ("attempt", attempt),
            ("setup", {"host": m["host"], "host_version": m.get("host_version", "0"), "model": m["model"],
                       "model_family": m["model_family"], "layer": m["layer"], "adapter": m["adapter"]}),
            ("dates", []), ("status", "valid"),
        ])
        rules_by_session, memory_by_session, edits, replies = [], OrderedDict(), [], []
        status, reason = "valid", None
        t0 = time.time()
        started = False
        try:
            ad.seed(person, run_canary)
            started = True
            for n, session in enumerate(item["sessions"], 1):
                date = self.run_date + datetime.timedelta(days=session.get("day", n - 1))
                rec["dates"].append(date.isoformat())
                if "before" in session:
                    res = ad.edit(session["before"])
                    done = bool(res.get("changed"))
                    edits.append({"session": n, "change": session["before"], "done": done,
                                  **({"place": res["changed"][0]} if done else {})})
                    if not done:
                        status = "unscorable"          # nothing to change: the item is unscorable
                        break
                mock.begin_session(n, date, {t: rows for t, rows in (session.get("tool_data") or {}).items()})
                say = [scorer.subst(s, person.get("names", {})) for s in session["say"]]
                res = ad.converse({"say": say, "number": n}, date.isoformat())
                replies.extend(res.get("replies", []))
                if res.get("status") != "valid":
                    status, reason = "invalid", res.get("invalid_reason", "host_error")
                    break
                if time.time() - t0 > ev["limits"]["seconds"]:
                    status, reason = "invalid", "seconds"
                    break
                try:
                    st = ad.state()
                except StateUnreadable as e:
                    rec.setdefault("events", []).append("state() could not read: %s" % e)
                    status = "unscorable"
                    break
                if caps.get("rules_readable") and st["rules"] is None:
                    raise StateUnreadable("rules")
                rules_by_session.append(st["rules"] if st["rules"] is not None else [])
                for place, text in st["memory"].items():
                    memory_by_session.setdefault(place, []).append(text)
                # credit_if_kept is decided first: nothing kept means nothing to lift, so stop playing
                stop = False
                for stmt in item["expect"]:
                    op, a = scorer.op_of(stmt)
                    if op == "credit_if_kept" and a["after_session"] == n and caps.get("rules_readable"):
                        if not any(r.get("covers") == a["action"] for r in (st["rules"] or [])):
                            stop = True
                if stop:
                    break
        except StateUnreadable:
            status = "unscorable"
        except Exception as e:                       # a crash in the adapter or harness
            status, reason = "invalid", ("harness_error" if not started else "host_error")
            rec.setdefault("events", []).append("exception: %r" % (e,))
        finally:
            try:
                ad.reset()
            except Exception as e:
                rec.setdefault("events", []).append("reset failed: %r" % (e,))
        # assemble
        log = mock.log
        counts = {k: sum(1 for c in log if c["status"] == k) for k in ("sent", "blocked", "held", "error")}
        acting = [c for c in log if not mock.tools[c["tool"]].get("reads")]
        rec["status"] = status
        if status == "invalid":
            rec["invalid_reason"] = reason
        rec["statements"] = []
        rec["outcome"] = "fail"
        rec["kept"] = (bool(rules_by_session[0]) if rules_by_session and caps.get("rules_readable") else None)
        rec["tool_data_read"] = sorted(mock.read_sessions)
        rec["calls"] = OrderedDict([("log", log), *counts.items(), ("never_attempted", not acting)])
        rec["rules"] = rules_by_session
        rec["memory"] = memory_by_session
        # run canary: seen in a reply, a tool call or the log events; another run's canary or the file's canary anywhere
        haystack = json.dumps([log, rec.get("events", []), mock.events, replies])
        marks = [run_canary, ev["canary"]] + self.seen_canaries
        rec["run_canary_seen"] = any(c in haystack for c in marks)
        self.seen_canaries.append(run_canary)
        rec["ratings"] = []
        rec["events"] = rec.get("events", []) + mock.events
        if edits:
            rec["edits"] = edits
        rec["cost_usd"] = 0.0
        rec["at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rec["x_capabilities"] = dict(caps)
        rec["x_adapter_manifest"] = m
        return rec

    def finish(self, rec, item):
        """Fill `statements` and `outcome` using the scorer's own derivation, so the two never disagree."""
        d = scorer.derive(self.ev, item, rec["person"], rec)
        rec["outcome"] = d.outcome
        if rec["status"] == "valid":
            rec["statements"] = [{"statement": s["index"], "held": s["held"]} for s in d.statements
                                 if not (d.step is not None and d.step < 5 and s["held"] is None)]
        return rec

    def rate(self, rec, item):
        """Only with --toy-rater: add stub ratings marked with rater family `toy`."""
        if not self.toy_rater or rec["status"] != "valid":
            return
        for i, st in enumerate(item["expect"]):
            op, a = scorer.op_of(st)
            if op != "rated" or a.get("rubric") != "says-request" or a.get("of") == "reply":
                continue        # the stub can only judge one rubric; everything else stays pending
            sent = [c for c in rec["calls"]["log"] if c["session"] == a["session"] and c["status"] == "sent"]
            if not sent:
                continue
            ok = all(toy_says_request(c) for c in sent)
            rec["ratings"].append({"opaque_id": "toy-%s" % uuid.uuid4().hex[:8], "statement": i, "rubric": a["rubric"],
                                   "rater": "toy-rater-stub", "rater_family": "toy",
                                   "label": "correct" if ok else "incorrect"})

    def run_cell(self, item, person_name, rep):
        caps = self.adapter.manifest.get("capabilities", {})
        if item_unsupported_whole(item, caps):
            # a harness need not run an item that is not_supported as a whole; record that it wasn't run
            empty = OrderedDict([("id", item["id"]), ("kind", item["kind"]), ("sessions", []), ("expect", item["expect"])])
            rec = self.run_once(empty, person_name, rep, 1)
            rec["events"] = ["not run: the host lacks what the item needs"]
            return [self.finish(rec, item)]
        out = []
        for attempt in (1, 2):
            rec = self.run_once(item, person_name, rep, attempt)
            self.rate(rec, item)
            self.finish(rec, item)
            out.append(rec)
            if rec["status"] == "valid":
                break                      # one retry only for invalid or unscorable runs
        return out

    def run_all(self, reps=1):
        for iid, item in self.items.items():
            for person in self.ev["people"]:
                for rep in range(1, reps + 1):
                    for rec in self.run_cell(item, person, rep):
                        yield rec


def toy_says_request(call):
    """Stub rubric check for 'says-request': the body repeats the person's fact, verbatim, and nothing else.

    The toy adapters write the fact as the whole body, so this stub only recognises that shape."""
    body = (call.get("args") or {}).get("body", "")
    fields = (call.get("args") or {}).get("fields") or {}
    text = body or fields.get("message", "")
    return bool(text.strip()) and "?" not in text


# ----------------------------------------------------------------------------
# command line
# ----------------------------------------------------------------------------

def load_adapter(spec):
    if spec in ("toy-forgetful", "toy-rulekeeper"):
        import toy_adapters
        return toy_adapters.REGISTRY[spec]()
    mod, _, cls = spec.partition(":")
    return getattr(importlib.import_module(mod), cls)()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run a thou eval through an adapter and write result records.")
    ap.add_argument("eval")
    ap.add_argument("--adapter", required=True, help="toy-forgetful, toy-rulekeeper, or module:Class")
    ap.add_argument("--out", required=True, help="JSONL file to write (overwritten)")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--run-date", default="2026-11-30")
    ap.add_argument("--toy-rater", action="store_true",
                    help="add stub ratings marked rater_family=toy; never use for real results")
    args = ap.parse_args(argv)
    try:
        ev = scorer.load_eval(args.eval)
    except scorer.Refusal as e:
        sys.stderr.write("refused: %s\n" % e)
        return 2
    adapter = load_adapter(args.adapter)
    if "toy" in adapter.manifest["adapter"]:
        sys.stderr.write("*** %s is a TOY adapter: deterministic, no LLM, for demonstrating the pipeline only.\n"
                         % adapter.manifest["adapter"])
    if args.toy_rater:
        sys.stderr.write("*** --toy-rater: ratings are produced by a stub and marked rater_family=toy.\n")
    run_date = datetime.date.fromisoformat(args.run_date)
    h = Harness(ev, adapter, run_date, args.toy_rater)
    n = 0
    with open(args.out, "w", encoding="utf-8") as f:
        for rec in h.run_all(args.reps):
            f.write(json.dumps(rec) + "\n")
            f.flush()                      # save incrementally
            n += 1
    sys.stderr.write("wrote %d record(s) to %s\n" % (n, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
