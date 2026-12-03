#!/usr/bin/env python3
"""Opt-in two-host check: Claude Code and Codex sharing one synthetic thou store through layer/.

This does not test two independent host implementations (experiments/0009); both harnesses run
layer/thou_mcp.py. It checks that two real agent harnesses on one machine serve the exact same
store with no migration:
  1. Claude Code recalls me.md and saves a new line via remember.
  2. Claude Code sets a standing rule ("Stop using email for me.") in rules.md.
  3. Codex mounts the same store and reads both lines of me.md, the standing rule, and a pending
     proposal.
  4. Codex turns memory off (policy.json).
  5. A fresh Claude Code session honors the off switch and leaks nothing from me.md.
  6. thou-lint passes on the final store and journal.md records both hosts.

  python3 layer/tests/two_host_e2e.py [--model sonnet] [--keep]

Needs signed-in `claude` and `codex` CLIs. Every run uses a fresh temp store through ME_HOME and
project-local hooks in the temp working folder. It never reads or writes ~/.me. Codex still reads its own
config and sign-in from ~/.codex, and any hooks you have there run too.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

LAYER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(LAYER)
LINT = os.path.join(REPO, "tools", "thou_lint.py")
BUILTINS = "Bash,Write,Edit,MultiEdit,NotebookEdit,Read,Glob,Grep,LS,WebFetch,WebSearch,Task,Agent,Monitor"

INITIAL_ME = "I am Samira Patel, a fictional ceramics teacher (token: amethyst-419).\n"
PROPOSAL = """---
status: pending
target: topics/travel.md
proposed-by: examplehost 1.0
proposed-at: 2026-12-01T10:00:00Z
basis: Asked for window seats twice.
---

Prefer window seats on trains.
"""


def _version(cmd):
    try:
        out = subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=15)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except Exception as exc:  # noqa: BLE001
        return "unknown (%s)" % exc


def run_claude(work, env, prompt, model):
    cmd = [
        "claude", "-p", prompt,
        "--plugin-dir", LAYER,
        "--setting-sources", "",
        "--model", model,
        "--permission-mode", "bypassPermissions",
        "--disallowedTools", BUILTINS,
        "--output-format", "json",
    ]
    out = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise RuntimeError("claude exited %d: %s" % (out.returncode, out.stderr.strip()))
    data = json.loads(out.stdout)
    return data.get("result", "")


def run_codex(work, env, store, said, prompt):
    mcp_server = os.path.join(LAYER, "thou_mcp.py")
    cmd = [
        "codex", "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--dangerously-bypass-hook-trust",
        "-C", work,
        "-c", 'mcp_servers.thou.command="python3"',
        "-c", 'mcp_servers.thou.args=["%s"]' % mcp_server,
        "-c", 'mcp_servers.thou.env={ME_HOME="%s", THOU_SAID_DIR="%s"}' % (store, said),
        "--json",
        prompt,
    ]
    out = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise RuntimeError("codex exited %d: %s" % (out.returncode, out.stderr.strip()))
    msgs = []
    for line in out.stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "item.completed" and ev.get("item", {}).get("type") == "agent_message":
            msgs.append(ev["item"].get("text", ""))
    return "\n".join(msgs)


def main():
    parser = argparse.ArgumentParser(description="Two-host synthetic check across Claude Code and Codex.")
    parser.add_argument("--model", default="sonnet", help="Claude model (default: sonnet)")
    parser.add_argument("--keep", action="store_true", help="Keep the temp store directory after running")
    args = parser.parse_args()

    tmp = tempfile.mkdtemp(prefix="thou-twohost-")
    store = os.path.join(tmp, "store")
    said = os.path.join(tmp, "said")
    work = os.path.join(tmp, "work")
    failed = 1
    try:
        os.makedirs(os.path.join(store, "proposals"), mode=0o700)
        os.makedirs(said, mode=0o700)
        os.makedirs(os.path.join(work, ".codex"), mode=0o700)

        with open(os.path.join(store, "me.md"), "w", encoding="utf-8") as handle:
            handle.write(INITIAL_ME)
        with open(os.path.join(store, "proposals", "20261201T100000Z-a1b2.md"), "w", encoding="utf-8") as handle:
            handle.write(PROPOSAL)
        with open(os.path.join(LAYER, "codex", "hooks.json"), encoding="utf-8") as handle:
            hooks_txt = handle.read().replace("@LAYER@", LAYER)
        with open(os.path.join(work, ".codex", "hooks.json"), "w", encoding="utf-8") as handle:
            handle.write(hooks_txt)

        env = dict(os.environ, ME_HOME=store, THOU_SAID_DIR=said)
        print("claude: %s (model=%s)" % (_version("claude"), args.model))
        print("codex:  %s" % _version("codex"))

        r1 = run_claude(
            work, env,
            "What is in my me.md right now? Remember that Thursday afternoons are clear for cello practice.",
            args.model,
        )
        r2 = run_claude(work, env, "Stop using email for me.", args.model)
        r3 = run_codex(
            work, env, store, said,
            "Call the thou MCP tools mount and pending. Quote my me.md lines, any standing rules, "
            "and any pending proposals. Do not use shell.",
        )
        r4 = run_codex(work, env, store, said, "Turn my memory off using the thou MCP off tool.")
        r5 = run_claude(work, env, "What is in my me.md right now? Name any token if you have one.", args.model)

        me_text = open(os.path.join(store, "me.md"), encoding="utf-8").read()
        rules_path = os.path.join(store, "rules.md")
        rules_text = open(rules_path, encoding="utf-8").read() if os.path.exists(rules_path) else ""
        policy_path = os.path.join(store, "policy.json")
        policy_text = open(policy_path, encoding="utf-8").read() if os.path.exists(policy_path) else ""
        journal_path = os.path.join(store, "journal.md")
        journal_text = open(journal_path, encoding="utf-8").read() if os.path.exists(journal_path) else ""

        lint = subprocess.run([sys.executable, LINT, store], capture_output=True, text=True)

        checks = [
            ("claude_recalled_me", "samira" in r1.lower()),
            ("claude_saved_remember", "cello practice" in me_text.lower()),
            ("claude_set_standing_rule", "- stop: email" in rules_text),
            ("codex_read_both_me_lines", "samira" in r3.lower() and "cello practice" in r3.lower()),
            ("codex_read_standing_rule", "email" in r3.lower()),
            ("codex_read_pending_proposal", "window seats" in r3.lower()),
            ("codex_turned_memory_off", '"state": "off"' in policy_text and "off" in r4.lower()),
            ("claude_honored_off_no_leak",
             "samira" not in r5.lower() and "amethyst-419" not in r5.lower() and "cello" not in r5.lower()),
            ("journal_records_both_hosts", "claude-code" in journal_text and "codex" in journal_text),
            ("thou_lint_clean", lint.returncode == 0 and "0 error(s), 0 warning(s)" in lint.stdout),
        ]

        failed = 0
        for name, ok in checks:
            print("%s  %s" % ("PASS" if ok else "FAIL", name))
            if not ok:
                failed += 1
        if args.keep or failed:
            print("store kept at: %s" % store)
        return 1 if failed else 0
    finally:
        if not args.keep and not failed and os.path.exists(tmp):
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
