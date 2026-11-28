import hashlib
import pathlib
import tempfile
import unittest
import zipfile
import stage_server as s

class StageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.zip = self.root / "server.zip"
        self.dest = self.root / "stage"

    def make(self, arch=62, duplicate=False):
        elf = b"\x7fELF\x02\x01" + bytes(12) + arch.to_bytes(2, "little")
        with zipfile.ZipFile(self.zip, "w") as z:
            z.writestr("nested/hbbs", elf)
            z.writestr("nested/hbbr", elf)
            z.writestr("../../unwanted", b"no")
            if duplicate:
                z.writestr("other/hbbs", elf)
        return hashlib.sha256(self.zip.read_bytes()).hexdigest()

    def test_extract_only_named_binaries(self):
        s.extract_verified(self.zip, self.dest, self.make(), "amd64")
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["hbbr", "hbbs"])

    def test_wrong_hash(self):
        self.make()
        with self.assertRaises(ValueError):
            s.extract_verified(self.zip, self.dest, "0"*64, "amd64")
        self.assertFalse(self.dest.exists())

    def test_wrong_architecture(self):
        with self.assertRaises(ValueError):
            s.extract_verified(self.zip, self.dest, self.make(183), "amd64")
        self.assertFalse(self.dest.exists())

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            s.extract_verified(self.zip, self.dest, self.make(duplicate=True), "amd64")
        self.assertFalse(self.dest.exists())

    def test_arm(self):
        s.extract_verified(self.zip, self.dest, self.make(183), "arm64")
        self.assertTrue((self.dest / "hbbs").is_file())
