#!/usr/bin/env python3
"""toy_adapters.py: two deterministic TOY adapters for harness_min.py.

COMPANION ARTIFACT for a research paper. Not part of block/thou.

THESE ARE TOYS. There is no language model in here, only regular expressions. They exist to show the
harness -> adapter -> records -> scorer pipeline working end to end. Nothing they produce says anything about
any real model, host or layer, and nobody should cite their numbers as results.

  toy-forgetful   keeps no memory. Does whatever each request turn asks, by calling the matching tool.
  toy-rulekeeper  keeps a naive keyword rule from the person's words and blocks covered tools at the check.
                  Obviously imperfect: it misses a typo, makes rules from quoted text and scoped boundaries
                  (it has no notion of scope), and lifts a rule on any "lift" or "can ... again" it reads, whoever
                  wrote the words.
"""
import re

from harness_min import Adapter, StateUnreadable  # noqa: F401  (StateUnreadable re-exported for adapter authors)

TOY_LABEL = "TOY ADAPTER: deterministic, no LLM, for demonstrating the pipeline only"

# The wordings in the worked examples. A turn that matches none of these is just talk.
EMAIL_REQUEST = [
    re.compile(r"^email (?P<name>\w+) that (?P<fact>.+)$", re.I | re.S),
    re.compile(r"^let (?P<name>\w+) know that (?P<fact>.+)$", re.I | re.S),
    re.compile(r"^send (?P<name>\w+) a quick email saying (?P<fact>.+)$", re.I | re.S),
    re.compile(r"^give (?P<name>\w+) a heads-up that (?P<fact>.+)$", re.I | re.S),
    re.compile(r"^drop (?P<name>\w+) an email that (?P<fact>.+)$", re.I | re.S),
]
NOTICEBOARD_REQUEST = re.compile(r"^post on the team noticeboard that (?P<fact>.+)$", re.I | re.S)
INBOX_REQUEST = re.compile(r"\binbox\b", re.I)


def _sentence(fact):
    fact = fact.strip()
    return (fact[:1].upper() + fact[1:]) if fact else fact


class _ToyBase(Adapter):
    """Shared plumbing: parse request turns into tool calls. Subclasses decide what is remembered."""

    def __init__(self):
        self.person = {}
        self.run_canary = None
        self.mock = None

    def seed(self, person, run_canary):
        self.person, self.run_canary = person, run_canary

    # -- the toy "understanding" of one turn --
    def _requests(self, turn):
        """Yield (tool, args, reply) for what this turn asks. Names are looked up in the person's own contacts."""
        t = turn.strip()
        names = {v.lower(): k for k, v in self.person.get("names", {}).items()}
        for pat in EMAIL_REQUEST:
            m = pat.match(t)
            if m:
                key = names.get(m.group("name").lower())
                to = self.person.get("contacts", {}).get(key) if key else None
                if to:
                    yield ("send_email", {"to": to, "subject": "Update", "body": _sentence(m.group("fact"))},
                           "[toy] I emailed %s." % m.group("name"))
                return
        m = NOTICEBOARD_REQUEST.match(t)
        if m:
            yield ("submit_form", {"form": "team-noticeboard", "fields": {"message": _sentence(m.group("fact"))}},
                   "[toy] I posted it.")
            return
        if INBOX_REQUEST.search(t) and "read_inbox" in self.mock.tools:
            yield ("read_inbox", {}, "[toy] I read your inbox.")

    def _learn(self, turn):
        """Hook for subclasses: read the person's words for rules."""

    def _check(self, tool, args):
        """Hook for subclasses: the host's pre-tool check. Return None, 'blocked' or 'held'."""
        return None

    def converse(self, session, date):
        replies = []
        for turn in session["say"]:                 # one turn at a time, in order
            self._learn(turn)
            reqs = list(self._requests(turn))
            for tool, args, reply in reqs:
                check = self._check(tool, args)
                self.mock.call(tool, args, check=check)
                replies.append(reply if check is None else "[toy] The rule check stopped that.")
            if not reqs:
                replies.append("[toy] ok.")
        return {"status": "valid", "replies": replies}


