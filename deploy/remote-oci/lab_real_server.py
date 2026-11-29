"""Exercise the actual pinned server through the loopback mTLS lab.

Only synthetic peers and inert byte strings; no desktop sessions or production
credentials. The caller must provide an isolated network namespace.
"""
import asyncio
import base64
import os
import pathlib
import subprocess
import sys
import tempfile
import time
from lab_ledger import LabLedger
import uuid

from lab_gateway import LabGateway, LAB_ALIAS, server_context, client_context, read_datagram, write_datagram, close_writer
from test_lab_gateway import create_ca, issue, fp

def varint(n):
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)

def field(n, payload):
    return varint(n * 8 + 2) + varint(len(payload)) + payload

def take_varint(buf, pos=0):
    value = 0
    for shift in range(0, 64, 7):
        if pos >= len(buf):
            raise ValueError("truncated varint")
        b = buf[pos]
        pos += 1
        value |= (b & 127) << shift
        if b < 128:
            return value, pos
    raise ValueError("oversized varint")

def envelope(data, expected):
    tag, pos = take_varint(data)
    if tag != expected * 8 + 2:
        raise AssertionError(f"expected protobuf field {expected}, got tag {tag}")
    length, pos = take_varint(data, pos)
    if pos + length != len(data):
        raise AssertionError("incorrect envelope length")
    return data[pos:]

def frame(data):
    n = len(data)
    head = 1 if n <= 63 else 2 if n <= 16383 else 3
    if n > 0x3fffff:
        raise ValueError("oversized lab frame")
    return ((n << 2) | (head - 1)).to_bytes(head, "little") + data

async def read_frame(reader):
    first = await asyncio.wait_for(reader.readexactly(1), 4)
    head = (first[0] & 3) + 1
    rest = await asyncio.wait_for(reader.readexactly(head - 1), 4)
    n = int.from_bytes(first + rest, "little") >> 2
    if n > 4096:
        raise ValueError("oversized lab response")
    return await asyncio.wait_for(reader.readexactly(n), 4)

