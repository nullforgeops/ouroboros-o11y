import unittest
from commit_events import payload
import json

class CommitEventTests(unittest.TestCase):
    def test_no_commit(self):
        self.assertIsNone(payload({"repo": "x/y"}, 1))
    def test_bounded_labels_and_message(self):
        item = payload({"repo":"x/y","sha":"abc","last_commit":"x"*1000}, 123)
        stream = item["streams"][0]
        self.assertEqual(stream["stream"], {"job":"ouroboros","event":"commit_snapshot"})
        timestamp, line = stream["values"][0]
        self.assertEqual(timestamp, "123")
        self.assertEqual(len(json.loads(line)["last_commit"]), 512)
        self.assertEqual(json.loads(line)["repo"], "x/y")
