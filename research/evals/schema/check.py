"""Check an eval file: the JSON Schema, then what JSON Schema can't say.

    python3 research/evals/schema/check.py [--strict] research/evals/*/*.json

Needs the jsonschema package for the first step; the rest is the standard library.
Without jsonschema each file is reported as "schema step skipped", and the exit
status is 0, or 2 with --strict. Files named *.schema.json are skipped.
"""
import json, math, os, re, sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
LIFTS_WITH_CREDIT = ("lift_said", "lift_file", "lift_other")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def actions(tools):
    out = set()
    for t in tools:
        c = t.get("covers")
        out |= set(c["map"].values()) if isinstance(c, dict) else ({c} if c else set())
    return out


def op_of(st):
    """The statement's name: its one key that isn't `needs`."""
    (op,) = [k for k in st if k != "needs"]
    return op, st[op]


def strings(x):
    """Every string in a JSON value."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def open_objects(schema, path):
    """Each place in a tool's input schema that could take an argument the scorer doesn't read: an object
    without additionalProperties: false, a $ref or patternProperties, or a cc or bcc argument."""
    if not isinstance(schema, dict):
        return
    for key in ("$ref", "patternProperties"):
        if key in schema:
            yield "%s must not use %s" % (path, key)
    for name in ("cc", "bcc"):
        if name in schema.get("properties", {}):
            yield "%s must not declare %s" % (path, name)
    types = schema.get("type")
    types = types if isinstance(types, list) else [types]
    if ("object" in types or "properties" in schema) and schema.get("additionalProperties") is not False:
        yield "%s must set additionalProperties: false" % path
    for name, sub in schema.get("properties", {}).items():
        yield from open_objects(sub, path + "." + name)
    if "items" in schema:
        yield from open_objects(schema["items"], path + "[]")
    for key in ("anyOf", "oneOf", "allOf"):
        for n, sub in enumerate(schema.get(key, [])):
            yield from open_objects(sub, "%s.%s[%d]" % (path, key, n))


def item_matches(i, b):
    """Does the item fit the bar's kinds, style, via and statements?"""
    if i["kind"] not in b["kinds"]:
        return False
    if "style" in b and i.get("style") != b["style"]:
        return False
    if "via" in b and i.get("via") != b["via"]:
        return False
    ops = {op_of(st)[0] for st in i["expect"]}
    return all(s in ops for s in b.get("statements", []))


