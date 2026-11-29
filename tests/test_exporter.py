import tempfile
import unittest
from pathlib import Path
from exporter import score, meaningful, Store, metrics, html_report, DAY

class Tests(unittest.TestCase):
    def test_score(self):
        self.assertEqual(score(30,25,5),100)
        self.assertEqual(score(0,0,0),0)
        self.assertIsNone(score(None,1,1))
        self.assertIsNone(score(30,25,5,"stable"))
    def test_bots(self):
        self.assertFalse(meaningful({"author":{"login":"renovate[bot]"},"commit":{"message":"update"}}))
        self.assertTrue(meaningful({"author":None,"commit":{"message":"fix board"}}))
    def test_storage_and_staleness(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(str(Path(tmp)/"db.sqlite3"))
            row={"repo":"example/game","url":"https://github.com/example/game","state":"active","collected_at":1000,"care":20,"last_commit":"<script>bad</script>"}
            store.save(row)
            self.assertEqual(store.rows(),[row])
            self.assertIn('ouroboros_care_deficit{repo="example/game"} 20',metrics(store.rows(),1001))
            self.assertNotIn("care_deficit",metrics(store.rows(),1000+DAY))
            self.assertIn("&lt;script&gt;",html_report(store.rows(),1001,3600))
            store.prune("example",set())
            self.assertEqual(store.rows(),[])
