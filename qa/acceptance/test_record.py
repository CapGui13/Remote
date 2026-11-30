import copy
import json
import unittest
from pathlib import Path
from validate_record import validate

class RecordTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("candidate-record.json").read_text())
    def test_baseline(self):
        self.assertEqual(validate(self.data)["remaining"], 11)
        self.assertEqual(validate(self.data)["vm_pass"], 0)
    def test_ci_cannot_replace_vm(self):
        self.data["checks"][1].update(status="PASS_CI", evidence="CI:123")
        with self.assertRaises(ValueError): validate(self.data)
    def test_missing_vm_evidence(self):
        self.data["checks"][1].update(status="PASS_VM", os_build="22631")
        with self.assertRaises(ValueError): validate(self.data)
    def test_vm_record_structure(self):
        self.data["checks"][1].update(status="PASS_VM", os_build="22631", evidence="VM:synthetic-example")
        self.assertEqual(validate(self.data)["vm_pass"], 1)
    def test_false_approval(self):
        self.data["production_approval"] = True
        with self.assertRaises(ValueError): validate(self.data)
    def test_duplicate_check(self):
        self.data["checks"][1]["id"] = "A1"
        with self.assertRaises(ValueError): validate(self.data)
    def test_unrun_with_evidence(self):
        self.data["checks"][1]["evidence"] = "VM:synthetic-example"
        with self.assertRaises(ValueError): validate(self.data)

    def test_boolean_schema(self):
        self.data["schema"] = True
        with self.assertRaises(ValueError): validate(self.data)
    def test_wrong_ci_reference(self):
        self.data["checks"][0]["evidence"] = "CI:123"
        with self.assertRaises(ValueError): validate(self.data)
    def test_empty_ci_reference(self):
        self.data["checks"][0]["evidence"] = "CI:"
        with self.assertRaises(ValueError): validate(self.data)
    def test_blocked_with_vm_evidence(self):
        self.data["checks"][1].update(status="BLOCKED", evidence="VM:synthetic-example")
        with self.assertRaises(ValueError): validate(self.data)
