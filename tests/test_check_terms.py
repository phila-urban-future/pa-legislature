"""scripts/check_terms.py: every sponsor has a term in the bill's session and chamber."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from check_terms import missing_terms  # noqa: E402


def member(mid, *terms):
    return {"member_id": mid, "terms": [{"session_year": y, "chamber": c} for y, c in terms]}


def bill(prime, *co, session="2023", chamber="house"):
    return {"bill_id": "hb1", "session_year": session, "chamber": chamber, "prime_sponsor": prime,
            "sponsors": [{"member_id": prime, "role": "prime"}, *({"member_id": c, "role": "co"} for c in co)]}


class MissingTerms(unittest.TestCase):
    def test_a_prime_sponsor_without_that_sessions_term_is_flagged(self):
        got = missing_terms([bill("harris_jordan")],
                            [member("harris_jordan", ("2021", "house"), ("2025", "house"))])
        self.assertEqual(got, {("2023", "house", "harris_jordan", "prime"): ["hb1"]})

    def test_a_term_in_the_other_chamber_does_not_count(self):
        self.assertTrue(missing_terms([bill("a")], [member("a", ("2023", "senate"))]))

    def test_a_co_sponsor_is_checked_too(self):
        got = missing_terms([bill("a", "b")], [member("a", ("2023", "house")), member("b", ("2025", "house"))])
        self.assertEqual(list(got), [("2023", "house", "b", "co")])

    def test_matching_terms_and_a_withdrawn_prime_are_clean(self):
        no_prime = {"bill_id": "hb2", "session_year": "2023", "chamber": "house"}
        self.assertEqual(missing_terms([bill("a"), no_prime], [member("a", ("2023", "house"))]), {})


if __name__ == "__main__":
    unittest.main()
