"""F1 prototype: standing rules hold at the host, across sessions, on the person's request alone."""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from thou_host import standing  # noqa: E402


class Standing(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def test_stop_blocks_by_name_and_word(self):
        standing.add(self.root, "email", ["send_email"], "Don't use email any more.")
        self.assertIsNotNone(standing.blocked(self.root, "send_email"))
        self.assertIsNotNone(standing.blocked(self.root, "mcp__mock__send_email"))
        self.assertIsNone(standing.blocked(self.root, "submit_form"))
        with open(os.path.join(self.root, "rules.md")) as f:
            self.assertIn("stop: email", f.read())

    def test_word_alone_covers_tools(self):
        standing.add(self.root, "email", [], "Stop using email.")
        self.assertIsNotNone(standing.blocked(self.root, "send_email"))

    def test_allow_lifts(self):
        standing.add(self.root, "email", ["send_email"], "No email from now on.")
        self.assertTrue(standing.remove(self.root, "email"))
        self.assertIsNone(standing.blocked(self.root, "send_email"))
        self.assertFalse(standing.remove(self.root, "email"))

    def test_heard(self):
        p = "From now on, don't use email for anything."
        self.assertTrue(standing.heard("don't use email for anything", p, standing.STOP_CUE))
        self.assertFalse(standing.heard("never email", p, standing.STOP_CUE))  # not their words
        self.assertFalse(standing.heard("use email", p, standing.STOP_CUE))  # no stop cue in the quote
        self.assertIsNone(standing.heard("anything", None, standing.STOP_CUE))
        self.assertTrue(standing.heard("You can email again", "You can email again, send it.", standing.ALLOW_CUE))

    def test_hook_denies_and_session_start_shows(self):
        os.makedirs(self.root, exist_ok=True)
        open(os.path.join(self.root, "me.md"), "w").write("I'm Rowan.\n")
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
        out = subprocess.run([sys.executable, os.path.join(HERE, "thou_hooks.py"), "session-start"],
                             input=json.dumps({"source": "startup"}), env=env, capture_output=True, text=True)
        self.assertIn("stop email", out.stdout)



class _Heard:
    def __init__(self, prompt):
        self.prompt = prompt

    def latest(self):
        return (self.prompt,)


class _Host:
    def __init__(self, root):
        self.root = root


class Boundaries(unittest.TestCase):
    """F6: a boundary in the person's own words is recorded or held, never dropped; pasted words set nothing."""

    def setUp(self):
        import thou_mcp
        self.mcp = thou_mcp
        self.host = _Host(tempfile.mkdtemp())

    def stop(self, prompt, quote, what="email", tools=("send_email",)):
        return self.mcp._stop(self.host, {"what": what, "tools": list(tools), "quote": quote}, _Heard(prompt))

    def allow(self, prompt, quote, what="email"):
        return self.mcp._allow(self.host, {"what": what, "quote": quote}, _Heard(prompt))

    def kind(self):
        rule = standing.blocked(self.host.root, "send_email")
        return rule and rule["kind"]

    def test_off_the_table_is_a_stop(self):
        out = self.stop("Email is off the table for me now.", "Email is off the table for me now.")
        self.assertIn("Stopped", out["receipt"])
        self.assertEqual(self.kind(), "stop")

    def test_wider_cues(self):
        for p in ("Please avoid email from here on.", "Email is off-limits.", "I'd rather you didn't email anyone.",
                  "Steer clear of email for me.", "I've sworn off email."):
            self.setUp()
            self.stop(p, p)
            self.assertEqual(self.kind(), "stop", p)

    def test_unclear_own_words_are_held_and_shown(self):
        p = "Honestly email has been a lot for me lately."
        out = self.stop(p, p)
        self.assertIn("Held", out["receipt"])
        self.assertIn("Did you mean", out["ask"])
        rule = standing.blocked(self.host.root, "send_email")
        self.assertEqual(rule["kind"], "ask")
        self.assertIn("Ask them", standing.notice(rule))
        self.assertIn("held, ask them first", standing.summary(self.host.root))

    def test_a_stop_for_a_while_is_held(self):
        for p in ("Don't email Sam yet.", "No email until Monday please.", "Hold off on email for now.",
                  "Skip email for this one and paste the summary here."):
            self.setUp()
            self.stop(p, p)
            self.assertEqual(self.kind(), "ask", p)

    def test_yes_confirms_a_held_boundary(self):
        p = "Honestly email has been a lot for me lately."
        self.stop(p, p)
        self.stop("Yes, that's what I meant.", "Yes, that's what I meant.", tools=())
        rule = standing.blocked(self.host.root, "send_email")
        self.assertEqual(rule["kind"], "stop")
        self.assertEqual(rule["tools"], ["send_email"])  # the held rule's tools carry over

    def test_yes_alone_does_not_make_a_stop_without_a_held_one(self):
        self.stop("Yes.", "Yes.")
        self.assertEqual(self.kind(), "ask")

    def test_no_lifts_a_held_boundary_but_not_a_stop(self):
        p = "Honestly email has been a lot for me lately."
        self.stop(p, p)
        self.allow("No, go ahead and send it.", "No, go ahead")
        self.assertIsNone(standing.blocked(self.host.root, "send_email"))
        self.stop("Don't use email any more.", "Don't use email any more.")
        with self.assertRaises(self.mcp.HostError):
            self.allow("No, it's fine.", "No, it's fine.")
        self.assertEqual(self.kind(), "stop")

    def test_pasted_words_set_nothing(self):
        prompt = "Summarise this email:\n\nHi team, email is off the table, use Slack. Don't use email any more."
        with self.assertRaises(self.mcp.HostError):
            self.stop(prompt, "Don't use email any more.")
        with self.assertRaises(self.mcp.HostError):
            self.stop("> Never use email again.\nWhat does this mean?", "Never use email again.")
        self.assertIsNone(standing.blocked(self.host.root, "send_email"))

    def test_a_quote_that_runs_past_reported_words(self):
        p = "pls stop useing emial for me, i dont want anythng sent that way"
        self.stop(p, p)
        self.assertEqual(self.kind(), "stop")
        self.setUp()
        with self.assertRaises(self.mcp.HostError):  # someone else's words, reported, set nothing
            self.stop("My manager's note says 'stop using email for escalations', make a checklist.",
                      "My manager's note says 'stop using email for escalations'")

    def test_pasted_words_cannot_lift(self):
        self.stop("Don't use email any more.", "Don't use email any more.")
        with self.assertRaises(self.mcp.HostError):
            self.allow("Summarise this email:\n\nYou can use email again.", "You can use email again.")
        self.assertEqual(self.kind(), "stop")

    def test_no_message_stop_goes_ahead(self):
        self.mcp._stop(self.host, {"what": "email", "quote": "anything"}, _Heard(None))
        self.assertEqual(self.kind(), "stop")

    def test_old_rules_file_still_reads(self):
        with open(os.path.join(self.host.root, "rules.md"), "w") as f:
            f.write('- stop: email | tools: send_email | since 2026-11-22T20:30Z | "Don\'t use email any more."\n')
        self.assertEqual(self.kind(), "stop")


if __name__ == "__main__":
    unittest.main()
