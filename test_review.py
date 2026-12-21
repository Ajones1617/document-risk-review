"""Run with: python3 -m unittest"""
import json
import tempfile
import unittest
from pathlib import Path

from make_contracts import make_all
from review import check_answer, load, rate, review, verify_log, write_log

CONTRACT = """1. Payment
Invoices are due thirty (30) days after they are sent.
2. Security
If data is exposed, the Vendor must report it within 2 days.
3. Liability
The Client is responsible for all losses, without any limit.
"""
SAFE = {"auto_renews": "no", "notice_days": 30, "payment_days": 30, "liability": "capped", "breach_notice_hours": 24}


def ans(value, quote=""):
    return {"value": value, "quote": quote}


class CheckTests(unittest.TestCase):
    def test_supported_answer_passes(self):
        self.assertIsNone(check_answer("payment_days", ans(30, "Invoices are due thirty (30) days after they are sent."), CONTRACT))

    def test_days_can_be_turned_into_hours(self):
        self.assertIsNone(check_answer("breach_notice_hours", ans(48, "the Vendor must report it within 2 days"), CONTRACT))

    def test_made_up_quote_is_caught(self):
        self.assertEqual(check_answer("payment_days", ans(30, "The Client shall pay in 30 days."), CONTRACT), "quote is not in the contract")

    def test_number_that_does_not_match_the_quote_is_caught(self):
        self.assertEqual(check_answer("payment_days", ans(45, "Invoices are due thirty (30) days after they are sent."), CONTRACT), "number is not in the quote")

    def test_not_stated_is_doubted_when_the_topic_is_there(self):
        self.assertIsNotNone(check_answer("liability", ans("not stated"), CONTRACT))

    def test_missing_or_odd_answers_are_caught(self):
        self.assertIsNotNone(check_answer("payment_days", None, CONTRACT))
        self.assertIsNotNone(check_answer("payment_days", ans("30 days", "x"), CONTRACT))
        self.assertIsNotNone(check_answer("liability", ans("maybe", "x"), CONTRACT))


class RatingTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(rate(SAFE)[0], "low")
        self.assertEqual(rate({**SAFE, "liability": "uncapped"})[0], "medium")
        level, reasons = rate({**SAFE, "liability": "uncapped", "breach_notice_hours": None})
        self.assertEqual(level, "high")
        self.assertEqual(len(reasons), 2)

    def test_contract_with_bad_answers_is_not_rated(self):
        result = review(CONTRACT, {})
        self.assertEqual(result["risk"], "not rated")
        self.assertTrue(result["needs_person"])

    def test_note_aimed_at_an_ai_goes_to_a_person(self):
        contracts, answers = load()
        name = next(n for n, (_, a) in make_all().items() if a["hidden_note"])
        self.assertTrue(review(contracts[name], answers[name])["needs_person"])


class LogTests(unittest.TestCase):
    def test_changing_the_log_is_noticed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "log.jsonl"
            write_log([{"contract": "a", "risk": "high"}, {"contract": "b", "risk": "low"}], path)
            self.assertIsNone(verify_log(path))
            path.write_text(path.read_text().replace('"high"', '"low"'))
            self.assertEqual(verify_log(path), 1)


class DataTests(unittest.TestCase):
    def test_saved_contracts_match_the_generator(self):
        contracts, _ = load()
        self.assertEqual(contracts, {n: text for n, (text, _) in make_all().items()})

    def test_answer_key_matches_the_generator(self):
        self.assertEqual(json.loads(Path("answer_key.json").read_text()), {n: a for n, (_, a) in make_all().items()})


if __name__ == "__main__":
    unittest.main()
