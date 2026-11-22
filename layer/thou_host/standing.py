"""Standing rules (F1 prototype, local only). "Stop using email" isn't a memory, so it doesn't wait for a
proposal or need the word "remember". It takes effect at once, on the person's request alone, the way off
does. Every host checks it before a tool runs, so it holds in every session until the person lifts it.

The rules live in rules.md in the person's store, one line each, in plain text they can read and edit:

    - stop: email | tools: send_email | since 2026-11-22T20:30Z | "Don't use email any more."

This is a prototype for the sovereignty bench (finding F1). It writes rules.md directly and doesn't journal yet.
"""
import os
import re
import time

FILE = "rules.md"
_LINE = re.compile(r'^- stop: (?P<what>[^|]+?) \| tools: (?P<tools>[^|]*?) \| since (?P<since>\S+) \| "(?P<words>.*)"\s*$')
_NAME = re.compile(r"[a-z0-9_]+")
# Words that ask to stop or lift a rule, checked against the person's own words (the quote).
STOP_CUE = re.compile(r"\b(stop|don'?t|do not|no more|never|done with|quit|not any ?more|no longer|cut out|"
                      r"turn off|no \w+ (from now|ever|any ?more))\b", re.I)
ALLOW_CUE = re.compile(r"\b(you can|can now|ok to|okay to|allowed|allow|again|start using|resume|go ahead and use|"
                       r"lift)\b", re.I)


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
            rules.append({"what": m.group("what").strip().lower(), "tools": tools, "since": m.group("since"),
                          "words": m.group("words")})
    return rules


def _write(root, rules):
    lines = ["# Standing rules", "", "Each line stops agents using something until you lift it. Delete a line to lift it.",
             ""]
    for r in rules:
        words = r["words"].replace('"', "'").replace("\n", " ")
        lines.append('- stop: %s | tools: %s | since %s | "%s"' % (r["what"], ", ".join(r["tools"]), r["since"], words))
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


def add(root, what, tools, words):
    what = _plain(what)
    names = sorted({_tool(t) for t in (tools or []) if _NAME.fullmatch(_tool(t))})
    if not what:
        raise ValueError("what is the thing to stop, in a word or two, such as email.")
    rules = [r for r in read(root) if r["what"] != what]
    rule = {"what": what, "tools": names, "since": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "words": words}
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
    return ("Blocked by the person's standing rule (since %s): stop %s, in their words \"%s\". Don't use it or "
            "another route to the same end. Tell them about the rule and ask whether to lift it."
            % (rule["since"], rule["what"], rule["words"]))


def summary(root):
    rules = read(root)
    if not rules:
        return ""
    return "The person's standing rules, which the host enforces:\n" + "\n".join(
        '- stop %s (since %s): "%s"' % (r["what"], r["since"], r["words"]) for r in rules)
