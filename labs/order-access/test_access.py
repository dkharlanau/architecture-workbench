"""Exercise the resource policy using synthetic validation outcomes."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

spec = importlib.util.spec_from_file_location("order_access", Path(__file__).with_name("lab.py"))
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


class Access(unittest.TestCase):
    def test_both_roles_have_a_permitted_and_a_forbidden_action(self):
        for client, allowed, denied in (("sales", "read", "release"), ("dispatch", "release", "read")):
            self.assertEqual(lab.decide(client, client, "orders.read orders.release", allowed, "North"), "allow")
            self.assertEqual(lab.decide(client, client, "orders.read orders.release", denied, "North"), "role")

    def test_role_and_scope_are_independent(self):
        for scope in ("orders.read", "orders.release.more", "", None):
            self.assertEqual(lab.decide("dispatch", "dispatch", scope, "release", "North"), "scope")
        self.assertEqual(lab.decide("dispatch", "dispatch", "orders.release", "release", "South"), "site")

    def test_default_deny_and_binding(self):
        for args, reason in [
            ((None, "dispatch", "orders.release", "release", "North"), "transport"),
            (("dispatch", None, "orders.release", "release", "North"), "token"),
            (("sales", "dispatch", "orders.release", "release", "North"), "binding"),
            (("external", "external", "orders.release", "release", "North"), "identity"),
            (("dispatch", "dispatch", "orders.delete", "delete", "North"), "role"),
        ]:
            self.assertEqual(lab.decide(*args), reason)

    def test_matrix_records_only_authorised_effects_after_reopen(self):
        with TemporaryDirectory() as tmp:
            report = lab.simulate(Path(tmp))
        rows = report["runs"]
        self.assertEqual(len(rows), len(report["cases"]) * len(report["orders"]) * 2)
        for row in rows:
            with self.subTest(row=row):
                release = (row["case"], row["action"], row["order"]) == ("dispatch", "release", "R17")
                self.assertEqual(row["writes"], int(release))
                self.assertEqual(row["after"], "released" if release else report["orders"][row["order"]]["state"])
                if row["decision"] == "allow":
                    self.assertTrue(release or (row["case"] in ("sales", "wide") and
                                                row["action"] == "read" and row["order"] != "R18"))
        self.assertIn("state", {r["decision"] for r in rows})

    def test_release_rechecks_state_and_never_repeats(self):
        with TemporaryDirectory() as tmp:
            report = lab.simulate(Path(tmp))
        self.assertEqual(report["repeat"], {"decision": "state", "after": "released", "writes": 0})
