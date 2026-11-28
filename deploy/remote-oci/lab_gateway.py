"""Loopback-only experimental TLS transport, not a production remote-access server.

No public listener, no arbitrary destinations, no automatic enrolment.
A real integration must preserve the application's own peer authentication.
"""
import asyncio
import hashlib
import ipaddress
import socket
import ssl
import struct
import subprocess
from lab_identity import registration_allowed, parse

MAX_DATAGRAM = 65507
MAX_CONNECTIONS = 32
MAX_DEVICE_CONNECTIONS = 4
TIMEOUT = 15
# Never forward the legacy NAT/admin listener 21115 over a loopback gateway.
TCP_ROLES = {2: 21116, 3: 21117}
UDP_ROLE = 4
LAB_ALIAS = '10.77.0.1'

def fingerprint(der):
    return hashlib.sha256(der).hexdigest()

def server_context(ca, cert, key):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.num_tickets = 0
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(cafile=str(ca))
    ctx.load_cert_chain(str(cert), str(key))
    return ctx

def client_context(ca, cert=None, key=None):
    ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=str(ca))
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    if cert is not None:
        ctx.load_cert_chain(str(cert), str(key))
    return ctx

async def read_datagram(reader):
    size = struct.unpack("!H", await reader.readexactly(2))[0]
    if not 0 < size <= MAX_DATAGRAM:
        raise ValueError("invalid datagram length")
    return await reader.readexactly(size)

async def write_datagram(writer, payload):
    if not 0 < len(payload) <= MAX_DATAGRAM:
        raise ValueError("invalid datagram length")
    writer.write(struct.pack("!H", len(payload)) + payload)
    await writer.drain()

async def close_writer(writer):
    writer.close()
    try:
        await asyncio.wait_for(writer.wait_closed(), 2)
    except (OSError, TimeoutError, ssl.SSLError):
        pass

async def race(*coros):
    tasks = [asyncio.create_task(c) for c in coros]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.result()
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

