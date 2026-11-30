"""Activity rows that carry a button (a declined install's Turn on).

resolve_action marks the matching rows done so the row says what happened
instead of offering the button again, and survives a reload from disk.
"""
from collections import deque
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import activity_log


class ActivityActionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for name, value in (
            ('_file', lambda: Path(temp.name) / 'activity.json'),
            ('_loaded', False),
            ('_entries', deque(maxlen=activity_log.MAX_ENTRIES)),
        ):
            mock = patch.object(activity_log, name, value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_resolve_marks_matching_rows_done(self):
        activity_log.record('error', 'declined c64', action={'kind': 'enable_platform', 'platform': 'c64'})
        activity_log.record('error', 'declined gb', action={'kind': 'enable_platform', 'platform': 'gb'})
        activity_log.record('save', 'plain row')

        self.assertEqual(activity_log.resolve_action('enable_platform', platform='c64'), 1)
        self.assertEqual(activity_log.resolve_action('enable_platform', platform='c64'), 0)

        activity_log._entries.clear()
        activity_log._loaded = False
        rows = {e['title']: e for e in activity_log.get_recent()}
        self.assertIs(rows['declined c64']['action']['done'], True)
        self.assertNotIn('done', rows['declined gb']['action'])
        self.assertNotIn('action', rows['plain row'])

    def test_take_pending_removes_only_waiting_rows(self):
        activity_log.record('error', 'old', action={'kind': 'enable_platform', 'platform': 'c64', 'done': True})
        activity_log.record('error', 'waiting', action={'kind': 'enable_platform', 'platform': 'c64', 'count': 2})
        activity_log.record('error', 'other', action={'kind': 'enable_platform', 'platform': 'gb'})
        taken = activity_log.take_pending('enable_platform', platform='c64')
        self.assertEqual([e['title'] for e in taken], ['waiting'])
        self.assertEqual([e['title'] for e in activity_log.get_recent()], ['other', 'old'])


if __name__ == '__main__':
    unittest.main()
