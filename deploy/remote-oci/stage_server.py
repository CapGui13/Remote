#!/usr/bin/env python3
"""Stage pinned upstream server binaries only; never start services or open ports."""
import argparse
import hashlib
import pathlib
import platform
import shutil
import stat
import tempfile
import urllib.request
import zipfile

VERSION = "1.1.16"
ASSETS = {
    "amd64": ("rustdesk-server-linux-amd64.zip", "0565c41affe6c3f409b0bddfaf5a24ccbf3f64f5f8e3fec250b69a0d5f6bdbcf"),
    "arm64": ("rustdesk-server-linux-arm64v8.zip", "6a4ae3c5ca257a4278ded72fd17eb2ca4eeb0356a5425e63a3e7fcb0ec6c155c"),
}
ARCHES = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
BINARIES = ("hbbs", "hbbr")
MAX_ARCHIVE = 100 * 1024 * 1024
MAX_BINARY = 80 * 1024 * 1024

def extract_verified(archive, dest, digest, arch):
    if archive.stat().st_size > MAX_ARCHIVE:
        raise ValueError("archive too large")
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError("archive hash mismatch")
    # Extract only two named files, never archive paths or symlinks.
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tmp = pathlib.Path(tmp)
        for name in BINARIES:
            matches = [i for i in z.infolist() if pathlib.PurePosixPath(i.filename).name == name]
            if len(matches) != 1:
                raise ValueError("missing or duplicate binary: " + name)
            entry = matches[0]
            if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16) or entry.file_size > MAX_BINARY:
                raise ValueError("invalid binary entry")
            target = tmp / name
            with z.open(entry) as src, target.open("xb") as out:
                shutil.copyfileobj(src, out)
            with target.open("rb") as f:
                h = f.read(20)
            machine = {"amd64": 62, "arm64": 183}[arch]
            if len(h) != 20 or h[:6] != b"\x7fELF\x02\x01" or int.from_bytes(h[18:20], "little") != machine:
                raise ValueError("wrong binary architecture")
            target.chmod(0o755)
        dest.mkdir(mode=0o700, exist_ok=False)
        try:
            for name in BINARIES:
                (tmp / name).rename(dest / name)
        except Exception:
            shutil.rmtree(dest)
            raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=pathlib.Path, required=True)
    parser.add_argument("--arch", choices=ASSETS, default=ARCHES.get(platform.machine().lower()))
    parser.add_argument("--archive", type=pathlib.Path, help="Optional pre-downloaded pinned archive")
    args = parser.parse_args()
    if not args.arch:
        parser.error("unsupported CPU architecture")
    if args.dest.exists() or args.dest.is_symlink() or not args.dest.parent.is_dir():
        parser.error("destination must be absent and its parent must exist")
    name, digest = ASSETS[args.arch]
    with tempfile.TemporaryDirectory() as tmp:
        archive = args.archive
        if archive is None:
            archive = pathlib.Path(tmp) / name
            url = f"https://github.com/rustdesk/rustdesk-server/releases/download/{VERSION}/{name}"
            with urllib.request.urlopen(url, timeout=60) as response, archive.open("xb") as out:
                remaining = MAX_ARCHIVE
                while chunk := response.read(1024 * 1024):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise ValueError("archive too large")
                    out.write(chunk)
        extract_verified(archive, args.dest, digest, args.arch)
    print(f"Verified {VERSION} {args.arch}; binaries staged, NOT started")

if __name__ == "__main__":
    main()
