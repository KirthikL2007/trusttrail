import unittest
import pandas as pd

from audit import AuditLog
from checker import run_checks
from datagen import make_demo
from report import build_pdf
from selftest import run_selftest


class TestTrustTrail(unittest.TestCase):
    def test_clean_sample_has_high_trust(self):
        df = pd.read_csv("sample_campus_data_clean.csv")
        res = run_checks(df)
        self.assertEqual(len(res), len(df))
        self.assertGreaterEqual((res["trust_score"] >= 80).mean(), 0.9)

    def test_validation_flags_missing_nonpositive_unit_and_duplicate(self):
        df = pd.DataFrame([
            {
                "record_id": "R1",
                "category": "electricity",
                "entity": "Hall A",
                "month": "2025-01",
                "quantity": 1000,
                "unit": "kWh",
                "building_area_m2": 100,
                "invoice_id": "INV-1",
            },
            {
                "record_id": "R2",
                "category": "electricity",
                "entity": "Hall A",
                "month": "2025-02",
                "quantity": -50,
                "unit": "MWh",
                "building_area_m2": 100,
                "invoice_id": "INV-1",
            },
            {
                "record_id": "R3",
                "category": "fuel",
                "entity": "",
                "month": "2025-03",
                "quantity": 100,
                "unit": "litres",
                "vehicle_km": 1000,
                "invoice_id": "INV-3",
            },
        ])
        res = run_checks(df).set_index("record_id")
        self.assertEqual(res.at["R1", "status"], "Trusted")
        self.assertLess(res.at["R2", "trust_score"], 50)
        self.assertIn("zero or negative", res.at["R2", "why_flagged"])
        self.assertIn("does not match expected", res.at["R2", "why_flagged"])
        self.assertIn("Duplicate invoice", res.at["R2", "why_flagged"])
        self.assertIn("Required field missing", res.at["R3", "why_flagged"])

    def test_audit_log_hash_chain_detects_tampering(self):
        log = AuditLog()
        self.assertEqual(log.head(), "GENESIS")
        self.assertTrue(log.verify())
        log.add("DATA_LOADED", "sample: 10 records")
        log.add("RECORD_VERIFIED", "R1: Invoice #101")
        self.assertTrue(log.verify())
        self.assertNotEqual(log.head(), "GENESIS")

        # Tamper with an entry and confirm verification fails
        log.entries[0]["detail"] = "tampered"
        self.assertFalse(log.verify())

    def test_selftest_catches_injected_errors(self):
        df = pd.read_csv("sample_campus_data_clean.csv")
        st_res = run_selftest(df)
        self.assertGreater(st_res["total"], 0)
        self.assertGreater(st_res["caught"], 0)
        self.assertIn("by_type", st_res)

    def test_pdf_report_builds_valid_bytes(self):
        df = make_demo()
        res = run_checks(df)
        st_res = run_selftest(df)
        log = AuditLog()
        log.add("DATA_LOADED", "demo")
        pdf = build_pdf(res, st_res, log, org="Unit Test")
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 500)


if __name__ == "__main__":
    unittest.main()
