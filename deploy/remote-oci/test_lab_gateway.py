"""Real TLS sockets with disposable private CA and per-device certificates."""
import asyncio
import pathlib
import ssl
import subprocess
import tempfile
import unittest
from lab_ledger import LabLedger
from lab_gateway import (LabGateway, server_context, client_context, fingerprint,
                         read_datagram, write_datagram, close_writer)

def openssl(*args):
    subprocess.run(["openssl", *map(str, args)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def create_ca(root, name):
    key, cert = root / (name + ".key"), root / (name + ".crt")
    openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", "/CN=" + name, "-keyout", key, "-out", cert,
            "-addext", "basicConstraints=critical,CA:TRUE",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    return key, cert

def issue(root, name, ca_key, ca_cert, server=False):
    key, csr, cert, ext = (root / (name + s) for s in (".key", ".csr", ".crt", ".ext"))
    openssl("req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=" + name,
            "-keyout", key, "-out", csr)
    ext.write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage="
                   + ("serverAuth\nsubjectAltName=DNS:remote.test\n" if server else "clientAuth\n"))
    openssl("x509", "-req", "-in", csr, "-CA", ca_cert, "-CAkey", ca_key,
            "-CAcreateserial", "-out", cert, "-days", "1", "-extfile", ext)
    return cert, key

def fp(cert):
    return fingerprint(ssl.PEM_cert_to_DER_cert(cert.read_text()))

class EchoUDP(asyncio.DatagramProtocol):
    def connection_made(self, transport):
        self.transport = transport
    def datagram_received(self, data, addr):
        self.transport.sendto(data, addr)

async def echo_tcp(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    finally:
        await close_writer(writer)

class GatewayTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = pathlib.Path(cls.tmp.name)
        key, cls.ca = create_ca(root, "lab-ca")
        cls.server = issue(root, "server", key, cls.ca, True)
        cls.a = issue(root, "a", key, cls.ca)
        cls.b = issue(root, "b", key, cls.ca)
        cls.unlisted = issue(root, "unlisted", key, cls.ca)
        other_key, cls.other_ca = create_ca(root, "other-ca")
        cls.other = issue(root, "other", other_key, cls.other_ca)

    async def asyncSetUp(self):
        self.echo = await asyncio.start_server(echo_tcp, "127.0.0.1", 0)
        async def close_echo():
            self.echo.close()
            await self.echo.wait_closed()
        self.addAsyncCleanup(close_echo)
        port = self.echo.sockets[0].getsockname()[1]
        loop = asyncio.get_running_loop()
        self.udp, _ = await loop.create_datagram_endpoint(EchoUDP, local_addr=("127.0.0.1", 0))
        self.addCleanup(self.udp.close)
        self.gateway = LabGateway(server_context(self.ca, *self.server),
                                  {fp(self.a[0]), fp(self.b[0])},
                                  tcp_ports={2: port, 3: port},
                                  udp_port=self.udp.get_extra_info("sockname")[1])
        self.port = await self.gateway.start()
        self.addAsyncCleanup(self.gateway.stop)

    async def connect(self, identity=None, ca=None, name="remote.test"):
        ctx = client_context(ca or self.ca, *(identity or (None, None)))
        return await asyncio.open_connection("127.0.0.1", self.port,
                    ssl=ctx, server_hostname=name, ssl_handshake_timeout=3)

    async def rejected(self, identity=None, ca=None, name="remote.test", role=2):
        writer = None
        try:
            reader, writer = await self.connect(identity, ca, name)
            writer.write(bytes([role]) + b"probe")
            await writer.drain()
            self.assertEqual(await asyncio.wait_for(reader.read(5), 3), b"")
        except (OSError, ssl.SSLError, ConnectionError):
            pass
        finally:
            if writer:
                await close_writer(writer)
        self.assertEqual(self.gateway.backend_opens, 0)

    async def test_tcp_bidirectional(self):
        reader, writer = await self.connect(self.a)
        try:
            writer.write(b"\x03hello")
            await writer.drain()
            self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"hello")
            self.assertEqual(writer.get_extra_info("ssl_object").version(), "TLSv1.3")
        finally:
            await close_writer(writer)

    async def test_udp_datagram_boundaries(self):
        reader, writer = await self.connect(self.b)
        try:
            writer.write(b"\x04")
            await write_datagram(writer, b"one")
            await write_datagram(writer, b"two-two")
            self.assertEqual(await asyncio.wait_for(read_datagram(reader), 3), b"one")
            self.assertEqual(await asyncio.wait_for(read_datagram(reader), 3), b"two-two")
        finally:
            await close_writer(writer)

    async def test_no_certificate(self):
        await self.rejected()

    async def test_wrong_ca(self):
        await self.rejected(self.other)

    async def test_unlisted_certificate(self):
        await self.rejected(self.unlisted)

    async def test_wrong_server_name(self):
        await self.rejected(self.a, name="wrong.test")

    async def test_wrong_server_ca(self):
        await self.rejected(self.a, ca=self.other_ca)

    async def test_unknown_role(self):
        await self.rejected(self.a, role=99)

    async def test_legacy_nat_admin_role_is_forbidden(self):
        await self.rejected(self.a, role=1)

    async def test_arbitrary_backend_is_forbidden(self):
        ctx = server_context(self.ca, *self.server)
        for address in ("192.0.2.1", "10.77.0.2", "::1"):
            with self.assertRaises(ValueError):
                LabGateway(ctx, {fp(self.a[0])}, backend_ip=address)

    async def test_active_revocation(self):
        reader, writer = await self.connect(self.a)
        try:
            writer.write(b"\x02hello")
            await writer.drain()
            self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"hello")
            self.gateway.revoke(fp(self.a[0]))
            self.assertEqual(await asyncio.wait_for(reader.read(1), 3), b"")
        finally:
            await close_writer(writer)
        before = self.gateway.backend_opens
        reader, writer = await self.connect(self.a)
        try:
            writer.write(b"\x02again")
            await writer.drain()
            self.assertEqual(await asyncio.wait_for(reader.read(1), 3), b"")
            self.assertEqual(self.gateway.backend_opens, before)
        finally:
            await close_writer(writer)
        reader, writer = await self.connect(self.b)
        try:
            writer.write(b"\x02still")
            await writer.drain()
            self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"still")
        finally:
            await close_writer(writer)


    async def test_active_expiry_closes_existing_tls_connection(self):
        # Synthetic clock; no reliance on timing of certificate expiry.
        with tempfile.TemporaryDirectory() as directory:
            clock = [100]
            ledger = LabLedger.create(pathlib.Path(directory) / "ledger.json", lambda: clock[0])
            a, b = fp(self.a[0]), fp(self.b[0])
            ledger.enroll(a, "labpeerA", 200)
            ledger.enroll(b, "labpeerB", 300)
            port = self.echo.sockets[0].getsockname()[1]
            gateway = LabGateway(server_context(self.ca, *self.server), {a, b},
                tcp_ports={2: port, 3: port},
                registration_ids={a: b"labpeerA", b: b"labpeerB"}, ledger=ledger)
            self.port = await gateway.start()
            try:
                reader, writer = await self.connect(self.a)
                try:
                    writer.write(b"\x02hello")
                    await writer.drain()
                    self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"hello")
                    clock[0] = 200
                    self.assertEqual(await asyncio.wait_for(reader.read(1), 3), b"")
                finally:
                    await close_writer(writer)
                before = gateway.backend_opens
                reader, writer = await self.connect(self.a)
                try:
                    writer.write(b"\x02again")
                    await writer.drain()
                    self.assertEqual(await asyncio.wait_for(reader.read(1), 3), b"")
                    self.assertEqual(gateway.backend_opens, before)
                finally:
                    await close_writer(writer)
                reader, writer = await self.connect(self.b)
                try:
                    writer.write(b"\x02still")
                    await writer.drain()
                    self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"still")
                finally:
                    await close_writer(writer)
            finally:
                await gateway.stop()

    async def test_revocation_closes_all_device_streams(self):
        # Only inert loopback echo traffic; never a desktop session.
        clients = []
        try:
            for identity, role in [(self.a, 2), (self.a, 3), (self.b, 2)]:
                reader, writer = await self.connect(identity)
                clients.append((reader, writer))
                writer.write(bytes([role]) + b"probe")
                await writer.drain()
                self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"probe")
            self.gateway.revoke(fp(self.a[0]))
            for reader, _ in clients[:2]:
                self.assertEqual(await asyncio.wait_for(reader.read(1), 3), b"")
            reader, writer = clients[2]
            writer.write(b"still")
            await writer.drain()
            self.assertEqual(await asyncio.wait_for(reader.readexactly(5), 3), b"still")
        finally:
            for _, writer in clients:
                await close_writer(writer)

    async def test_invalid_datagram_lengths_close_stream(self):
        # A zero length and a length exceeding the UDP maximum are rejected.
        for header in (b"\x00\x00", b"\xff\xff"):
            with self.subTest(header=header):
                reader, writer = await self.connect(self.b)
                try:
                    writer.write(b"\x04" + header)
                    await writer.drain()
                    self.assertEqual(await asyncio.wait_for(reader.read(1), 3), b"")
                finally:
                    await close_writer(writer)
