#!/usr/bin/env python3
import unittest
from flowman_dag import parse_yaml_fallback
from flowman_auditor import audit_pipeline

class TestFlowmanParser(unittest.TestCase):
    def test_parser_valid_flow(self):
        yaml_content = """
relations:
  source_db:
    kind: relation
    relation: raw_table

mappings:
  ingest:
    kind: relation
    relation: source_db

targets:
  write_out:
    kind: relation
    relation: source_db
    mapping: ingest
"""
        relations, mappings, targets = parse_yaml_fallback(yaml_content)
        
        self.assertIn("source_db", relations)
        self.assertIn("ingest", mappings)
        self.assertIn("write_out", targets)
        self.assertEqual(mappings["ingest"]["relation"], "source_db")
        self.assertEqual(targets["write_out"]["mapping"], "ingest")

class TestFlowmanAuditor(unittest.TestCase):
    def setUp(self):
        self.relations = {"valid_db": {"kind": "relation"}}
        self.mappings = {
            "good_ingest": {
                "kind": "relation",
                "relation": "valid_db"
            }
        }
        self.targets = {
            "write_out": {
                "kind": "relation",
                "relation": "valid_db",
                "mapping": "good_ingest"
            }
        }

    def test_audit_clean_pipeline(self):
        report = audit_pipeline(self.relations, self.mappings, self.targets)
        self.assertEqual(report["score"], 100)
        self.assertEqual(len(report["anomalies"]), 0)

    def test_audit_disconnected_source(self):
        # Adding a mapping that references an undefined relation 'missing_db'
        self.mappings["bad_ingest"] = {
            "kind": "relation",
            "relation": "missing_db"
        }
        report = audit_pipeline(self.relations, self.mappings, self.targets)
        
        # Should flag 1 disconnected source + 1 dangling mapping (since 'bad_ingest' is unused)
        anomaly_types = [a["type"] for a in report["anomalies"]]
        self.assertIn("DISCONNECTED_SOURCE", anomaly_types)
        self.assertIn("DANGLING_MAPPING", anomaly_types)
        self.assertLess(report["score"], 100)

    def test_audit_circular_dependency(self):
        # Create a loop: loop_a -> loop_b -> loop_a
        self.mappings["loop_a"] = {"kind": "select", "input": "loop_b"}
        self.mappings["loop_b"] = {"kind": "select", "input": "loop_a"}
        
        # Link loop_a to a target so it doesn't flag as dangling
        self.targets["write_out"]["mapping"] = "loop_a"
        
        # loop_b will still be dangling (as it's not a source to target/write directly,
        # but technically it is used by loop_a which goes to target).
        report = audit_pipeline(self.relations, self.mappings, self.targets)
        
        anomaly_types = [a["type"] for a in report["anomalies"]]
        self.assertIn("CIRCULAR_DEPENDENCY", anomaly_types)
        self.assertLess(report["score"], 50)

if __name__ == "__main__":
    unittest.main()
