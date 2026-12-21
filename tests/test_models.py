import json
from pathlib import Path
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from tools.check_models import PACK, B, A, ModelError, check_pack


class ModelPackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pack = Path(temp.name) / "pack"
        shutil.copytree(PACK, self.pack)

    def mutate_trace(self, change):
        p = self.pack / "traceability.json"
        data = json.loads(p.read_text())
        change(data)
        p.write_text(json.dumps(data))

    def mutate_xml(self, filename, change):
        p = self.pack / filename
        d = ET.parse(p)
        change(d.getroot())
        d.write(p)

    def test_complete_pack(self):
        result = check_pack(self.pack)
        self.assertEqual(result["activities"], 10)
        self.assertEqual(result["outcomes"], 3)

    def test_missing_activity_mapping(self):
        self.mutate_trace(lambda t: t["steps"].pop())
        with self.assertRaisesRegex(ModelError, "coverage"):
            check_pack(self.pack)

    def test_incorrect_system_mapping(self):
        self.mutate_trace(lambda t: t["steps"][0].update(system="erp"))
        with self.assertRaisesRegex(ModelError, "not realized"):
            check_pack(self.pack)

    def test_wrong_process_owner(self):
        self.mutate_trace(lambda t: t["steps"][0].update(lane="lane-finance"))
        with self.assertRaisesRegex(ModelError, "lane mismatch"):
            check_pack(self.pack)

    def test_missing_exception_outcome(self):
        self.mutate_trace(lambda t: t["outcomes"].pop())
        with self.assertRaisesRegex(ModelError, "Outcome coverage"):
            check_pack(self.pack)

    def test_exception_cannot_count_as_payment(self):
        def swap(trace):
            for outcome in trace["outcomes"]:
                if outcome["bpmn"] == "b-cash":
                    outcome["classification"] = "exception-handover"
                elif outcome["bpmn"] == "b-exception":
                    outcome["classification"] = "cash-cleared"
        self.mutate_trace(swap)
        with self.assertRaisesRegex(ModelError, "Only b-cash"):
            check_pack(self.pack)

    def test_lost_bank_handoff(self):
        path = self.pack / "workspace.dsl"
        path.write_text(path.read_text().replace("bank -> erp", "erp -> bank"))
        with self.assertRaisesRegex(ModelError, "Missing C4 handoff"):
            check_pack(self.pack)

    def test_dangling_sequence_flow(self):
        self.mutate_xml("order-to-cash.bpmn", lambda e: e.find(".//"+B+"sequenceFlow").set("targetRef","missing"))
        with self.assertRaisesRegex(ModelError, "Broken sequence flow"):
            check_pack(self.pack)

    def test_dangling_archimate_relationship(self):
        self.mutate_xml("order-to-cash.archimate.xml", lambda e: e.find(".//"+A+"relationship").set("source","missing"))
        with self.assertRaisesRegex(ModelError, "Broken ArchiMate relationship"):
            check_pack(self.pack)

    def test_reversed_archimate_view_connection(self):
        def reverse(root):
            c=root.find(".//"+A+"connection")
            c.set("source",c.get("target"))
        self.mutate_xml("order-to-cash.archimate.xml",reverse)
        with self.assertRaisesRegex(ModelError, "contradicts"):
            check_pack(self.pack)

    def test_missing_c4_system(self):
        p=self.pack/"workspace.dsl"
        p.write_text(p.read_text().replace("erp = softwareSystem","phantom = softwareSystem"))
        with self.assertRaisesRegex(ModelError, "Broken C4 relationship"):
            check_pack(self.pack)
