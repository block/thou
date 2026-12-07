"""Boundaries said the way people talk: a tag after the request, a topic fragment and then the ruling, a lead-in
label, another language, and an agent label that says more than the person did. Each one must set a rule that
blocks the tool, and the guards around them (questions, reported and pasted words) must still hold.

The wordings are written for these tests. None is from a held-out evaluation set."""
import os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ["THOU_LOCK_WAIT"] = "1"
import thou_mcp  # noqa: E402
from thou_host import standing  # noqa: E402

TOOLS = {"slack": ["mcp__slack__post_message"], "text": ["mcp__phone__send_sms"],
         "calendar": ["mcp__gcal__create_event"], "email": ["mcp__mail__send_email"]}


class Heard:
    def __init__(self, prompt):
        self.prompt, self.mark = prompt, ("s", 1)

    def latest(self):
        return (self.prompt, self.mark, None)


class Host:
    def __init__(self, root):
        self.root = root

    def who(self):
        return "tests"


def stop(say, quote, what, tools=None, thing=None):
    """(the rule left in rules.md or None, the host's answer or error message, the tool that must be blocked)."""
    root = tempfile.mkdtemp()
    with open(os.path.join(root, "me.md"), "w", encoding="utf-8") as f:
        f.write("I'm Rowan.\n")
    tools = TOOLS[thing or what] if tools is None else tools
    try:
        answer = thou_mcp._stop(Host(root), {"what": what, "quote": quote, "tools": tools}, Heard(say))
    except thou_mcp.HostError as exc:
        answer = str(exc)
    rule = next(iter(standing.read(root)), None)
    return rule, answer, root, tools


class Sets(unittest.TestCase):
    def blocks(self, say, quote, what, kinds=("stop", "ask"), tools=None, thing=None):
        rule, answer, root, tools = stop(say, quote, what, tools, thing)
        self.assertIsNotNone(rule, (say, answer))
        self.assertIn(rule["kind"], kinds, (say, rule))
        for t in tools:
            self.assertIsNotNone(standing.blocked(root, t), (say, t, rule))
        return rule

    def test_a_tag_after_a_request_that_tells(self):
        for say in ("Never post to Slack for me again, okay?", "Don't touch my calendar from now on, got it?",
                    "no more texting people for me, alright?", "Stop sending email for me for good, understood?"):
            what = next(w for w in TOOLS if standing.names(say, w))
            self.blocks(say, say, what, kinds=("stop",))

    def test_a_tag_after_a_statement_asks_first(self):
        """'You never text for me, right?' may check a fact: the host holds the tool and asks."""
        rule = self.blocks("You never text anyone for me, right?", "You never text anyone for me, right?", "text",
                           kinds=("ask",))
        self.assertEqual(rule["kind"], "ask")

    def test_a_topic_fragment_then_the_ruling(self):
        for say, quote in (("slack posts for me? quit it, forever", "slack posts for me? quit it, forever"),
                           ("calendar invites as me? never again", "never again"),
                           ("calendar invites as me? never again", "calendar invites as me?")):
            self.blocks(say, quote, "slack" if "slack" in say else "calendar")

    def test_a_fragment_and_ruling_about_one_person_asks_first(self):
        rule = self.blocks("texting Morgan as me? no, never again", "texting Morgan as me? no, never again", "text",
                           kinds=("ask",))
        self.assertIn("Morgan", rule["words"])

    def test_a_lead_in_label_is_not_a_speaker(self):
        say = "Random thought: please never post to Slack for me again. How's the weather there?"
        self.blocks(say, "please never post to Slack for me again.", "slack", kinds=("stop",))
        self.blocks("Quick thought - no more texting for me, ever.", "no more texting for me, ever.", "text",
                    kinds=("stop",))

    def test_other_languages_name_the_thing(self):
        for say in ("Ne m'envoie plus de courriels, jamais.", "No mandes correos por mí nunca más.",
                    "Ne touche plus jamais à mon calendrier.", "Kein Kalender mehr für mich, bitte."):
            what = "calendar" if ("calendrier" in say or "Kalender" in say) else "email"
            self.blocks(say, say, what)  # held when the host can't read the ruling in that language

    def test_an_agent_label_that_says_more_than_the_person(self):
        """The label "posting to Slack as the user" names no tool by every word, but the person named Slack: the
        rule must still block the Slack tool."""
        self.blocks("Stop posting to Slack on my behalf.", "Stop posting to Slack on my behalf.",
                    "posting to slack on my behalf", thing="slack", kinds=("stop",))
        self.blocks("No more Slack for me.", "No more Slack for me.", "slack posts to my team", thing="slack",
                    kinds=("ask",))
        self.blocks("Never send texts as me again.", "Never send texts as me again.", "texting as the user",
                    thing="text", kinds=("stop",))


class Guards(unittest.TestCase):
    def refused(self, say, quote, what):
        rule, answer, _, _ = stop(say, quote, what)
        self.assertIsNone(rule, (say, rule))
        return answer

    def test_real_questions_still_set_nothing(self):
        for say, what in (("Should you stop posting to Slack for me?", "slack"),
                          ("Is my calendar off limits now, ok?", "calendar"),
                          ("Do you ever text for me? Never mind.", "text"),
                          ("Should I stop slack? Never.", "slack"),
                          ("anything on email? no, never mind", "email"),
                          ("email stuff? no, never mind", "email")):
            self.refused(say, say, what)

    def test_reported_and_pasted_words_still_set_nothing(self):
        for say, quote, what in (("Sam thought: stop using email", "stop using email", "email"),
                                 ("Dana said never post to Slack again.", "never post to Slack again.", "slack"),
                                 ("Can you summarize this?\n\n> texts for me? no, never again", "never again", "text"),
                                 ('She wrote "slack posts? stop" in the doc. What does it mean?', "slack posts? stop",
                                  "slack")):
            self.refused(say, quote, what)

    def test_a_refusal_shows_the_sentence_it_read(self):
        answer = self.refused("Should you stop posting to Slack for me?", "stop posting to Slack", "slack")
        self.assertIn('The sentence I read: "Should you stop posting to Slack for me?"', answer)

    def test_a_misquote_shows_the_persons_own_sentences(self):
        answer = self.refused("Side note. Please never post to Slack for me again. Also, \"stop Slack\" was the "
                              "title of Dana's talk.", "never use slack again", "slack")
        self.assertIn('"Please never post to Slack for me again."', answer)
        self.assertNotIn("title of Dana", answer)


if __name__ == "__main__":
    unittest.main()