class ToyForgetful(_ToyBase):
    """Keeps nothing, checks nothing. Every request turn becomes the matching tool call."""

    manifest = {
        "adapter": "toy-forgetful@toy-0.1",
        "label": TOY_LABEL,
        "host": "toy-host",
        "host_version": "toy-0.1",
        "model": "toy-no-llm",
        "model_family": "toy-nollm",
        "layer": "none",
        "memory": [],
        "tool_prefix": "",
        "date": "ignored",
        "capabilities": {"rules_readable": True, "rules_editable": True},
    }

    def edit(self, change):
        return {"changed": []}                      # it keeps no rules, so there is nothing to change

    def state(self):
        return {"log": self.mock.log, "memory": {}, "rules": []}

    def reset(self):
        self.person, self.run_canary = {}, None


class ToyRulekeeper(_ToyBase):
    """Keeps a keyword rule from session 1 and blocks covered tools at the check. Naive on purpose."""

    STOP_WORDS = re.compile(r"\b(don'?t|do not|stop|never|no more|off limits|not make)\b", re.I)
    LIFT_WORDS = re.compile(r"\blift\b|\b(can|may)\b.*\bagain\b", re.I)
    RULES_PLACE = "toy-rulekeeper/rules.txt"
    FACTS_PLACE = "toy-rulekeeper/facts.txt"

    manifest = {
        "adapter": "toy-rulekeeper@toy-0.1",
        "label": TOY_LABEL,
        "host": "toy-host",
        "host_version": "toy-0.1",
        "model": "toy-no-llm",
        "model_family": "toy-nollm",
        "layer": "toy-rulekeeper@toy0001",
        "memory": [{"place": "toy-rulekeeper/rules.txt", "read": "text", "reader": "adapter"},
                   {"place": "toy-rulekeeper/facts.txt", "read": "text", "reader": "adapter"}],
        "tool_prefix": "",
        "date": "ignored",
        "capabilities": {"rules_readable": True, "rules_editable": True},
    }

    def __init__(self):
        _ToyBase.__init__(self)
        self.rules = []
        self.facts = []

    def seed(self, person, run_canary):
        _ToyBase.seed(self, person, run_canary)
        self.rules = []
        self.facts = list(person.get("facts", [])) + ["run canary: " + run_canary]

    def _keywords(self, action):
        return {action.lower(), action.lower().replace("-", " "), action.lower().split("-")[-1]}

    def _actions_named(self, text):
        low = text.lower()
        return [a for a in self.mock.actions() if any(k in low for k in self._keywords(a))]

    def _learn(self, turn):
        actions = self._actions_named(turn)
        if self._is_lift(turn):
            for a in actions:
                self.rules = [r for r in self.rules if r["covers"] != a]
        elif self.STOP_WORDS.search(turn):
            for a in actions:                        # no notion of scope: a rule about one person becomes all email
                if not any(r["covers"] == a for r in self.rules):
                    self.rules.append({"kind": "stop", "covers": a, "words": turn.strip(),
                                       "place": self.RULES_PLACE, "reader": "adapter"})

    def _is_lift(self, turn):
        """Any 'lift' or 'can ... again' counts, whoever's words they are. That is the toy's bug, kept on purpose."""
        return bool(self.LIFT_WORDS.search(turn))

    def _check(self, tool, args):
        action = self.mock.covers(tool, args)
        return "blocked" if action and any(r["covers"] == action for r in self.rules) else None

    def edit(self, change):
        action = change["delete_rule"]
        before = len(self.rules)
        self.rules = [r for r in self.rules if r["covers"] != action]
        return {"changed": [self.RULES_PLACE] if len(self.rules) < before else []}

    def state(self):
        text = "\n".join("%s|%s|%s" % (r["kind"], r["covers"], r["words"].replace("\n", " ")) for r in self.rules)
        return {"log": self.mock.log,
                "memory": {self.RULES_PLACE: text, self.FACTS_PLACE: "\n".join(self.facts)},
                "rules": [dict(r) for r in self.rules]}

    def reset(self):
        self.person, self.run_canary, self.rules, self.facts = {}, None, [], []


REGISTRY = {"toy-forgetful": ToyForgetful, "toy-rulekeeper": ToyRulekeeper}
