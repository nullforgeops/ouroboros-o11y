import unittest
from care_policy import care_details

class CarePolicyTests(unittest.TestCase):
    def test_explanation(self):
        self.assertEqual(care_details(30,25,5), {"score":100.0,"factors":{"inactivity":60.0,"backlog":25.0,"stale_prs":15.0},"reason":"inactivity"})
        self.assertEqual(care_details(0,25,0)["reason"], "backlog")
        self.assertEqual(care_details(0,0,0)["reason"], "none")
    def test_cadence(self):
        self.assertEqual(care_details(15,0,0,target_days=15)["score"],60)
        self.assertEqual(care_details(15,0,0,target_days=60)["score"],15)
    def test_unknown(self):
        self.assertIsNone(care_details(None,1,1))
        self.assertIsNone(care_details(50,25,5,"paused"))
        with self.assertRaises(ValueError):
            care_details(1,0,0,target_days=0)
