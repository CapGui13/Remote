"""Generate ephemeral synthetic TLS fixture material for Windows CI only."""
import pathlib
import subprocess
import sys
from test_lab_gateway import create_ca, issue

def main(root):
    root.mkdir(parents=True, exist_ok=True)
    ca_key, ca = create_ca(root, "framed-test-ca")
    server = issue(root, "server", ca_key, ca, True)
    client = issue(root, "client", ca_key, ca)
    other = issue(root, "other-client", ca_key, ca)
    for name, cert in (("ca", ca), ("server", server[0]), ("client", client[0]), ("other-client", other[0])):
        subprocess.run(["openssl", "x509", "-in", str(cert), "-outform", "DER", "-out", str(root / (name + ".der"))], check=True)
    for name, key in (("server", server[1]), ("client", client[1]), ("other-client", other[1])):
        subprocess.run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-in", str(key), "-outform", "DER", "-out", str(root / (name + "-key.der"))], check=True)

if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
