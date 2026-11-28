import ast
import pathlib
import unittest
from validate_config import validate

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMAGE = "rustdesk/rustdesk-server@sha256:" + "a" * 64

class PrivateConfigTests(unittest.TestCase):
    def test_allowed_private_ranges(self):
        for addr in ("10.0.0.2", "172.16.1.2", "192.168.1.5", "100.64.10.20"):
            self.assertEqual(str(validate(addr, IMAGE)), addr)

    def test_reject_unsafe_bind(self):
        for addr in ("", "0.0.0.0", "127.0.0.1", "8.8.8.8", "::", "169.254.1.2"):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                validate(addr, IMAGE)

    def test_reject_unpinned_or_untrusted_image(self):
        for image in ("", "rustdesk/rustdesk-server:latest", "other/image@sha256:" + "a"*64):
            with self.subTest(image=image), self.assertRaises(ValueError):
                validate("100.64.10.20", image)

    def test_compose_uses_private_bind_and_no_web_ports(self):
        config = (pathlib.Path(__file__).parent / "compose.yml").read_text()
        for port in ("21115:21115/tcp", "21116:21116/tcp", "21116:21116/udp", "21117:21117/tcp"):
            self.assertIn("${REMOTE_BIND_IP}:" + port, config)
        self.assertNotIn("network_mode:", config)
        self.assertEqual(config.count('"-k", "_"'), 2)
        self.assertNotIn("21118:", config)
        self.assertNotIn("21119:", config)

class IdentityTests(unittest.TestCase):
    def test_msi_guid_stability_and_separation(self):
        import uuid
        tree = ast.parse((ROOT / "res/msi/preprocess.py").read_text(encoding="utf-8"))
        func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "remote_component_guid")
        namespace = {"uuid": uuid}
        exec(compile(ast.Module(body=[func], type_ignores=[]), "<guid>", "exec"), namespace)
        guid = namespace["remote_component_guid"]
        self.assertEqual(guid("file", "DATA/A.dll"), guid("file", "data/a.dll"))
        self.assertNotEqual(guid("file", "data/a.dll"), guid("file", "data/b.dll"))
        self.assertNotEqual(guid("file", "data/a.dll"), guid("upstream", "data/a.dll"))
        self.assertNotEqual(uuid.uuid5(uuid.NAMESPACE_OID, "Remote.exe"), uuid.uuid5(uuid.NAMESPACE_OID, "RustDesk.exe"))
