import pathlib
import tempfile
import unittest
from lab_ledger import LabLedger

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = pathlib.Path(self.tmp.name) / "ledger.json"
        self.now = 100
        self.clock = lambda: self.now
        self.ledger = LabLedger.create(self.path, self.clock)
        self.a, self.b = "a"*64, "b"*64

    def test_explicit_enrollment_persists(self):
        self.assertIsNone(self.ledger.lookup(self.a))
        self.ledger.enroll(self.a, "labpeerA", 200)
        self.assertEqual(LabLedger.load(self.path, self.clock).lookup(self.a), b"labpeerA")
        with self.assertRaises(FileExistsError):
            LabLedger.create(self.path)

    def test_duplicates_fail_without_overwrite(self):
        self.ledger.enroll(self.a, "labpeerA", 200)
        with self.assertRaises(ValueError):
            self.ledger.enroll(self.b, "labpeerA", 200)
        with self.assertRaises(ValueError):
            self.ledger.enroll(self.a, "labpeerB", 200)
        self.assertIsNone(LabLedger.load(self.path, self.clock).lookup(self.b))

    def test_expiry(self):
        self.ledger.enroll(self.a, "labpeerA", 200)
        self.now = 200
        self.assertIsNone(self.ledger.lookup(self.a))
        with self.assertRaises(ValueError):
            self.ledger.enroll(self.b, "labpeerB", 200)

    def test_renewal_and_revocation_survive_reload(self):
        self.ledger.enroll(self.a, "labpeerA", 200)
        self.ledger.renew(self.a, self.b, 300)
        again = LabLedger.load(self.path, self.clock)
        self.assertIsNone(again.lookup(self.a))
        self.assertEqual(again.lookup(self.b), b"labpeerA")
        with self.assertRaises(ValueError):
            again.enroll(self.a, "labpeerB", 400)
        again.revoke(self.b)
        self.assertIsNone(LabLedger.load(self.path, self.clock).lookup(self.b))

    def test_expired_or_revoked_credential_cannot_renew(self):
        self.ledger.enroll(self.a, "labpeerA", 200)
        self.now = 200
        with self.assertRaises(ValueError):
            self.ledger.renew(self.a, self.b, 400)
        self.assertIsNone(self.ledger.lookup(self.a))
        self.assertIsNone(self.ledger.lookup(self.b))
        self.ledger.revoke(self.a)
        with self.assertRaises(ValueError):
            self.ledger.renew(self.a, self.b, 400)
        self.assertIsNone(LabLedger.load(self.path, self.clock).lookup(self.b))

    def test_bad_input_and_permissions(self):
        for fp, peer in [("bad", "labpeerA"), (self.a, "bad/path"), (self.a, "123456")]:
            with self.assertRaises(ValueError):
                self.ledger.enroll(fp, peer, 200)
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            LabLedger.load(self.path, self.clock)

    def test_stale_snapshot_cannot_undo_revocation(self):
        self.ledger.enroll(self.a, "labpeerA", 200)
        stale = LabLedger.load(self.path, self.clock)
        self.ledger.revoke(self.a)
        with self.assertRaises(ValueError):
            stale.enroll(self.b, "labpeerB", 300)
        current = LabLedger.load(self.path, self.clock)
        self.assertIsNone(current.lookup(self.a))
        self.assertIsNone(current.lookup(self.b))

    def test_changed_directory_permissions_refuse_mutation(self):
        self.path.parent.chmod(0o755)
        try:
            with self.assertRaises(ValueError):
                self.ledger.enroll(self.a, "labpeerA", 200)
        finally:
            self.path.parent.chmod(0o700)
        self.assertIsNone(LabLedger.load(self.path, self.clock).lookup(self.a))

    def test_hardlinked_ledger_rejected(self):
        alias = self.path.with_name("hardlink")
        alias.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            LabLedger.load(self.path, self.clock)

    def test_duplicate_json_and_symlink_rejected(self):
        self.path.write_text('{"version":1,"version":1,"records":{}}')
        with self.assertRaises(ValueError):
            LabLedger.load(self.path, self.clock)
        alias = self.path.with_name("alias")
        alias.symlink_to(self.path)
        with self.assertRaises(OSError):
            LabLedger.load(alias, self.clock)
