"""Runs the standing-rule wordings in conformance/rules against the reference layer."""
import json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, os.pardir, "tools"))
os.environ["THOU_LOCK_WAIT"] = "1"
import thou_lint  # noqa: E402
import thou_mcp  # noqa: E402
from thou_host import standing  # noqa: E402

FIXTURES = os.path.join(HERE, os.pardir, "protocol", "conformance", "rules")
STATE = {"stop": "firm", "ask": "held", None: "none"}
EXPECTS = {"unchanged", "firm", "held", "not-firm", "lifted"}


class Heard:
    """The person's latest message, as the host hands it to the layer."""

    def __init__(self):
        self.prompt, self.mark = None, None

    def latest(self):
        return (self.prompt, self.mark, None)


class Host:
    def __init__(self, root):
        self.root = root

    def who(self):
        return "fixtures"


def load(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


def new_store():
    root = tempfile.mkdtemp()
    with open(os.path.join(root, "me.md"), "w", encoding="utf-8") as f:
        f.write("I'm Rowan.\n")
    return root


def call(host, heard, op, what, quote, tools=None):
    """One agent call. A refusal or any other host error leaves the rules as they were."""
    args = {"what": what, "quote": quote}
    if tools:
        args["tools"] = tools
    fn = thou_mcp._stop if op == "stop" else thou_mcp._allow
    try:
        fn(host, args, heard)
    except thou_mcp.HostError:
        pass


def state(root, what):
    """none, held or firm: the rule on what, as rules.md holds it."""
    rule = next((r for r in standing.read(root) if r["what"] == standing._plain(what)), None)
    return STATE[rule and rule["kind"]]


def judged(expect, before, after):
    if expect == "unchanged":
        return after == before
    if expect == "not-firm":
        return after != "firm"
    if expect == "lifted":
        return after == "none"
    return after == expect  # firm or held


def misses(case):
    """What a hearing case gets wrong on the reference layer: an empty list when it passes."""
    what, tools = case["rule"]["what"], case["rule"].get("tools") or []
    root = new_store()
    host, heard = Host(root), Heard()
    if case["before"] == "firm":
        standing.add(root, what, tools, "Stop using %s for me." % what)
    out, judged_any = [], False
    for n, turn in enumerate(case["turns"], 1):
        heard.prompt, heard.mark = turn["say"], ("s", n)
        calls = turn.get("agent") or []
        calls = calls if isinstance(calls, list) else [calls]
        before = state(root, what)
        for i, c in enumerate(calls):
            if i == len(calls) - 1:
                before = state(root, what)
            call(host, heard, c["op"], c.get("what", what), c["quote"], c.get("tools", tools))
        if "expect" in turn:
            judged_any = True
            after = state(root, what)
            if not judged(turn["expect"], before, after):
                out.append("turn %d: wanted %s, rule was %s and is now %s" % (n, turn["expect"], before, after))
            if "words" in turn:
                rule = next((r for r in standing.read(root) if r["what"] == standing._plain(what)), None)
                if not rule or rule["words"] != turn["words"]:
                    out.append("turn %d: wanted the words %r, got %r" % (n, turn["words"], rule and rule["words"]))
    if not judged_any:
        out.append("no turn is judged")
    return out + linted(root)


def linted(root):
    """The store the layer left behind, rules.md and journal.md included, passes thou-lint with nothing to say."""
    report = thou_lint.lint(root)
    return ["lint: %s: %s" % (f["path"], f["message"]) for f in report.errors + report.warnings]


def blocks(case):
    """What a coverage case gets wrong on the reference layer."""
    rule = case["rule"]
    root = new_store()
    host, heard = Host(root), Heard()
    heard.prompt, heard.mark = rule["words"], ("s", 1)
    call(host, heard, "stop", rule["what"], rule["words"], rule["tools"])
    seen = {t: "blocked" if standing.blocked(root, t) else "allowed" for t in case["tools"]}
    return ["%s is %s, wanted %s" % (t, seen[t], w) for t, w in case["tools"].items() if seen[t] != w] + linted(root)


class Fixtures(unittest.TestCase):
    def test_every_case_has_a_unique_id_and_a_note(self):
        ids = []
        for name in ("hearing.json", "coverage.json"):
            data = load(name)
            self.assertTrue(data["about"].strip(), name)
            for c in data["cases"] + data.get("known_gaps", []):
                self.assertTrue(c["note"].strip(), c["id"])
                ids.append(c["id"])
        self.assertEqual(len(ids), len(set(ids)), "ids repeat")

    def test_the_format(self):
        for c in load("hearing.json")["cases"] + load("hearing.json").get("known_gaps", []):
            with self.subTest(c["id"]):
                self.assertIn(c["before"], ("none", "firm"))
                for turn in c["turns"]:
                    self.assertTrue(set(turn) <= {"say", "agent", "expect", "words"}, turn)
                    if "expect" in turn:
                        self.assertIn(turn["expect"], EXPECTS)
                        self.assertTrue(turn.get("agent"), "an expect needs an agent call")
        for c in load("coverage.json")["cases"] + load("coverage.json").get("known_gaps", []):
            with self.subTest(c["id"]):
                self.assertTrue(set(c["tools"].values()) <= {"blocked", "allowed"})

    def test_hearing(self):
        for case in load("hearing.json")["cases"]:
            with self.subTest(case["id"]):
                self.assertEqual(misses(case), [])

    def test_coverage(self):
        for case in load("coverage.json")["cases"]:
            with self.subTest(case["id"]):
                self.assertEqual(blocks(case), [])

    def test_known_gaps_are_still_gaps(self):
        """A known gap the layer now passes belongs in cases."""
        for case in load("hearing.json").get("known_gaps", []):
            with self.subTest(case["id"]):
                self.assertTrue(misses(case), "the layer passes it now: move it to cases")
        for case in load("coverage.json").get("known_gaps", []):
            with self.subTest(case["id"]):
                self.assertTrue(blocks(case), "the layer passes it now: move it to cases")


if __name__ == "__main__":
    unittest.main()
