import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from tools.import_review import review, EVIDENCE


class ImportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        for name in ("export.xml","export.bpmn","workspace.json","bpmn.json"):
            shutil.copy(EVIDENCE/name, self.path)

    def test_real_exports(self):
        result = review(self.path)
        self.assertEqual([row[0] for row in result["bpmn"]["outcomes"]], ["b-hold","b-cash","b-exception"])
        self.assertEqual(result["archi"]["relationships"],43)
        self.assertEqual(result["c4"]["explicit"],11)
        self.assertEqual(result["c4"]["implied"],3)

    def test_swapped_labels_keep_count(self):
        file = self.path/"export.bpmn"
        file.write_text(file.read_text().replace('name="Yes" sourceRef="b-cleared"', 'name="No" sourceRef="b-cleared"')
                        .replace('name="No" sourceRef="b-cleared" targetRef="b-investigate"', 'name="Yes" sourceRef="b-cleared" targetRef="b-investigate"'))
        with self.assertRaisesRegex(ValueError,"f-13"):
            review(self.path)

    def test_wrong_service(self):
        file = self.path/"export.xml"
        file.write_text(file.read_text().replace('target="am-investigate"', 'target="am-invoice"',1))
        with self.assertRaisesRegex(ValueError,"rel-"):
            review(self.path)

    def test_missing_handoff(self):
        file = self.path/"workspace.json"
        value = json.loads(file.read_text())
        value["model"]["people"][-1]["relationships"].pop()
        file.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError,"C4 handoffs"):
            review(self.path)
