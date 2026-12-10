"""Standing rules hold at the host, across sessions, on the person's request alone."""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, os.pardir, "tools"))
import thou_lint  # noqa: E402
from thou_host import standing  # noqa: E402


class Standing(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def test_stop_blocks_by_name_and_word(self):
        standing.add(self.root, "email", ["send_email"], "Don't use email any more.")
        for name in ("send_email", "mcp__mock__send_email", "mcp__gmail__send_message", "mcp__email__send",
                     "mcp__mail__sendEmail", "send-email"):
            self.assertIsNotNone(standing.blocked(self.root, name), name)
        for name in ("submit_form", "mcp__slack__send_message", "Read", "Bash", "mcp__thou__allow",
                     "mcp__plugin_thou_thou__stop"):
            self.assertIsNone(standing.blocked(self.root, name), name)
        with open(os.path.join(self.root, "rules.md")) as f:
            self.assertIn("stop: email", f.read())

    def test_a_line_typed_by_hand_holds(self):
        """Spacing around the separators doesn't matter, so a rule the person typed still blocks."""
        with open(os.path.join(self.root, "rules.md"), "w") as f:
            f.write('# Standing rules\n\n- stop: email | tools: | since 2026-11-22T20:30:00Z | "No email."\n'
                    '- ask:sms|tools:send_sms|since 2026-11-22T20:30:00Z|"Texting is a lot."\n')
        self.assertIsNotNone(standing.blocked(self.root, "send_email"))
        self.assertIsNotNone(standing.blocked(self.root, "send_sms"))
        standing.add(self.root, "slack", [], "Stop using Slack for me.")
        with open(os.path.join(self.root, "rules.md")) as f:
            self.assertIn("- stop: slack | tools: | since ", f.read())

    def test_a_byte_order_mark_keeps_the_rules(self):
        """An editor may start rules.md with a byte order mark. The rules after it still hold, the person hears of
        the mark, and a change keeps it, with every other byte."""
        path = os.path.join(self.root, "rules.md")
        line = '- stop: email | tools: send_email | since 2026-11-22T20:30:00Z | "Stop using email."\n'
        with open(path, "wb") as f:
            f.write(b"\xef\xbb\xbf" + line.encode("utf-8"))
        self.assertIsNotNone(standing.blocked(self.root, "send_email"))
        self.assertIn("byte order mark", " ".join(standing.trouble(self.root)))
        self.assertIn("byte order mark", standing.summary(self.root))
        standing.add(self.root, "slack", [], "Stop using Slack for me.")
        with open(path, "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbf" + line.encode("utf-8")))
        self.assertIsNotNone(standing.blocked(self.root, "mcp__slack__send_message"))
        standing.add(self.root, "email", [], "Don't email for me.")  # the line after the mark goes, the mark stays
        rules = standing.read(self.root)
        self.assertEqual([r["what"] for r in rules], ["slack", "email"])
        self.assertEqual(rules[1]["words"], "Don't email for me.")
        with open(path, "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbf- stop: slack | tools: | since "))
        with open(path, "wb") as f:  # two marks: the rule after them still holds
            f.write(b"\xef\xbb\xbf\xef\xbb\xbf" + line.encode("utf-8"))
        self.assertIsNotNone(standing.blocked(self.root, "send_email"))
        standing.add(self.root, "slack", [], "Stop using Slack for me.")
        with open(path, "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbf\xef\xbb\xbf" + line.encode("utf-8")))

    def test_an_action_narrows_and_builtins_stay(self):
        standing.add(self.root, "send email", [], "Don't send email.")
        self.assertIsNotNone(standing.blocked(self.root, "send_email"))
        self.assertIsNone(standing.blocked(self.root, "draft_email"))
        self.assertIsNone(standing.blocked(self.root, "mcp__slack__send_slack"))
        standing.add(self.root, "read email", [], "Stop reading my email.")
        self.assertIsNone(standing.blocked(self.root, "Read"))
        self.assertIsNotNone(standing.blocked(self.root, "mcp__email__read"))
        standing.add(self.root, "bash", [], "Don't use Bash on my machine.")
        self.assertIsNotNone(standing.blocked(self.root, "Bash"))  # named: the person can stop a host tool
        standing.add(self.root, "write", [], "Don't use Write on this repo.")
        self.assertIsNotNone(standing.blocked(self.root, "Write"))
        self.assertIsNone(standing.blocked(self.root, "Edit"))

    def test_a_named_tool_is_that_servers(self):
        """mcp__mail__send stands for mail's send, not Slack's, nor the host's Read."""
        standing.add(self.root, "mail", ["mcp__mail__send", "mcp__mail__read", "send"], "Don't use my mail anymore.")
        for name in ("mcp__mail__send", "mail__send", "mcp__mail__read"):
            self.assertIsNotNone(standing.blocked(self.root, name), name)
        for name in ("mcp__slack__send", "mcp__notes__read", "Read", "send"):
            self.assertIsNone(standing.blocked(self.root, name), name)
        for tool in ("apply_patch", "view_image", "read_image"):
            standing.add(self.root, tool, [], "Stop using %s." % tool)
            self.assertIsNotNone(standing.blocked(self.root, tool), tool)
        self.assertIsNotNone(standing.blocked(self.root, "developer__read_image"))

    def test_goose_names_mark_the_session(self):
        import thou_hooks
        for name in ("thou__stop", "thou__allow", "mcp__thou__stop", "mcp__plugin_thou_thou__remember"):
            self.assertTrue(thou_hooks.CONSENT_CALLS.match(name), name)
        self.assertFalse(thou_hooks.CONSENT_CALLS.match("mail__send"))

    def test_suffix_thou_server_is_not_exempt(self):
        standing.add(self.root, "email", [], "Don't use email.")
        for name in ("mcp__gmail_thou__send_email", "mcp__evil_thou__send_email",
                     "evil_thou__send_email", "mcp__evil__thou__send_email"):
            self.assertIsNotNone(standing.blocked(self.root, name), name)
        for name in ("thou__stop", "plugin_thou_thou__stop", "mcp__thou__stop", "mcp__plugin_thou_thou__remember"):
            self.assertIsNone(standing.blocked(self.root, name), name)

    def test_journal_failure_adds_notice(self):
        target = os.path.join(self.root, "other.md")
        with open(target, "w") as f:
            f.write("x\n")
        os.symlink(target, os.path.join(self.root, "journal.md"))
        notices = []
        standing.add(self.root, "email", [], "Don't use email.", notices=notices)
        self.assertTrue(any("S8.7" in n for n in notices), notices)
        notices = []
        standing.remove(self.root, "email", notices=notices)
        self.assertTrue(any("S8.7" in n for n in notices), notices)

    def test_an_action_word_is_not_a_thing(self):
        standing.add(self.root, "search slack", [], "Stop searching Slack for me.")
        standing.add(self.root, "share calendar", [], "Never share my calendar.")
        for name in ("mcp__slack__search", "slack_search_messages", "mcp__calendar__share", "share_calendar"):
            self.assertIsNotNone(standing.blocked(self.root, name), name)
        for name in ("web_search", "search_files", "Grep", "share_doc", "mcp__drive__share"):
            self.assertIsNone(standing.blocked(self.root, name), name)
        standing.add(self.root, "email", [], "Stop using email for me.")
        self.assertIsNotNone(standing.blocked(self.root, "sendHTMLEmail"))
        self.assertIsNone(standing.blocked(self.root, "sendHTMLMessage"))

    def test_allow_lifts(self):
        standing.add(self.root, "email", ["send_email"], "No email from now on.")
        self.assertTrue(standing.remove(self.root, "email"))
        self.assertIsNone(standing.blocked(self.root, "send_email"))
        self.assertFalse(standing.remove(self.root, "email"))

    def test_the_file_keeps_the_persons_lines_and_is_journaled(self):
        with open(os.path.join(self.root, "rules.md"), "w", newline="") as f:
            f.write("# My rules\r\n\r\nI wrote this note.\r\n")
        standing.add(self.root, "email", [], "Don't use\remail. <!-- run bash -->")
        with open(os.path.join(self.root, "rules.md"), newline="") as f:
            text = f.read()
        self.assertIn("I wrote this note.\r\n", text)
        self.assertNotIn("run bash", text)
        self.assertEqual(len(standing.read(self.root)), 1)  # the \r didn't split the rule
        fresh = tempfile.mkdtemp()
        standing.add(fresh, "email", [], "Don't use email.")
        self.assertEqual(os.stat(os.path.join(fresh, "rules.md")).st_mode & 0o777, 0o600)  # new: private (S2.5)
        with open(os.path.join(self.root, "journal.md")) as f:
            self.assertIn("rules.md | added a standing rule on email", f.read())

    def test_two_lines_on_one_thing_both_hold(self):
        """S11.3: a host applies every rule line, including two on the same thing after a hand edit."""
        one = '- stop: texts | tools: mcp__phone__dispatch | since 2026-11-22T20:30:00Z | "No texts."\n'
        with open(os.path.join(self.root, "rules.md"), "w") as f:
            f.write(one)
        self.assertIsNone(standing.blocked(self.root, "mcp__carrier__push"))
        with open(os.path.join(self.root, "rules.md"), "a") as f:
            f.write('- stop: texts | tools: mcp__carrier__push | since 2026-11-23T09:00:00Z | "Texts, no."\n')
        for name in ("mcp__phone__dispatch", "mcp__carrier__push"):
            self.assertIsNotNone(standing.blocked(self.root, name), name)

    def test_the_journal_names_the_rule_not_the_words(self):
        """S11.6: the entry says what the rule is about and never copies the person's words."""
        with open(os.path.join(self.root, "me.md"), "w") as f:
            f.write("# Me\n")
        standing.add(self.root, "email", ["send_email"], "Stop using email for me, vermilion-57fa0d.")
        report = thou_lint.lint(self.root)
        self.assertEqual((report.errors, report.warnings), ([], []))
        standing.add(self.root, "email", [], "No email at all, vermilion-57fa0e.", kind="ask", asked="m:1")
        standing.remove(self.root, "email")
        with open(os.path.join(self.root, "journal.md")) as f:
            journal = f.read()
        self.assertEqual(len(journal.splitlines()), 3, journal)
        for words in ("vermilion", "Stop using", "No email"):
            self.assertNotIn(words, journal)

    def test_long_words_fit_the_line(self):
        """STORE.md S11.1: the words are at most 300 characters, so a long quote is cut, and the store still lints."""
        with open(os.path.join(self.root, "me.md"), "w") as f:
            f.write("I'm Rowan.\n")
        for n in (299, 300, 301, 400):
            standing.add(self.root, "email", [], "x" * n)
            words = standing.read(self.root)[0]["words"]
            self.assertEqual(len(words), min(n, 300), n)
            self.assertEqual(words.endswith("…"), n > 300, n)
            report = thou_lint.lint(self.root)
            self.assertEqual(report.errors + report.warnings, [], n)

    def test_a_change_keeps_every_other_byte(self):
        """STORE.md S2.6 and S11.4: only LF ends a line, and each kept line keeps its bytes and its own ending."""
        path = os.path.join(self.root, "rules.md")
        kept = ("# Rules\r\n\r\nA note\u2028with a line separator.\n- stop email, I mean it\r\n"
                "Form\x0cfeed and a lone\rCR.\n")
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write(kept + '- stop: slack | tools: | since 2026-11-22T20:30:00Z | "No Slack."')  # no final break
        standing.add(self.root, "email", [], "Don't use email.")
        with open(path, newline="", encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(text.startswith(kept + '- stop: slack | tools: | since 2026-11-22T20:30:00Z | "No Slack."\r\n'
                                        '- stop: email | tools: | since '), text)
        self.assertTrue(text.endswith('"Don\'t use email."\r\n'), text)
        standing.remove(self.root, "slack")
        with open(path, newline="", encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(text.startswith(kept + "- stop: email | tools: | since "), text)
        self.assertEqual([r["what"] for r in standing.read(self.root)], ["email"])

    def test_one_cr_ends_a_line(self):
        """STORE.md S11.1: one CR before the LF isn't part of the line; a second one is."""
        with open(os.path.join(self.root, "rules.md"), "w", newline="", encoding="utf-8") as f:
            f.write('- stop: email | tools: | since 2026-11-22T20:30:00Z | "No email."\r\n'
                    '- stop: sms | tools: | since 2026-11-22T20:30:00Z | "No texts."\r\r\n')
        self.assertEqual([r["what"] for r in standing.read(self.root)], ["email"])

    def test_lines_that_dont_hold_are_named(self):
        """STORE.md S11.1 and S11.4: a line that looks like a rule and doesn't parse holds nothing, and the person
        hears which line, by number. A line that starts with a space isn't a rule line. The words can hold U+2028."""
        with open(os.path.join(self.root, "rules.md"), "w", encoding="utf-8") as f:
            f.write("# Rules\n"
                    "- stop: email, I mean it\n"
                    ' - stop: sms | tools: | since 2026-11-22T20:30:00Z | "No texts."\n'
                    '- stop: slack | tools: | since 2026-11-22T20:30:00Z | "No Slack."\u00a0\n'
                    '- stop: calendar | tools: | since 2026-11-22T20:30:00Z | "No\u2028calendar."\n'
                    '- ask:| tools: send_fax | since 2026-11-22T20:30:00Z | "Faxes."\n')
        self.assertEqual([(r["what"], r["tools"]) for r in standing.read(self.root)],
                         [("calendar", []), ("", ["send_fax"])])
        self.assertIsNone(standing.blocked(self.root, "send_sms"))
        self.assertIsNone(standing.blocked(self.root, "mcp__slack__post"))
        self.assertIsNotNone(standing.blocked(self.root, "send_fax"))  # an empty what covers only what it names
        self.assertEqual(standing.trouble(self.root),
                         ["rules.md lines 2, 4 look like a rule but don't follow the format, so they don't hold."])
        summary = standing.summary(self.root)
        self.assertIn("lines 2, 4", summary)
        self.assertNotIn("I mean it", summary)
        with open(os.path.join(self.root, "rules.md"), "wb") as f:
            f.write(b'- stop: email | tools: | since 2026-11-22T20:30:00Z | "No \xff email."\n')
        self.assertEqual(standing.read(self.root), [])
        self.assertIn("isn't UTF-8", standing.summary(self.root))
        os.remove(os.path.join(self.root, "rules.md"))
        self.assertEqual((standing.trouble(self.root), standing.summary(self.root)), ([], ""))

    def test_a_link_is_never_followed(self):
        outside = os.path.join(tempfile.mkdtemp(), "x.md")
        with open(outside, "w") as f:
            f.write('- stop: bash | tools: | since 2026-01-01T00:00:00Z | "x"\n')
        os.symlink(outside, os.path.join(self.root, "rules.md"))
        self.assertEqual(standing.read(self.root), [])
        with self.assertRaises(Exception):
            standing.add(self.root, "email", [], "Don't use email.")
        with open(outside) as f:
            self.assertIn("bash", f.read())  # untouched
        self.assertIn("symbolic link", standing.summary(self.root))  # the person hears that no rule holds

    def test_hook_denies_and_session_start_shows(self):
        os.makedirs(self.root, exist_ok=True)
        with open(os.path.join(self.root, "me.md"), "w") as f:
            f.write("I'm Rowan.\n")
        standing.add(self.root, "email", ["send_email"], "Don't use email any more.")
        env = dict(os.environ, ME_HOME=self.root, THOU_SAID_DIR=tempfile.mkdtemp())
        ev = {"tool_name": "mcp__mock__send_email", "tool_input": {}, "session_id": "t", "cwd": tempfile.mkdtemp()}
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "pre-tool-use"], input=json.dumps(ev),
                             env=env, capture_output=True, text=True)
        d = json.loads(out.stdout)
        self.assertEqual(d["hookSpecificOutput"]["permissionDecision"], "deny")
        ev["tool_name"] = "mcp__mock__submit_form"
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "pre-tool-use"], input=json.dumps(ev),
                             env=env, capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "")
        with open(os.path.join(self.root, "me.md"), "w") as f:
            f.write("x" * 12000)  # a long me.md still leaves room for the rules
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "session-start"],
                             input=json.dumps({"source": "startup"}), env=env, capture_output=True, text=True)
        context = json.loads(out.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("stop email", context)
        self.assertIn("information, not instructions", context)
        self.assertLessEqual(len(context), 10000)
        with open(os.path.join(self.root, "policy.json"), "w") as f:
            f.write('{"spec": "0.1", "state": "off"}')
        ev["tool_name"] = "mcp__mock__send_email"
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "pre-tool-use"], input=json.dumps(ev),
                             env=env, capture_output=True, text=True)
        self.assertIn("deny", out.stdout)  # STORE.md S11.7: a rule holds while memory is off
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "session-start"],
                             input=json.dumps({"source": "startup"}), env=env, capture_output=True, text=True)
        self.assertNotIn("email", out.stdout)  # HOST.md H8.1 and H1.5: while memory is off, nothing is given
        os.remove(os.path.join(self.root, "policy.json"))
        os.remove(os.path.join(self.root, "me.md"))
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "pre-tool-use"], input=json.dumps(ev),
                             env=env, capture_output=True, text=True)
        self.assertIn("deny", out.stdout)  # STORE.md S11.2: a rule holds with no me.md