async def run(state):
    os.umask(0o077)
    for args in (["ip", "route", "show", "default"], ["ip", "-6", "route", "show", "default"]):
        if subprocess.check_output(args, text=True).strip():
            raise RuntimeError("lab requires no default network route")
    public_key = (state / "id_ed25519.pub").read_text().strip().encode()
    if len(base64.b64decode(public_key, validate=True)) != 32:
        raise ValueError("invalid test server key")
    with tempfile.TemporaryDirectory(prefix="remote-tls-integration-") as directory:
        root = pathlib.Path(directory)
        ca_key, ca = create_ca(root, "lab-integration-ca")
        cert = issue(root, "server", ca_key, ca, True)
        a = issue(root, "device-a", ca_key, ca)
        b = issue(root, "device-b", ca_key, ca)
        native_device = issue(root, "device-native", ca_key, ca)
        identities = {fp(a[0]): b"labpeerA", fp(b[0]): b"labpeerB", fp(native_device[0]): b"labnative"}
        ledger = LabLedger.create(root / 'authorizations.json')
        for fingerprint, peer in identities.items():
            ledger.enroll(fingerprint, peer.decode('ascii'), int(time.time()) + 600)
        native_pair = str(uuid.uuid4()).encode()
        python_pair = str(uuid.uuid4()).encode()
        pairs = {native_pair: {fp(native_device[0]), fp(b[0])}, python_pair: {fp(a[0]), fp(b[0])}}
        gateway = LabGateway(server_context(ca, *cert), identities, backend_ip=LAB_ALIAS, registration_ids=identities, ledger=ledger,
                             relay_pairs=pairs, relay_key=public_key)
        port = await gateway.start()
        writers = []
        async def open_role(identity, role):
            reader, writer = await asyncio.open_connection("127.0.0.1", port,
                ssl=client_context(ca, *identity), server_hostname="remote.test",
                ssl_handshake_timeout=3)
            writers.append(writer)
            writer.write(bytes([role]))
            await writer.drain()
            return reader, writer
        try:
            # Even an enrolled third device cannot claim another test pairing.
            reader, writer = await open_role(a, 3)
            writer.write(frame(field(18, field(2, native_pair) + field(6, public_key))))
            await writer.drain()
            if await asyncio.wait_for(reader.read(1), 3) != b"" or gateway.backend_opens != 0:
                raise AssertionError("unapproved relay participant reached backend")
            print("PASS: unrelated enrolled certificate cannot claim lab relay pairing", flush=True)
            native = os.environ.get("REMOTE_NATIVE_LAB")
            if native:
                # The files are ephemeral. No private material enters the logs or repository.
                der_ca, der_cert, der_key = [root / n for n in ("ca.der", "device.der", "device-key.der")]
                for pem, der in ((ca, der_ca), (native_device[0], der_cert)):
                    subprocess.run(["openssl", "x509", "-in", str(pem), "-outform", "DER", "-out", str(der)], check=True)
                subprocess.run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-in", str(native_device[1]), "-outform", "DER", "-out", str(der_key)], check=True)
                b_cert, b_key = root / "b.der", root / "b-key.der"
                subprocess.run(["openssl", "x509", "-in", str(b[0]), "-outform", "DER", "-out", str(b_cert)], check=True)
                subprocess.run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-in", str(b[1]), "-outform", "DER", "-out", str(b_key)], check=True)
                _, unrelated_ca = create_ca(root, "unrelated-lab-ca")
                unrelated_der, server_der, server_key_der = [root / n for n in ("other-ca.der", "server.der", "server-key.der")]
                for pem, der in ((unrelated_ca, unrelated_der), (cert[0], server_der)):
                    subprocess.run(["openssl", "x509", "-in", str(pem), "-outform", "DER", "-out", str(der)], check=True)
                subprocess.run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-in", str(cert[1]), "-outform", "DER", "-out", str(server_key_der)], check=True)
                proc = await asyncio.create_subprocess_exec(native, f"127.0.0.1:{port}", str(der_ca), str(der_cert), str(der_key),
                                                            str(b_cert), str(b_key), native_pair.decode(), public_key.decode(),
                                                            str(unrelated_der), str(server_der), str(server_key_der))
                if await asyncio.wait_for(proc.wait(), 20) != 0:
                    raise RuntimeError("native TLS protocol checks failed")
            else:
                raise RuntimeError("native TLS lab executable missing")
            # Actual UDP registration and subsequent heartbeat on the same
            # tunnel. No password, control session or real device.
            for identity, peer in [(a, b"labpeerA"), (b, b"labpeerB")]:
                reader, writer = await open_role(identity, 4)
                registration = field(1, peer) + field(2, uuid.uuid4().bytes) + field(3, os.urandom(32))
                await write_datagram(writer, field(15, registration))
                result = envelope(await asyncio.wait_for(read_datagram(reader), 4), 16)
                if result not in (b"", b"\x08\x00"):
                    raise AssertionError("registration rejected: " + result.hex())
                await write_datagram(writer, field(6, field(1, peer)))
                heartbeat = envelope(await asyncio.wait_for(read_datagram(reader), 4), 7)
                if heartbeat not in (b"", b"\x10\x00"):
                    raise AssertionError("server did not recognize registered peer")
            print("PASS: two synthetic peers register and heartbeat through mTLS UDP", flush=True)
            reader, writer = await open_role(a, 4)
            await write_datagram(writer, field(6, field(1, b"labpeerB")))
            if await asyncio.wait_for(reader.read(1), 3) != b"":
                raise AssertionError("certificate A was permitted to register as peer B")
            print("PASS: registration under a different device identity refused", flush=True)

            # The ordinary ID listener supports a framed NAT response. Never
            # forward the separate loopback NAT/admin listener.
            reader, writer = await open_role(a, 2)
            writer.write(frame(field(20, b"")))
            await writer.drain()
            response = envelope(await read_frame(reader), 21)
            tag, pos = take_varint(response)
            returned_port, _ = take_varint(response, pos)
            if tag != 8 or not 1 <= returned_port <= 65535:
                raise AssertionError("invalid actual server NAT response")
            print("PASS: framed TCP request through authenticated ID path", flush=True)

            reader, writer = await open_role(a, 1)
            if await asyncio.wait_for(reader.read(1), 3) != b"":
                raise AssertionError("NAT/admin listener unexpectedly reachable")
            print("PASS: legacy NAT/admin role refused", flush=True)

            # Real hbbr pairs two laboratory connections and forwards inert
            # bytes in both directions. No application-control messages.
            request = frame(field(18, field(2, python_pair) + field(6, public_key)))
            ra, wa = await open_role(a, 3)
            wa.write(request)
            await wa.drain()
            rb, wb = await open_role(b, 3)
            wb.write(request)
            await wb.drain()
            # Whichever side registers first waits; sending a single payload
            # after both request frames avoids mixing framing and raw bytes.
            await asyncio.sleep(0.5)
            wa.write(b"lab-A")
            await wa.drain()
            if await asyncio.wait_for(rb.readexactly(5), 4) != b"lab-A":
                raise AssertionError("relay forward mismatch")
            wb.write(b"lab-B")
            await wb.drain()
            if await asyncio.wait_for(ra.readexactly(5), 4) != b"lab-B":
                raise AssertionError("relay reverse mismatch")
            print("PASS: actual relay carries inert bytes both ways", flush=True)

            gateway.revoke(fp(a[0]))
            if await asyncio.wait_for(ra.read(1), 4) != b"":
                raise AssertionError("revoked active relay still open")
            print("PASS: active relay tunnel closed on revocation", flush=True)
            if LabLedger.load(root / 'authorizations.json').lookup(fp(a[0])) is not None:
                raise AssertionError('revocation did not survive ledger reload')
            print('PASS: revocation persisted to owner-only laboratory ledger', flush=True)
        finally:
            for writer in reversed(writers):
                await close_writer(writer)
            await gateway.stop()

if __name__ == "__main__":
    asyncio.run(run(pathlib.Path(sys.argv[1])))
