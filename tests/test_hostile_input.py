"""Input a stranger or a looping model could send: it must finish fast, and nothing slips the card."""
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Run in a child: a backtracking regex holds the interpreter, so only a process timeout can stop it.
CHILD = r'''
import sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
kind, unit, head, tail, size = sys.argv[2:7]
text = head + unit * (int(size) // len(unit)) + tail
if kind == 'shell':
    from axioma.policy import Policy
    Policy({'workspace': '/synthetic/w'}).classify('terminal', {'command': text})
else:
    from axioma.audit import Audit
    from axioma.signal import Signal
    with tempfile.TemporaryDirectory() as tmp:
        Signal(Audit(Path(tmp) / 'a.sqlite3')).transform(text, session_id='s', platform='desktop')
'''

# (repeated unit, head, tail, length). Commands stay under MAX_COMMAND so they are really parsed.
# Patterns that only slowed with the square of the length get a longer input.
SLOW = {
    'shell': {'git options': ('-a ', 'git ', 'x', 30000), 'git prefix': ('-git ', '', '', 30000),
              'deploy blanks': (' ', 'vercel', 'x', 49000), 'chat blanks': (' ', 'hermes', 'x', 49000),
              'many removes': ('r' 'm /synthetic/w/a;', '', '', 30000)},
    'text': {'opener blanks': (' ', '[signal:', '', 30000), 'keyword blanks': (' ', '[signal', 'x', 90000),
             'slash blanks': (' ', '[', '/x]', 90000), 'closer blanks': (' ', '[/signal', 'a', 30000),
             'value blanks': (' ', '[signal:x', 'y', 90000), 'invisible': ('\u200b', '[signal:', '', 30000),
             'letters before a span': ('a', '', ' [signal:stop]a[/signal]', 90000)},
}


class SlowInput(unittest.TestCase):
    def test_long_near_miss_input_finishes_quickly(self):
        for kind, cases in SLOW.items():
            for name, (unit, head, tail, size) in cases.items():
                with self.subTest(kind=kind, case=name):
                    subprocess.run([sys.executable, '-c', CHILD, str(ROOT), kind, unit, head, tail, str(size)],
                                   check=True, timeout=10, capture_output=True)

    def test_a_command_too_long_to_read_is_carded_not_read(self):
        from axioma.policy import MAX_COMMAND, Policy
        p = Policy()
        long = 'echo ' + 'x' * MAX_COMMAND
        self.assertEqual(p.classify('terminal', {'command': long}), ('send', 'spin', 'scrub'))
        self.assertTrue(p.unparsed('terminal', {'command': long}))
        self.assertEqual(p.classify('terminal', {'command': 'echo ' + 'x' * 1000}), ())
        self.assertEqual(Policy({'remove': ['scrub']}).classify('terminal', {'command': long}), ('send', 'spin'))
        self.assertEqual(p.classify('write_file', {'command': long}), ())


