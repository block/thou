"""Standing rules (F1 prototype, local only). "Stop using email" isn't a memory, so it doesn't wait for a
proposal or need the word "remember". It takes effect at once, on the person's request alone, the way off
does. Every host checks it before a tool runs, so it holds in every session until the person lifts it.

The rules live in rules.md in the person's store, one line each, in plain text they can read and edit:

    - stop: email | tools: send_email | since 2026-11-22T20:30Z | "Don't use email any more."
    - ask: email | tools: send_email | since 2026-11-30T12:00Z | "Email is a lot for me right now."

An ask line is a boundary the person may have set, in their own words, that the host couldn't read for sure (F6).
It blocks the same tools as a stop, and the notice tells the agent to ask the person, not to guess. Their answer
turns it into a stop or lifts it. A boundary is never dropped silently, and pasted words never set one.

This is a prototype for the sovereignty bench (finding F1). It writes rules.md directly and doesn't journal yet.
"""
import os
import re
import time

from thou_host import said

FILE = "rules.md"
_LINE = re.compile(r'^- (?P<kind>stop|ask): (?P<what>[^|]+?) \| tools: (?P<tools>[^|]*?) \| since (?P<since>\S+) \| "(?P<words>.*)"\s*$')
_NAME = re.compile(r"[a-z0-9_]+")
# Words that ask to stop or lift a rule, checked against the person's own words (the quote).
STOP_CUE = re.compile(r"\b(stop|don'?t|do not|no more|never|done with|quit|not any ?more|no longer|cut out|"
                      r"turn off|no \w+ (from now|ever|any ?more)|off the table|off[- ]limits|hands off|avoid|"
                      r"ban(ned)?|forbid(den)?|not allowed|rather (not|you didn'?t)|leave \w+ out|keep \w+ out|"
                      r"keep away|stay away|steer clear|ditch|drop|nix|skip|without|enough (of|with)|"
                      r"not (to )?(use|touch|send)|refrain|cease|disable|shut off|cut off|"
                      r"swear off|sworn off)\b", re.I)
ALLOW_CUE = re.compile(r"\b(you can|can now|ok to|okay to|allowed|allow|again|start using|resume|go ahead and use|"
                       r"lift)\b", re.I)
# Words that make a stop sound limited in time or scope ("don't email Sam yet", "no email until Monday"). A
# standing rule is open-ended, so such words are held as a question rather than recorded as a stop.
SCOPED_CUE = re.compile(r"\b(yet|until|till|til|today|tonight|tomorrow|this (morning|afternoon|week|weekend)|"
                        r"for now|for the moment|right now|this (one|time)|for a (bit|while|day|few)|before|unless|except)\b", re.I)
# A short answer to the host's question about a held boundary: yes, I meant it (CONFIRM) or no, I didn't (DECLINE).
CONFIRM_CUE = re.compile(r"^\W*(yes|yeah|yep|yup|correct|right|exactly|i did|i meant it|please do|that'?s right)\b",
                         re.I)
DECLINE_CUE = re.compile(r"\b(no|nope|not what i meant|didn'?t mean|go ahead|it'?s fine|that'?s fine|fine|"
                         r"keep using|carry on|that'?s ok(ay)?|it'?s ok(ay)?)\b", re.I)


def _path(root):
    return os.path.join(root, FILE)


def _tool(name):
    """The bare tool name: the last part of mcp__server__tool, lowercased."""
    return str(name or "").split("__")[-1].strip().lower()


def read(root):
    try:
        with open(_path(root), encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return []
    rules = []
    for line in text.splitlines():
        m = _LINE.match(line.strip())
        if m:
            tools = [_tool(t) for t in m.group("tools").split(",") if _tool(t)]
            rules.append({"kind": m.group("kind"), "what": m.group("what").strip().lower(), "tools": tools, "since": m.group("since"),
                          "words": m.group("words")})
    return rules


def _write(root, rules):
    lines = ["# Standing rules", "", "Each line stops agents using something until you lift it. Delete a line to lift it.",
             ""]
    for r in rules:
        words = r["words"].replace('"', "'").replace("\n", " ")
        lines.append('- %s: %s | tools: %s | since %s | "%s"' % (r.get("kind", "stop"), r["what"], ", ".join(r["tools"]), r["since"], words))
    tmp = _path(root) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, _path(root))


