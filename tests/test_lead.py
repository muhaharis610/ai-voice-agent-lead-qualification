"""Unit tests for payload normalisation, scoring, and CRM payloads.

Run from the repository root:
    python3 -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.lead import (  # noqa: E402
    build_gohighlevel_payloads,
    clean_phone,
    normalise_payload,
    process_payload,
    score_lead,
    split_name,
)

FULL_PAYLOAD = {
    "call_id": "demo-call-0001",
    "caller_name": "Alex Example",
    "phone": "+1 (555) 010-1234",
    "email": "Alex@Example.com",
    "service_requested": "Leak repair",
    "urgency": "urgent",
    "preferred_time": "Tomorrow morning",
    "budget_range": "$200 to $400",
    "call_summary": "Fictional demo caller with a kitchen leak.",
}


class TestNormalisePayload(unittest.TestCase):
    def test_full_payload_is_cleaned(self):
        lead = normalise_payload(FULL_PAYLOAD)
        self.assertEqual(lead["caller_name"], "Alex Example")
        self.assertEqual(lead["phone"], "+15550101234")
        self.assertEqual(lead["email"], "alex@example.com")
        self.assertEqual(lead["urgency"], "high")
        self.assertEqual(lead["service_requested"], "Leak repair")

    def test_field_aliases_and_nested_data(self):
        lead = normalise_payload(
            {
                "from_number": "555 010 9999",
                "extracted_data": {"name": "Jamie Sample", "service": "Boiler service"},
            }
        )
        self.assertEqual(lead["caller_name"], "Jamie Sample")
        self.assertEqual(lead["phone"], "5550109999")
        self.assertEqual(lead["service_requested"], "Boiler service")

    def test_missing_phone_raises(self):
        with self.assertRaises(ValueError):
            normalise_payload({"caller_name": "No Phone"})

    def test_non_dict_payload_raises(self):
        with self.assertRaises(ValueError):
            normalise_payload(["not", "a", "dict"])

    def test_unknown_urgency_becomes_empty(self):
        lead = normalise_payload({"phone": "+15550101234", "urgency": "whenever"})
        self.assertEqual(lead["urgency"], "")

    def test_clean_phone(self):
        self.assertEqual(clean_phone("+44 20 7946 0958"), "+442079460958")
        self.assertEqual(clean_phone(""), "")
        self.assertEqual(clean_phone("no digits"), "")


class TestScoreLead(unittest.TestCase):
    def test_full_lead_scores_100_and_hot(self):
        scoring = score_lead(normalise_payload(FULL_PAYLOAD))
        self.assertEqual(scoring["score"], 100)
        self.assertEqual(scoring["tier"], "hot")

    def test_partial_lead_is_cold(self):
        lead = normalise_payload(
            {
                "phone": "+15550101234",
                "caller_name": "Jamie Sample",
                "service_requested": "Boiler service",
            }
        )
        scoring = score_lead(lead)
        self.assertEqual(scoring["score"], 35)
        self.assertEqual(scoring["tier"], "cold")

    def test_warm_tier_boundary(self):
        lead = normalise_payload(
            {
                "phone": "+15550101234",
                "caller_name": "Jamie Sample",
                "service_requested": "Boiler service",
                "preferred_time": "Friday afternoon",
            }
        )
        scoring = score_lead(lead)
        self.assertEqual(scoring["score"], 55)
        self.assertEqual(scoring["tier"], "warm")

    def test_medium_urgency_points(self):
        lead = normalise_payload({"phone": "+15550101234", "urgency": "this week"})
        self.assertEqual(score_lead(lead)["breakdown"]["urgency"], 10)


class TestGoHighLevelPayloads(unittest.TestCase):
    def test_contact_and_opportunity_shape(self):
        lead = normalise_payload(FULL_PAYLOAD)
        scoring = score_lead(lead)
        payloads = build_gohighlevel_payloads(lead, scoring, location_id="LOC123")
        contact = payloads["contact"]
        self.assertEqual(contact["locationId"], "LOC123")
        self.assertEqual(contact["firstName"], "Alex")
        self.assertEqual(contact["lastName"], "Example")
        self.assertIn("lead-hot", contact["tags"])
        opportunity = payloads["opportunity"]
        self.assertEqual(opportunity["status"], "open")
        self.assertIn("Leak repair", opportunity["name"])

    def test_split_name(self):
        self.assertEqual(split_name("Alex Example"), ("Alex", "Example"))
        self.assertEqual(split_name("Alex"), ("Alex", ""))
        self.assertEqual(split_name(""), ("", ""))
        self.assertEqual(
            split_name("Mary Jane Watson"), ("Mary", "Jane Watson")
        )

    def test_process_payload_end_to_end(self):
        result = process_payload(FULL_PAYLOAD)
        self.assertEqual(result["scoring"]["tier"], "hot")
        self.assertIn("contact", result["gohighlevel"])
        self.assertIn("opportunity", result["gohighlevel"])


if __name__ == "__main__":
    unittest.main()
