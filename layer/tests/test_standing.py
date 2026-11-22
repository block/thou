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


if __name__ == "__main__":
    unittest.main()