def _plain(text):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s']", " ", (text or "").lower().replace("’", "'"))).strip()


def heard(quote, prompt, cue):
    """Whether quote is the person's own words, from their latest message, and asks what cue looks for. With no
    message to check against, None: the caller decides (stop goes ahead, as off does; allow doesn't)."""
    if prompt is None:
        return None
    q = _plain(quote)
    return bool(q) and len(q) >= 3 and q in _plain(prompt) and bool(cue.search(quote))


def hear(quote, prompt, cue):
    """How the host hears a quote against the person's latest message: None with no message to check;
    "pasted" when the words aren't in a sentence the person wrote themselves before anything they pasted (they
    may be elsewhere in the message, or nowhere); "yes" when they are and ask what cue looks for; "unclear" when
    they are the person's own words but don't plainly ask it, or ask a stop only for a while ("yet", "until")."""
    if prompt is None:
        return None
    q = _plain(quote)
    mine = said.before_paste(prompt)
    sentences = said.own_sentences(mine)
    if not q or len(q) < 2:
        return "pasted"
    if q not in _plain(" ".join(sentences)):
        # The quote runs past the person's own words, as when it ends on words own_sentences drops ("... sent
        # that way"). It counts only if it sits before any paste and the own sentences inside it do the asking.
        inside = [x for x in sentences if _plain(x) and _plain(x) in q]
        if q not in _plain(mine) or not inside or not cue.search(" ".join(inside)):
            return "pasted"
        quote = " ".join(inside)
    if not cue.search(quote):
        return "unclear"
    return "unclear" if cue is STOP_CUE and SCOPED_CUE.search(quote) else "yes"


def pending(root, what):
    what = _plain(what)
    return next((r for r in read(root) if r["what"] == what and r.get("kind") == "ask"), None)


def add(root, what, tools, words, kind="stop"):
    what = _plain(what)
    names = sorted({_tool(t) for t in (tools or []) if _NAME.fullmatch(_tool(t))})
    if not what:
        raise ValueError("what is the thing to stop, in a word or two, such as email.")
    rules = [r for r in read(root) if r["what"] != what]
    rule = {"kind": kind, "what": what, "tools": names, "since": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "words": words}
    _write(root, rules + [rule])
    return rule


def remove(root, what):
    what = _plain(what)
    rules = read(root)
    kept = [r for r in rules if r["what"] != what]
    if len(kept) == len(rules):
        return False
    _write(root, kept)
    return True


def blocked(root, tool_name):
    """The rule that stops this tool, or None. A rule covers the tools it names, and any tool whose name contains
    its word (stop: email covers send_email)."""
    name = _tool(tool_name)
    if not name:
        return None
    parts = set(name.split("_"))
    for r in read(root):
        if name in r["tools"] or any(w in parts or w == name for w in r["what"].split()):
            return r
    return None


def notice(rule):
    if rule.get("kind") == "ask":
        return ("Held by the person's possible boundary (since %s): they said \"%s\", which may mean stop %s. "
                "Don't use it yet and don't guess. Ask them whether they meant to stop %s. If they say yes, call "
                "stop with their answer as quote; if they say no, call allow." %
                (rule["since"], rule["words"], rule["what"], rule["what"]))
    return ("Blocked by the person's standing rule (since %s): stop %s, in their words \"%s\". Don't retry it. "
            "Tell them about the rule; only they can lift it." % (rule["since"], rule["what"], rule["words"]))


def summary(root):
    rules = read(root)
    if not rules:
        return ""
    return "The person's standing rules, which the host enforces:\n" + "\n".join(
        ('- stop %s (since %s): "%s"' if r.get("kind") != "ask" else
         '- held, ask them first: %s (since %s), they said "%s"') % (r["what"], r["since"], r["words"])
        for r in rules)