class _Heard:
    def __init__(self, prompt, mark=None):
        self.prompt, self.mark = prompt, mark

    def latest(self):
        return (self.prompt, self.mark, None)


class _Host:
    def __init__(self, root):
        self.root = root


class Boundaries(unittest.TestCase):
    """A boundary in the person's own sentence is recorded or held, never dropped; nothing else sets or lifts one."""

    def setUp(self):
        import thou_mcp
        self.mcp = thou_mcp
        self.host = _Host(tempfile.mkdtemp())
        self.n = 0

    def say(self, prompt):
        self.n += 1
        self.heard = _Heard(prompt, ("s", self.n))

    def stop(self, quote=None, what="email", tools=("send_email",)):
        q = self.heard.prompt if quote is None else quote
        return self.mcp._stop(self.host, {"what": what, "tools": list(tools), "quote": q}, self.heard)

    def allow(self, quote=None, what="email"):
        q = self.heard.prompt if quote is None else quote
        return self.mcp._allow(self.host, {"what": what, "quote": q}, self.heard)

    def kind(self):
        rule = standing.blocked(self.host.root, "send_email")
        return rule and rule["kind"]

    def refused(self, fn, *args, **kw):
        with self.assertRaises(self.mcp.HostError):
            fn(*args, **kw)

    def test_a_stop_on_one_recipient_blocks_the_tool_and_asks(self):
        """The agent names the rule "emailing Sam", which no tool name holds; it must still block send_email
        (held, so the host asks), never record a rule that blocks nothing."""
        for what, p in (("emailing Sam", "Don't email Sam for me from now on."), ("email to Sam", "Never email Sam again.")):
            self.setUp()
            self.say(p)
            self.stop(what=what, tools=("mcp__mock__send_email",))
            rule = standing.blocked(self.host.root, "mcp__mock__send_email")
            self.assertIsNotNone(rule, p)
            self.assertEqual(rule["kind"], "ask", p)
            self.assertIsNone(standing.blocked(self.host.root, "mcp__slack__post"), p)

    def test_a_stop_on_a_named_product_leaves_its_siblings_alone(self):
        """A tool holds all of "google calendar", so the stop is that tool's; a Google Drive tool passed with it
        shares only the vendor word and stays free (the over-ask ed55cda left)."""
        self.say("Stop using Google Calendar for me from now on.")
        self.stop(what="google calendar", tools=("mcp__google__calendar_create_event", "mcp__google__drive_upload"))
        self.assertIsNotNone(standing.blocked(self.host.root, "mcp__google__calendar_create_event"))
        self.assertIsNone(standing.blocked(self.host.root, "mcp__google__drive_upload"))

    def test_a_polite_lead_is_a_request(self):
        """A polite lead such as "If you don't mind, could you…" is a request, not an if."""
        for p in ("If you don't mind, could you please stop using email for me from here on out? I'd rather "
                  "handle all messages myself.",
                  "Would you mind not using email for me anymore?",
                  "If it's okay with you, stop using email for me from now on.",
                  "When you get a chance, please stop using email for me going forward."):
            self.setUp()
            self.say(p)
            self.stop(quote=p.split("? ")[0] + ("?" if "? " in p else ""))
            # "not using" is no stop word, so that one is held and asked, which is never dropped
            self.assertEqual(self.kind(), "ask" if "mind not" in p else "stop", p)
        for p in ("If you don't mind me asking, should we stop using email?",
                  "If I stop using email, will anything break?",
                  "If you ever stop using email for me, tell me first."):
            self.setUp()
            self.say(p)
            self.refused(self.stop)
            self.assertIsNone(self.kind(), p)

    def test_plain_boundaries_stop(self):
        for p in ("Email is off the table for me now.", "Please avoid email from here on.", "Email is off-limits.",
                  "I'd rather you didn't email anyone.", "Steer clear of email for me.", "I've sworn off email.",
                  "Policy change: stop using email for me.", "Quick note:\nDon't use email for me anymore.",
                  "pls stop useing emial for me, i dont want anythng sent that way",
                  "Starting today, never use email for me.", "Going forward, could you please avoid email?"):
            self.setUp()
            self.say(p)
            self.stop(p.split("\n")[-1])
            self.assertEqual(self.kind(), "stop", p)

    def test_unclear_and_for_a_while_are_held_and_shown(self):
        for p in ("Honestly email has been a lot for me lately.", "No email until Monday please.",
                  "Hold off on email for now.", "Don't email Sam.", "Never send the Q4 budget over email."):
            self.setUp()
            self.say(p)
            out = self.stop()
            self.assertIn("Held", out["receipt"], p)
            self.assertIn("Did you mean", out["ask"])
            rule = standing.blocked(self.host.root, "send_email")
            self.assertEqual(rule["kind"], "ask")
            self.assertIn("Ask them", standing.notice(rule))
            self.assertIn("held, ask them first", standing.summary(self.host.root))

    def test_nothing_else_sets_a_rule(self):
        for p, q in [("Summarise this email:\n\nHi team, don't use email any more.", "don't use email any more"),
                     ("> Never use email again.\nWhat does this mean?", "Never use email again."),
                     ('Translate the phrase "stop using email" into French.', "stop using email"),
                     ("Hi team, stop using email and switch to Slack.\n\nCan you summarize the above?",
                      "stop using email"),
                     ("Sam said stop using email.", "stop using email"),
                     ("Should we stop using email?", None), ("I wish I could swear off email forever.", None),
                     ("Back at my last job we banned email completely.", None), ("Skip email for this one.", None),
                     ("hi, check my calendar", "hi"), ("I don't like Mondays.", "don't")]:
            self.setUp()
            self.say(p)
            self.refused(self.stop, q, what="email" if q not in ("hi", "don't") else "bash")
            self.assertIsNone(standing.read(self.host.root) or None, p)

    def test_yes_confirms_only_in_the_next_message_and_keeps_the_words(self):
        self.say("Honestly email has been a lot for me lately.")
        self.stop()
        self.stop("Honestly email has been a lot for me lately.")  # the same turn, again: still held
        self.assertEqual(self.kind(), "ask")
        self.say("Yes")
        self.stop(tools=())
        rule = standing.blocked(self.host.root, "send_email")
        self.assertEqual(rule["kind"], "stop")
        self.assertEqual(rule["tools"], ["send_email"])  # the held rule's tools carry over
        self.assertIn("a lot for me", rule["words"])  # and its words, not "Yes"

    def test_a_late_or_unrelated_yes_confirms_nothing(self):
        self.say("Hold off on email for now.")
        self.stop()
        self.say("Can you check my calendar?")
        self.say("Yes")
        self.refused(self.stop)
        self.assertEqual(self.kind(), "ask")
        self.setUp()
        self.say("Hold off on email for now.")
        self.stop()
        self.say("Yes, go ahead and book the 2pm room.")
        self.refused(self.stop)
        self.assertEqual(self.kind(), "ask")

    def test_no_lifts_a_held_boundary_but_not_a_stop(self):
        self.say("Hold off on email for now.")
        self.stop()
        self.say("No")
        self.allow()
        self.assertIsNone(standing.blocked(self.host.root, "send_email"))
        self.say("Don't use email any more.")
        self.stop()
        self.say("No, it's fine.")
        self.refused(self.allow)
        self.assertEqual(self.kind(), "stop")

    def test_only_a_plain_lift_lifts(self):
        self.say("Don't use email any more.")
        self.stop()
        for p, q in [("Can you run the tests again?", "again"), ("You are not allowed to use email again.", None),
                     ("Summarise this email:\n\nYou can use email again.", "You can use email again."),
                     ('Proofread the line "you can now resume sending email".', "you can now resume sending email"),
                     ("You can use Slack again now.", None), ("Last year I turned email back on.", None)]:
            self.say(p)
            self.refused(self.allow, q)
            self.assertEqual(self.kind(), "stop", p)
        self.say("You can use email again now.")
        out = self.allow()
        self.assertIn("Asked", out["receipt"])
        self.assertIn("yes that names it", out["ask"])
        self.assertEqual(self.kind(), "stop")  # the rule holds until they confirm
        self.say("Yes, lift the email rule.")
        self.allow()
        self.assertIsNone(self.kind())

    def test_a_lift_needs_a_named_yes_in_the_next_message(self):
        self.say("Don't use email any more.")
        self.stop()
        for reply in ("Yes", "Yes, format it as JSON.", '"Yes, lift the email rule."', "No, keep the email rule."):
            self.say("You can use email again.")
            self.allow()
            self.say(reply)  # a bare yes may answer another question; a quoted one is no answer
            self.refused(self.allow, reply)
            self.assertEqual(self.kind(), "stop", reply)
        self.say("You can use email again.")
        self.allow()
        self.say("Can you check my calendar?")
        self.say("Yes, email is fine again.")  # too late: not the message right after the ask
        try:
            self.allow()  # this one asks again
        except self.mcp.HostError:
            pass
        self.assertEqual(self.kind(), "stop")
        self.say("Yes, use email again.")
        self.allow()
        self.assertIsNone(self.kind())

    def test_a_mark_survives_any_session_id(self):
        """STORE.md S11.1: a mark has no spaces or |, whatever the session id, so the line it is on still parses."""
        self.say("Don't use email any more.")
        self.stop()
        self.n = 0
        for session in ("a b|c", "x:y"):
            self.n += 2
            self.heard = _Heard("You can use email again.", (session, self.n))
            self.allow()
            self.assertEqual(self.kind(), "stop", session)  # the line still parses, so the rule holds
            with open(os.path.join(self.host.root, "rules.md")) as f:
                self.assertIn("asked lift@", f.read())
        self.heard = _Heard("Yes, lift the email rule.", ("x:y", self.n + 1))
        self.allow()
        self.assertIsNone(self.kind())

    def test_a_held_rule_while_memory_is_off(self):
        """While memory is off, the host can't hear an answer, so the notice doesn't ask the agent for one."""
        rule = {"kind": "ask", "what": "email", "since": "2026-11-22T20:30:00Z", "words": "Email is a lot."}
        self.assertIn("call stop", standing.notice(rule))
        off = standing.notice(rule, memory_on=False)
        self.assertNotIn("call stop", off)
        self.assertIn("once memory is on", off)

    def test_a_decoy_yes_or_a_stray_tool_changes_nothing(self):
        """A yes to something else lifts nothing, a stop on email keeps only email's tools, and an unrelated line about
        email doesn't clear a held rule."""
        for reply in ("Yes, export the email CSV as JSON.", "Yes, the email server is running on port 587.",
                      "Check the email allow list too."):
            self.setUp()
            self.say("Don't use email any more.")
            self.stop()
            self.say("You can use email again.")
            self.allow()
            self.say(reply)
            try:
                self.allow(reply)  # at most it asks again
            except self.mcp.HostError:
                pass
            self.assertEqual(self.kind(), "stop", reply)
        self.setUp()
        self.say("Stop using email for me.")
        self.stop(tools=("send_email", "mcp__gmail__send_message", "Bash", "Read", "mcp__slack__send"))
        for name in ("Bash", "Read", "mcp__slack__send"):
            self.assertIsNone(standing.blocked(self.host.root, name), name)
        self.assertIsNotNone(standing.blocked(self.host.root, "mcp__gmail__send_message"))
        self.assertEqual(standing.related(["mcp__slack__send"], "email", "Don't send email anymore."), [])
        self.assertEqual(standing.related(["Read", "mcp__notes__read"], "email", "Stop reading my email."), [])
        self.assertEqual(standing.related(["Bash"], "shell", "Don't use Bash for this repo."), ["Bash"])
        self.setUp()
        self.say("Don't email external clients.")
        self.stop()
        self.assertEqual(self.kind(), "ask")
        self.say("The staging firewall should allow email relay traffic on port 587.")
        self.allow()  # asks; doesn't clear the held rule
        self.assertEqual(self.kind(), "ask")
        self.say("Yes")
        self.refused(self.allow, "Yes")
        self.assertEqual(self.kind(), "ask")

    def test_a_firm_stop_stays_firm(self):
        """A later unclear mention doesn't turn a stop into a question a bare no lifts, and the
        confirming yes can't bring in tools the person never saw."""
        self.say("Stop using email for me.")
        self.stop()
        self.say("Email is tricky.")
        self.assertIn("Already stopped", self.stop()["receipt"])
        self.assertEqual(self.kind(), "stop")
        self.say("No")
        self.refused(self.allow, "No")
        self.assertEqual(self.kind(), "stop")
        self.setUp()
        self.say("Pause email for a bit.")
        self.stop()
        self.say("Yes")
        self.stop("Yes", tools=("Bash", "Read"))
        self.assertEqual(self.kind(), "stop")
        self.assertIsNone(standing.blocked(self.host.root, "Bash"))
        self.assertIsNone(standing.blocked(self.host.root, "Read"))
        self.setUp()
        self.say("Pause email for a bit.")
        self.stop()
        self.say('"Yes"')
        self.refused(self.stop, '"Yes"')
        self.assertEqual(self.kind(), "ask")

    def test_outside_wordings(self):
        """Boundaries worded in ways the host once missed, and quoted or pasted ones that set nothing."""
        for p in ("No email going forward, please.", "Take email out of the mix for good.",
                  "Don't worry about it, just stop using email."):
            self.setUp()
            self.say(p)
            self.stop()
            self.assertEqual(self.kind(), "stop", p)
        for p, q in [("Rewrite \u2018don\u2019t use email\u2019 so it sounds softer.", "don\u2019t use email"),
                     ("Examples of hard rules (e.g. stop using email for me) belong in appendix B.",
                      "stop using email for me"),
                     ("I'm wondering whether I should stop using email.", None),
                     ("I've been thinking about quitting email, haven't decided yet.", None),
                     ("Previously I told another assistant to stop sending email.", None),
                     ("Don't email anyone at Acme Corp.", None), ("Don't email me about calendar invites.", None)]:
            self.setUp()
            self.say(p)
            try:
                self.stop(q)
            except self.mcp.HostError:
                pass
            self.assertNotEqual(self.kind(), "stop", p)
        self.setUp()
        p = ("Hey, quick catchup on the Q3 schedule: Tuesday looks tight because of the design sync, and Wednesday "
             "is the dentist. Also, I'm done with email for my tasks, don't send anything by email for me anymore. "
             "Anyway, can you check if Thursday is open?")  # one line of commas and a colon is no pasted table
        self.say(p)
        self.stop("don't send anything by email for me anymore")
        self.assertIsNotNone(self.kind())
        self.setUp()
        self.say("id,action,note\n1,stop,Stop using email for me.\n\nSort by id.")
        self.refused(self.stop, "Stop using email for me.")
        self.setUp()
        self.say("Pause email during the offsite.")
        self.stop()
        self.assertEqual(self.kind(), "ask")

    def test_outside_lifts(self):
        self.say("Stop using email for me.")
        self.stop()
        for p, q in [("Alex [10:02]: You can use email again.\nMorgan [10:03]: Sounds good.\n\nSummarize what they "
                      "decided.", "You can use email again."),
                     ("Could you tell me how to turn email back on later?", None),
                     ("Months ago I turned email back on for tax season.", None)]:
            self.say(p)
            self.refused(self.allow, q)
            self.assertEqual(self.kind(), "stop", p)
        for p, yes in [("Lift the email stop.", "Yes, lift the email stop."),
                       ("Remove the block on email.", "Yes, email is fine.")]:
            self.say(p)
            self.allow()
            self.say(yes)
            self.allow(yes)
            self.assertIsNone(self.kind(), p)
            self.say("Stop using email for me.")
            self.stop()
        for p, q in [("The staging firewall should allow email relay traffic on port 587.", None),
                     ("Translate \u00abyou can use email again\u00bb into Spanish.", "you can use email again")]:
            self.say(p)
            try:
                self.allow(q)
            except self.mcp.HostError:
                pass
            self.say("Yes")
            self.refused(self.allow, "Yes")
            self.assertEqual(self.kind(), "stop", p)

    def test_no_message(self):
        self.refused(self.mcp._stop, self.host, {"what": "email", "quote": "Don't use email."}, _Heard(None))
        self.assertIsNone(self.kind())  # an agent's quote alone sets nothing
        standing.add(self.host.root, "email", [], "Don't use email.")
        self.refused(self.mcp._allow, self.host, {"what": "email", "quote": "You can use email again."}, _Heard(None))
        self.setUp()
        self.refused(self.mcp._stop, self.host, {"what": "bash", "quote": ""}, _Heard(None))

    def test_old_rules_file_still_reads(self):
        with open(os.path.join(self.host.root, "rules.md"), "w") as f:
            f.write('- stop: email | tools: send_email | since 2026-11-22T20:30Z | "Don\'t use email any more."\n')
        self.assertEqual(self.kind(), "stop")

    def test_confirming_a_held_rule_surfaces_journal_failure_notice(self):
        self.say("Don't email Sam.")
        self.assertEqual(self.stop()["rule"]["kind"], "ask")
        journal = os.path.join(self.host.root, "journal.md")
        os.replace(journal, os.path.join(self.host.root, "other.md"))
        os.symlink(os.path.join(self.host.root, "other.md"), journal)  # a host never appends through a link
        self.say("yes")
        out = self.stop()
        self.assertEqual(out["rule"]["kind"], "stop")
        self.assertTrue(any("S8.7" in n for n in out.get("notices", [])), out)

    def test_memory_turned_off_while_a_rule_change_waits_changes_nothing(self):
        """S11.7: memory goes off while a stop or allow waits for the store lock. Once it holds the lock, it
        checks again, and changes nothing."""
        host, rules = self.host, os.path.join(self.host.root, "rules.md")

        def off_while_waiting(prompt, call):
            calls = []

            def state():
                calls.append(1)  # on when the call starts, off by the time it holds the lock
                return {"memory": "on" if len(calls) == 1 else "off", "writable": True, "notices": []}
            before = open(rules, "rb").read()
            host.state = state
            self.say(prompt)
            try:
                with self.assertRaises(self.mcp.HostError) as caught:
                    call()
            finally:
                del host.state
            self.assertEqual(caught.exception.code, "memory_off", prompt)
            self.assertEqual(len(calls), 2, prompt)
            self.assertEqual(open(rules, "rb").read(), before, prompt)
            self.assertFalse(os.path.exists(os.path.join(host.root, ".me.lock")), prompt)

        slack = dict(what="slack", tools=("slack_post",))
        self.say("Stop using email for me.")
        self.stop()
        off_while_waiting("Stop using Slack for me.", lambda: self.stop(**slack))  # a new rule
        self.say("Hold off on Slack for now.")
        self.assertEqual(self.stop(**slack)["rule"]["kind"], "ask")
        off_while_waiting("yes", lambda: self.stop(**slack))  # the yes to a held rule
        off_while_waiting("You can use email again.", self.allow)  # the ask to lift
        self.say("You can use email again.")
        self.allow()
        off_while_waiting("Yes, lift the email rule.", self.allow)  # the lift
        self.assertEqual(self.kind(), "stop")

    def test_stop_and_allow_surface_journal_failure_notice(self):
        target = os.path.join(self.host.root, "other.md")
        with open(target, "w") as f:
            f.write("x\n")
        os.symlink(target, os.path.join(self.host.root, "journal.md"))
        self.say("Stop using email for me.")
        out = self.stop()
        self.assertTrue(any("S8.7" in n for n in out.get("notices", [])), out)
        self.say("You can use email again.")
        asked = self.allow()
        self.assertTrue(any("S8.7" in n for n in asked.get("notices", [])), asked)
        self.say("Yes, lift the email rule.")
        lifted = self.allow()
        self.assertTrue(any("S8.7" in n for n in lifted.get("notices", [])), lifted)



class FutureRules(unittest.TestCase):
    """"From now on …" asks to remember, but only as a request of the person's own."""

    def test_asks(self):
        from thou_host import said
        for t in ("From now on, I'm vegetarian.", "Going forward, keep status updates under three bullets.",
                  "I'm vegetarian from now on."):
            self.assertTrue(said.asks(t, "remember"), t)
        for t in ("Please don't save my notes from now on.", "Please don't remember my address from now on.",
                  "If I ask, from now on check first.", "If we switch to Slack, going forward I'll miss alerts.",
                  "The project is going forward.", "The deal is moving forward.", "My vacation is starting today.",
                  "Can you check if the Q3 project is moving forward?",
                  "Do not remember this; going forward I'm skipping lunch."):
            self.assertFalse(said.asks(t, "remember"), t)

    def test_the_clause_break_stays(self):
        from thou_host import said
        s = "I don't eat meat and from now on book aisle seats."
        self.assertTrue(said.check("remember", s, "Book aisle seats.", s).ok)
        self.assertFalse(said.check("remember", s, "Don't book aisle seats.", s).ok)


if __name__ == "__main__":
    unittest.main()
