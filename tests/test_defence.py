import unittest

from tools.workshop import defence_material


class DefenceTests(unittest.TestCase):
    def test_separate_case_and_examples(self):
        data = defence_material()
        self.assertNotEqual(data["case"]["brief"], data["demo"]["brief"])
        self.assertNotIn("R-41", str(data["examples"]))
        self.assertEqual(len(data["prompts"]), 4)
        self.assertEqual([c["name"] for c in data["criteria"]],
                         ["Owner", "Boundary", "Evidence", "Trade-off"])
        for row in data["criteria"]:
            self.assertEqual(len(row["levels"]), 3)
            self.assertTrue(row["hint"])

    def test_scored_examples_have_reasons_and_a_challenge_response(self):
        data = defence_material()
        self.assertEqual([sum(ex["scores"]) for ex in data["examples"]], [3, 8])
        for ex in data["examples"]:
            self.assertEqual(len(ex["answers"]), len(data["prompts"]) + 1)
            self.assertEqual(len(ex["scores"]), len(ex["notes"]))
            self.assertEqual(len(ex["notes"]), 4)
            self.assertTrue(all(ex["notes"] + ex["answers"]))
            self.assertTrue(all(score in range(3) for score in ex["scores"]))
