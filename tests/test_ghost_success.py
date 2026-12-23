import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from ghost_success import audit

ROOT=Path(__file__).resolve().parent.parent
BASE=json.loads((ROOT/"fixtures/example.json").read_text())

def baseline():
    m=copy.deepcopy(BASE)
    m["receipts"][1]["committed_at"]="2026-01-01T00:01:59Z"
    return m

class ReceiptTests(unittest.TestCase):
    def test_success(self):
        self.assertEqual(audit(baseline())["verdict"],"SUPPORTED")
    def test_premature(self):
        self.assertIn("PREMATURE_SUCCESS",audit(BASE)["claims"][0]["checks"][1]["findings"])
    def test_missing(self):
        m=baseline();m["receipts"].pop()
        self.assertIn("MISSING_RECEIPT",audit(m)["claims"][0]["checks"][1]["findings"])
    def test_incomplete(self):
        m=baseline();m["coverage"].pop();m["receipts"].pop()
        self.assertEqual(audit(m)["verdict"],"REVIEW")
    def test_incomplete_even_with_receipt(self):
        m=baseline();m["coverage"].pop()
        self.assertEqual(audit(m)["verdict"],"REVIEW")
    def test_duplicate_delivery(self):
        m=baseline();m["receipts"].append(copy.deepcopy(m["receipts"][1]))
        self.assertEqual(audit(m)["verdict"],"SUPPORTED")
    def test_multiple_effects(self):
        m=baseline();r=copy.deepcopy(m["receipts"][1]);r["effect_id"]="l-2";m["receipts"].append(r)
        self.assertIn("MULTIPLE_EFFECT_IDS",audit(m)["claims"][0]["checks"][1]["findings"])
    def test_wrong_correlation(self):
        m=baseline();m["receipts"][1]["correlation"]="other"
        self.assertIn("MISSING_RECEIPT",audit(m)["claims"][0]["checks"][1]["findings"])
    def test_wrong_tenant(self):
        m=baseline();m["receipts"][1]["tenant"]="agency-b"
        f=audit(m)["claims"][0]["checks"][1]["findings"]
        self.assertIn("CROSS_TENANT_CORRELATION",f);self.assertIn("MISSING_RECEIPT",f)
    def test_wrong_source(self):
        m=baseline();m["receipts"][1]["source"]="ui"
        self.assertEqual(audit(m)["verdict"],"FAIL")
    def test_same_claim_source_invalid_policy(self):
        m=baseline();m["policies"][0]["requires"][0]["source"]="ui"
        with self.assertRaises(ValueError):audit(m)
    def test_preoperation_receipt(self):
        m=baseline();m["receipts"][1]["committed_at"]="2026-01-01T00:00:59Z"
        self.assertIn("PRE_OPERATION_RECEIPT",audit(m)["claims"][0]["checks"][1]["findings"])
    def test_wrong_offset_normalized(self):
        m=baseline();m["receipts"][1]["committed_at"]="2025-12-31T19:01:59-05:00"
        self.assertEqual(audit(m)["verdict"],"SUPPORTED")
    def test_conflicting_effect(self):
        m=baseline();r=copy.deepcopy(m["receipts"][1]);r["committed_at"]="2026-01-01T00:02:02Z";m["receipts"].append(r)
        with self.assertRaises(ValueError):audit(m)
    def test_coverage_not_scoped_to_correct_tenant(self):
        m=baseline();m["coverage"][1]["tenant"]="agency-b"
        self.assertEqual(audit(m)["verdict"],"REVIEW")
    def test_window_starts_late(self):
        m=baseline();m["coverage"][1]["from"]="2026-01-01T00:01:30Z"
        self.assertEqual(audit(m)["verdict"],"REVIEW")
    def test_empty_is_review(self):
        m=baseline();m["claims"]=[]
        self.assertEqual(audit(m)["verdict"],"REVIEW")
    def test_actual_cli(self):
        p=subprocess.run([sys.executable,str(ROOT/"ghost_success.py"),str(ROOT/"fixtures/example.json")],capture_output=True,text=True)
        self.assertEqual(p.returncode,1);self.assertEqual(json.loads(p.stdout)["verdict"],"FAIL")
    def test_actual_cli_malformed(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"bad.json";f.write_text('{"version":1,"version":1}')
            p=subprocess.run([sys.executable,str(ROOT/"ghost_success.py"),str(f)],capture_output=True,text=True)
            self.assertEqual(p.returncode,2);self.assertIn("duplicate JSON",p.stderr)
    def test_actual_cli_success_review(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"example.json"
            for m,code in [(baseline(),0),({**baseline(),"coverage":[]},3)]:
                f.write_text(json.dumps(m))
                p=subprocess.run([sys.executable,str(ROOT/"ghost_success.py"),str(f)],capture_output=True,text=True)
                self.assertEqual(p.returncode,code)

if __name__=="__main__":unittest.main()