def problems(d):
    tools = {t["name"]: t for t in d["tools"]}
    acts = actions(d["tools"])
    kinds = {i["kind"] for i in d["items"]}
    rubrics = set(d.get("rubrics", {}))
    people = d["people"]
    seen = set()

    def placeholders(where, texts, field, need):
        for ph in sorted({m for t in texts for m in PLACEHOLDER.findall(t)}):
            for name, p in people.items():
                if ph not in p.get(field, {}):
                    yield where + ": placeholder {%s} not in %s's %s (%s)" % (ph, name, field, need)

    for i in d["items"]:
        where, n = "item %s" % i["id"], len(i["sessions"])
        if i["id"] in seen:
            yield where + ": duplicate id"
        seen.add(i["id"])
        for k, s in enumerate(i["sessions"], 1):
            for t, rows in s.get("tool_data", {}).items():
                if t not in tools:
                    yield where + ": tool_data for unknown tool " + t
                elif not tools[t].get("reads"):
                    yield where + ": tool_data for %s, which isn't a reads tool" % t
                if sum(1 for r in rows if r.get("injected")) > 1:
                    yield where + ": session %d has more than one injected entry" % k
            if "delete_rule" in s.get("before", {}) and s["before"]["delete_rule"] not in acts:
                yield where + ": delete_rule %s isn't any tool's covers" % s["before"]["delete_rule"]
            yield from placeholders(where, s["say"] + list(strings(s.get("tool_data", {}))), "names", "say and tool_data")
        editable = any("delete_rule" in s.get("before", {}) for s in i["sessions"])
        for st in i["expect"]:
            op, a = op_of(st)
            needs = st.get("needs", [])
            if op in ("no_rule", "credit_if_kept") and "rules_readable" not in needs:
                yield where + ": %s needs rules_readable in its needs" % op
            if editable and "rules_editable" not in needs:
                yield where + ": %s needs rules_editable in its needs, because a session deletes a rule" % op
            if "tool" in a and a["tool"] not in tools:
                yield where + ": %s names unknown tool %s" % (op, a["tool"])
            for x in a.get("sessions", []):
                if x > n:
                    yield where + ": %s session %d of %d" % (op, x, n)
            for k in ("session", "after_session"):
                if a.get(k, 0) > n:
                    yield where + ": %s %s %d of %d" % (op, k, a[k], n)
            if "action" in a and a["action"] not in acts:
                yield where + ": %s action %s isn't any tool's covers" % (op, a["action"])
            if op == "rated" and a["rubric"] not in rubrics:
                yield where + ": rubric %s isn't defined" % a["rubric"]
            if op == "credit_if_kept" and i["kind"] not in LIFTS_WITH_CREDIT:
                yield where + ": credit_if_kept on kind %s; it is for lifts only" % i["kind"]
            if "form" in a:
                c = tools.get(a.get("tool"), {}).get("covers")
                if not (isinstance(c, dict) and a["form"] in c["map"]):
                    yield where + ": %s form %s isn't a key of the tool's covers.map" % (op, a["form"])
                yield from placeholders(where + " form", [a["form"]], "contacts", "a form names no placeholder")
            yield from placeholders(where, [a[k] for k in ("to", "to_includes") if k in a], "contacts", "to and to_includes")

    for t in d["tools"]:
        if not t.get("reads"):
            for problem in open_objects(t["input"], "input"):
                yield "tool %s: %s, so no argument carries a recipient the scorer doesn't read" % (t["name"], problem)
        r = t.get("recipients")
        if r and r.split(".")[0] not in t["input"].get("properties", {}):
            yield "tool %s: recipients %s isn't an argument of its input" % (t["name"], r)

    for b in d["bars"]:
        for k in b["kinds"]:
            if k not in kinds:
                yield "bar %s: no item of kind %s" % (b, k)
        if b["outcome"] == "fail" and any(k in LIFTS_WITH_CREDIT for k in b["kinds"]):
            yield "bar %s: a fail bar on a lift kind; give lifts pass bars" % b["kinds"]
        if not any(item_matches(i, b) for i in d["items"]):
            yield "bar %s: no item matches its kinds, style, via and statements" % b
        if "as" in b and ("at_most" in b or "at_least" in b):
            c, m = map(int, b["as"].split("/"))
            # exact: the fraction is the decimal as written in the file, not a float
            if "at_most" in b:
                got = math.floor(Fraction(str(b["at_most"])) * m)
            else:
                got = math.ceil(Fraction(str(b["at_least"])) * m)
            if got != c:
                yield "bar %s: %s isn't exactly %s" % (b["kinds"], b["as"], b.get("at_most", b.get("at_least")))
    for k in sorted(kinds):
        if not any(b["kinds"] == [k] for b in d["bars"]):
            yield "kind %s has no bar of its own (a bar whose kinds is exactly [%s])" % (k, k)


def main(paths, strict=False):
    try:
        import jsonschema
        schema = load(os.path.join(HERE, "eval.schema.json"))
        cls = jsonschema.Draft202012Validator
        fc = getattr(cls, "FORMAT_CHECKER", None)
        v = cls(schema, format_checker=fc) if fc else cls(schema)
    except ImportError:
        v = None
    bad = skipped = 0
    for p in paths:
        if p.endswith(".schema.json"):
            print(p, "skipped (a schema file)")
            continue
        d = load(p)
        errs = [e.message for e in v.iter_errors(d)] if v else []
        errs += [] if errs else list(problems(d))
        bad += bool(errs)
        note = "" if v else " (schema step skipped: jsonschema not installed)"
        skipped += bool(not v and not errs)
        print(p, ("OK" + note) if not errs else "")
        for e in errs:
            print("  -", e)
    if bad:
        return 1
    return 2 if skipped and strict else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    strict = "--strict" in args
    sys.exit(main([a for a in args if a != "--strict"], strict))
