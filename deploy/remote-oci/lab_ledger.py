"""Offline owner-managed authorization ledger for disposable TLS laboratories.
No network enrollment, no certificate issuance, no production deployment.
One trusted writer in an owner-only directory; not a multi-process database.
"""
import json
import os
import pathlib
import re
import stat
import tempfile
import time

MAX_BYTES = 256 * 1024
MAX_RECORDS = 512

def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result

def validate(records):
    if not isinstance(records, dict) or len(records) > MAX_RECORDS:
        raise ValueError("invalid authorization records")
    peers = set()
    for fp, record in records.items():
        if not isinstance(fp, str) or not re.fullmatch(r"[a-f0-9]{64}", fp):
            raise ValueError("invalid fingerprint")
        if not isinstance(record, dict) or set(record) != {"peer", "expires", "revoked"}:
            raise ValueError("invalid record")
        peer, expires, revoked = record["peer"], record["expires"], record["revoked"]
        if not isinstance(peer, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{5,63}", peer):
            raise ValueError("invalid peer")
        if type(expires) is not int or not 0 < expires < 2**53 or type(revoked) is not bool:
            raise ValueError("invalid record state")
        if not revoked:
            if peer in peers:
                raise ValueError("duplicate active peer")
            peers.add(peer)

class LabLedger:
    def __init__(self, path, records, clock=time.time):
        self.path = pathlib.Path(path)
        self.clock = clock
        validate(records)
        self.records = {k: dict(v) for k, v in records.items()}
        self.check_parent()

    def check_parent(self):
        parent = self.path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) & 0o077:
            raise ValueError("ledger directory must be a real owner-only directory")

    @classmethod
    def create(cls, path, clock=time.time):
        obj = cls(path, {}, clock)
        # Exclusive creation; never replace an existing authorization ledger.
        fd = os.open(obj.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(b'{"version":1,"records":{}}\n')
            stream.flush()
            os.fsync(stream.fileno())
        return obj

    @classmethod
    def load(cls, path, clock=time.time):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(stream.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077:
                raise ValueError("ledger must be owner-only regular file")
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("oversized ledger")
        data = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(data, dict) or set(data) != {"version", "records"} or type(data["version"]) is not int or data["version"] != 1:
            raise ValueError("unsupported ledger version")
        return cls(path, data["records"], clock)

    def commit(self, records):
        self.check_parent()
        # Detect a changed or replaced snapshot before writing. This is a
        # single-writer lab guard, not a transactional multi-writer lock.
        if LabLedger.load(self.path, self.clock).records != self.records:
            raise ValueError("ledger snapshot changed; reload explicitly")
        validate(records)
        data = json.dumps({"version": 1, "records": records}, sort_keys=True, separators=(",", ":")).encode()
        if len(data) > MAX_BYTES:
            raise ValueError("oversized ledger")
        fd, name = tempfile.mkstemp(prefix=".lab-ledger-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
            self.records = records
            directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def enroll(self, fp, peer, expires):
        if fp in self.records or type(expires) is not int or expires <= self.clock():
            raise ValueError("fingerprint already known or expired")
        updated = dict(self.records)
        updated[fp] = {"peer": peer, "expires": expires, "revoked": False}
        self.commit(updated)

    def lookup(self, fp):
        row = self.records.get(fp)
        if row and not row["revoked"] and self.clock() < row["expires"]:
            return row["peer"].encode("ascii")
        return None

    def revoke(self, fp):
        row = self.records.get(fp)
        if row is None:
            raise ValueError("unknown fingerprint")
        updated = dict(self.records)
        updated[fp] = dict(row, revoked=True)
        self.commit(updated)

    def renew(self, old, new, expires):
        row = self.records.get(old)
        now = self.clock()
        if row is None or row["revoked"] or row["expires"] <= now or new in self.records or type(expires) is not int or expires <= now:
            raise ValueError("invalid renewal")
        updated = dict(self.records)
        updated[old] = dict(row, revoked=True)
        updated[new] = {"peer": row["peer"], "expires": expires, "revoked": False}
        self.commit(updated)