class OnePass(unittest.TestCase):
    def test_a_long_command_takes_time_in_step_with_its_length(self):
        from axioma.policy import MAX_COMMAND, Policy
        policy = Policy({'workspace': '/synthetic/w'})
        for unit in ('find ', 'rsync ', 'git ', '-git ', 'git -a ', '-git - ', 'netlify ', 'hermes x ', 'find -exec ', 'find ; -exec /', 'x\n'):
            text = ('echo ' + unit * MAX_COMMAND)[:MAX_COMMAND - 1]
            best = min(self.clock(policy, text) for _ in range(3))
            with self.subTest(unit=unit):
                self.assertLess(best, 0.5)  # was over a second at 30,000 characters

    @staticmethod
    def clock(policy, text):
        start = time.perf_counter()
        policy.classify('terminal', {'command': text})
        return time.perf_counter() - start

    def test_git_options_with_any_kind_of_value(self):
        from axioma.policy import git_runs
        for command in ('git status', 'git -C - status', 'git -C fixture status', 'git -c a=b --no-pager status', 'git -C -x status',
                        '/usr/bin/GIT -C - Status', 'a; git\n-C\n-\nstatus -s', 'git git status'):
            self.assertTrue(git_runs(command, 'status'), command)
        for command in ('git log status', 'git - status', 'digit status', 'git -C a b status', 'echo status', 'git', 'git -C a log', 'git statusline'):
            self.assertFalse(git_runs(command, 'status'), command)

    def test_a_start_and_its_action_are_paired_only_inside_one_command(self):
        from axioma.policy import in_one_command
        start, action = re.compile(r'\bseek\b'), re.compile(r'(?<=\s)-print')
        for text in ('seek . -print', 'x; seek a b -print', 'seek a; seek b -print', 'seek\n-print', 'my-seek -print', '-print seek -print'):
            self.assertTrue(in_one_command(text, start, action), text)
        for text in ('seek a; ls -print', 'seek a | x -print', '-print seek', 'seeker -print', 'seek x-print', 'seek a\nb -print', ''):
            self.assertFalse(in_one_command(text, start, action), text)

    def test_push_and_deploy_words_still_get_a_card(self):
        from axioma.policy import Policy
        policy = Policy()
        for command, found in (('git push', ('send',)), ('git -C - push', ('send',)), ('git -C a push', ('send',)), ('git log; push', ()), ('git log push', ()),
                               ('netlify deploy', ('spin',)), ('vercel --cwd a deploy', ('spin',)), ('netlify status; echo deploy', ()),
                               ('hermes -p x chat', ('spin',)), ('hermes status', ()), ('hermes status\nchat', ())):
            self.assertEqual(policy.classify('terminal', {'command': command}), found, command)


class TagValues(unittest.TestCase):
    def test_blanks_and_invisible_characters_around_a_value_are_ignored(self):
        from axioma.audit import Audit
        from axioma.signal import Signal
        with tempfile.TemporaryDirectory() as tmp:
            s = Signal(Audit(Path(tmp) / 'a.sqlite3'))
            for opener in ('[signal:stop]', '[signal : stop ]', '[signal:\u200bstop\u200b]', '[ signal:stop;why=x  ]'):
                with self.subTest(opener=opener):
                    self.assertEqual(s.transform(opener + 'x[/signal ]', session_id='s', platform='sms'), 'x (stop)')


class AppToolNames(unittest.TestCase):
    """Hermes names connected-app tools with the app's own slug, often in capitals."""

    def test_capital_letter_tool_names_get_a_card(self):
        from axioma.policy import Policy
        p = Policy()
        for tool, category in [('connectors__gmail__SEND_EMAIL', 'send'), ('connectors__slack__SEND_MESSAGE', 'send'),
                               ('connectors__gmail__SEND_DRAFT', 'send'), ('connectors__gmail__REPLY_TO_THREAD', 'send'),
                               ('connectors__stripe__CREATE_REFUND', 'spend')]:
            with self.subTest(tool=tool):
                self.assertEqual(p.classify(tool, {}), (category,))
        self.assertEqual(p.classify('connectors__gmail__FETCH_EMAILS', {}), ())

    def test_capital_letter_tool_names_hit_operator_rules(self):
        from axioma.checks import Checks
        from axioma.policy import Policy
        c = Checks({'deny': [{'tool': '*send*', 'pattern': 'receive_only'}],
                    'locks': [{'tool': '*send*', 'path': str(ROOT)}]})
        args = {'from': 'receive_only'}
        self.assertTrue(c.hard_red('connectors__gmail__SEND_EMAIL', args))
        _, results = c.apply('connectors__gmail__SEND_EMAIL', {}, {'light': 'green', 'affects': ['self']})
        self.assertIn({'check': 'device_lock', 'pass': False}, results)
        added = Policy({'add': [{'id': 'buy', 'category': 'spend', 'tool': 'Buy_Widgets'}]})
        self.assertEqual(added.classify('buy_widgets', {}), ('spend',))


if __name__ == '__main__':
    unittest.main()