class LabGateway:
    """Fixed roles, per-device certificates, and revocation of active lab streams."""
    def __init__(self, ctx, allowed, backend_ip="127.0.0.1", tcp_ports=None, udp_port=21116, registration_ids=None, ledger=None, relay_pairs=None, relay_key=None):
        addr = ipaddress.ip_address(backend_ip)
        if addr.version != 4:
            raise ValueError("lab backend must be IPv4")
        # RustDesk's relay treats a loopback source as its admin interface.
        # Permit only our exact disposable namespace alias, never a remote
        # address. Require no default routes and verify alias belongs to lo.
        if not addr.is_loopback:
            if str(addr) != LAB_ALIAS:
                raise ValueError("backend outside isolated lab")
            for family in ("-4", "-6"):
                if subprocess.check_output(["ip", family, "route", "show", "default"], text=True).strip():
                    raise ValueError("lab namespace must have no default routes")
            addrs = subprocess.check_output(["ip", "-o", "-4", "addr", "show", "dev", "lo"], text=True)
            if LAB_ALIAS + "/32" not in addrs.split():
                raise ValueError("isolated lab alias missing")
        self.ctx = ctx
        self.allowed = set(allowed)
        self.ledger = ledger
        if ledger is not None and registration_ids is None:
            raise ValueError("ledger requires explicit registration identities")
        self.registration_ids = None if registration_ids is None else dict(registration_ids)
        if self.registration_ids is not None and (set(self.registration_ids) != self.allowed or len(set(self.registration_ids.values())) != len(self.allowed)):
            raise ValueError("registration identities must be unique and explicitly authorized")
        # The real-server laboratory accepts only explicitly prepared test
        # operations. Generic echo-server tests remain separate.
        self.relay_pairs = None if relay_pairs is None else {k: frozenset(v) for k, v in relay_pairs.items()}
        self.relay_key = relay_key
        self.relay_claims = set()
        if self.relay_pairs is not None:
            if ledger is None or not isinstance(relay_key, bytes) or len(relay_key) != 44:
                raise ValueError("invalid test relay policy")
            if any(not isinstance(k, bytes) or len(k) != 36 or len(v) != 2 or not v <= self.allowed
                   for k, v in self.relay_pairs.items()):
                raise ValueError("invalid test relay pairing")
        elif not addr.is_loopback:
            raise ValueError("real server lab needs explicit test relay policy")
        self.backend_ip = str(addr)
        self.tcp_ports = dict(TCP_ROLES if tcp_ports is None else tcp_ports)
        if set(self.tcp_ports) != set(TCP_ROLES):
            raise ValueError("invalid role table")
        self.udp_port = udp_port
        self.source = (self.backend_ip, 0)
        self.active = {}
        self.listener = None
        self.backend_opens = 0

    async def start(self):
        self.listener = await asyncio.start_server(
            self.handle, "127.0.0.1", 0, ssl=self.ctx,
            ssl_handshake_timeout=3, limit=65536)
        return self.listener.sockets[0].getsockname()[1]

    def authorized(self, device):
        if device not in self.allowed:
            return False
        return self.ledger is None or self.ledger.lookup(device) == self.registration_ids.get(device)

    def revoke(self, device):
        if self.ledger is not None:
            self.ledger.revoke(device)
        self.allowed.discard(device)
        for writer, fp in list(self.active.items()):
            if fp == device:
                writer.close()

    async def stop(self):
        if self.listener:
            self.listener.close()
            await self.listener.wait_closed()
        for writer in list(self.active):
            writer.close()
        for writer in list(self.active):
            await close_writer(writer)

    async def handle(self, reader, writer):
        try:
            tls = writer.get_extra_info("ssl_object")
            cert = tls.getpeercert(binary_form=True) if tls else None
            fp = fingerprint(cert) if cert else None
            if (not self.authorized(fp) or len(self.active) >= MAX_CONNECTIONS
                    or sum(v == fp for v in self.active.values()) >= MAX_DEVICE_CONNECTIONS):
                return
            self.active[writer] = fp
            role = (await asyncio.wait_for(reader.readexactly(1), 3))[0]
            if not self.authorized(fp):
                return
            async def monitor():
                while self.authorized(fp):
                    await asyncio.sleep(0.25)
            if role in self.tcp_ports:
                await race(self.tcp(reader, writer, role, fp), monitor())
            elif role == UDP_ROLE:
                await race(self.udp(reader, writer, fp), monitor())
        except (OSError, TimeoutError, asyncio.IncompleteReadError, ValueError):
            pass
        finally:
            self.active.pop(writer, None)
            await close_writer(writer)

    async def approved_test_frame(self, reader, role, fp):
        first = await asyncio.wait_for(reader.readexactly(1), 3)
        count = (first[0] & 3) + 1
        header = first + await asyncio.wait_for(reader.readexactly(count - 1), 3)
        size = int.from_bytes(header, "little") >> 2
        if not 0 < size <= 1024:
            raise ValueError("invalid laboratory frame length")
        payload = await asyncio.wait_for(reader.readexactly(size), 3)
        # Exact wire encoding for the one permitted ID test request.
        if role == 2:
            if payload != b"\xa2\x01\x00":
                raise ValueError("unsupported ID test operation")
        elif role == 3:
            outer = parse(payload)
            if set(outer) != {18} or not isinstance(outer[18], bytes):
                raise ValueError("unsupported relay test operation")
            request = parse(outer[18])
            if set(request) != {2, 6} or not isinstance(request[2], bytes) or request[6] != self.relay_key:
                raise ValueError("invalid relay test request")
            pair = request[2]
            if fp not in self.relay_pairs.get(pair, ()) or (pair, fp) in self.relay_claims:
                raise ValueError("unapproved or duplicate test relay participant")
            if not all(self.authorized(device) for device in self.relay_pairs[pair]):
                raise ValueError("test relay participant not authorized")
            self.relay_claims.add((pair, fp))
        else:
            raise ValueError("unsupported test role")
        return header + payload

    async def tcp(self, reader, writer, role, fp):
        prefix = b""
        if self.relay_pairs is not None:
            prefix = await self.approved_test_frame(reader, role, fp)
        if not self.authorized(fp):
            raise ValueError("device authorization expired")
        backend_reader, backend_writer = await asyncio.wait_for(
            asyncio.open_connection(self.backend_ip, self.tcp_ports[role], local_addr=self.source), 3)
        self.backend_opens += 1
        async def pump(src, dst):
            while True:
                data = await asyncio.wait_for(src.read(65536), TIMEOUT)
                if not data:
                    return
                dst.write(data)
                await asyncio.wait_for(dst.drain(), TIMEOUT)
        try:
            if prefix:
                backend_writer.write(prefix)
                await asyncio.wait_for(backend_writer.drain(), 3)
            if self.relay_pairs is not None and role == 2:
                # A single bounded request, no further arbitrary client data.
                await pump(backend_reader, writer)
            else:
                await race(pump(reader, backend_writer), pump(backend_reader, writer))
        finally:
            await close_writer(backend_writer)

    async def udp(self, reader, writer, fp):
        loop = asyncio.get_running_loop()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setblocking(False)
            sock.bind(self.source)
            await loop.sock_connect(sock, (self.backend_ip, self.udp_port))
            self.backend_opens += 1
            async def to_backend():
                while True:
                    data = await asyncio.wait_for(read_datagram(reader), TIMEOUT)
                    if self.registration_ids is not None and not registration_allowed(data, self.registration_ids.get(fp)):
                        raise ValueError("registration identity rejected")
                    if not self.authorized(fp):
                        raise ValueError("device revoked or expired")
                    await loop.sock_sendall(sock, data)
            async def to_client():
                while True:
                    data = await asyncio.wait_for(loop.sock_recv(sock, 65536), TIMEOUT)
                    await asyncio.wait_for(write_datagram(writer, data), TIMEOUT)
            await race(to_backend(), to_client())
