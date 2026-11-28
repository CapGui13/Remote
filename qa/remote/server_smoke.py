"""Disposable server smoke test; run only inside an isolated network namespace."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HOST = "10.77.0.1"
PORTS = (21115, 21116, 21117)
DIGEST = "0565c41affe6c3f409b0bddfaf5a24ccbf3f64f5f8e3fec250b69a0d5f6bdbcf"
ROOT = Path(sys.argv[1]).resolve()
REPORT = Path(sys.argv[2]).resolve()
processes = []
checks = {}

def require(condition, label):
    checks[label] = "PASS" if condition else "FAIL"
    if not condition:
        raise RuntimeError(label)
    print("PASS:", label, flush=True)

def tcp_ready(port):
    try:
        with socket.create_connection((HOST, port), timeout=0.4):
            return True
    except OSError:
        return False

def wait_for(predicate, label, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            require(True, label)
            return
        time.sleep(0.25)
    require(False, label)

def stop_all():
    for proc in reversed(processes):
        if proc.poll() is None:
            proc.terminate()
    for proc in processes:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    processes.clear()

def start(name, args, state):
    path = ROOT / name
    # Logs stay in the temporary workspace and are never uploaded.
    with (state / (name + ".log")).open("ab") as log:
        proc = subprocess.Popen([str(path), *args], cwd=state,
                                stdout=log, stderr=subprocess.STDOUT)
    processes.append(proc)
    return proc

def read_key(state):
    return base64.b64decode((state / "id_ed25519.pub").read_text().strip(), validate=True)

def udp_ready():
    out = subprocess.check_output(["ss", "-H", "-lun"], text=True)
    return any(":" + str(21116) in line.split()[3] for line in out.splitlines() if len(line.split()) >= 4)

def main():
    os.umask(0o077)
    require(os.getuid() != 0, "server runs without root")
    require(not subprocess.check_output(["ip", "route", "show", "default"], text=True).strip(), "no IPv4 default route")
    require(not subprocess.check_output(["ip", "-6", "route", "show", "default"], text=True).strip(), "no IPv6 default route")
    require(not any(tcp_ready(p) for p in PORTS), "test ports initially closed")
    with tempfile.TemporaryDirectory(prefix="remote-server-smoke-") as directory:
        state = Path(directory)
        try:
            hbbs = start("hbbs", ["-r", HOST + ":21117", "-k", "_"], state)
            wait_for(lambda: (state / "id_ed25519.pub").is_file() and (state / "id_ed25519").is_file(), "server generates key pair")
            wait_for(lambda: tcp_ready(21115) and tcp_ready(21116), "ID and NAT TCP listeners")
            first = read_key(state)
            require(len(first) == 32, "public key decodes to 32 bytes")
            # The pinned 1.1.16 listener waits for a client frame. The strict
            # client waits for a server-signed KeyExchange first. This negative
            # observation is a release blocker, NOT a security compatibility pass.
            with socket.create_connection((HOST, 21116), timeout=1) as conn:
                conn.settimeout(1.0)
                try:
                    initial = conn.recv(1)
                except socket.timeout:
                    initial = None
                require(initial is None, "legacy server sends no initial signalling frame within one second")
            require((state / "id_ed25519").stat().st_mode & 0o077 == 0, "private key not readable by group or others")
            hbbr = start("hbbr", ["-k", "_"], state)
            wait_for(lambda: tcp_ready(21117), "relay TCP listener")
            wait_for(udp_ready, "ID UDP listener")
            require(hbbs.poll() is None and hbbr.poll() is None, "both server processes alive")
            integration = Path(__file__).resolve().parents[2] / "deploy" / "remote-oci" / "lab_real_server.py"
            try:
                subprocess.run([sys.executable, str(integration), str(state)], check=True, timeout=60)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                require(False, "authenticated transport with actual server")
            require(True, "authenticated transport with actual server")
            stop_all()
            wait_for(lambda: not any(tcp_ready(p) for p in PORTS), "ports close after shutdown")
            hbbs = start("hbbs", ["-r", HOST + ":21117", "-k", "_"], state)
            wait_for(lambda: tcp_ready(21115) and tcp_ready(21116), "ID server restarts")
            require(read_key(state) == first, "server public key persists across restart")
            hbbr = start("hbbr", ["-k", "_"], state)
            wait_for(lambda: tcp_ready(21117) and udp_ready(), "relay and UDP restart")
            require(hbbs.poll() is None and hbbr.poll() is None, "both restarted processes alive")
        finally:
            stop_all()
    wait_for(lambda: not any(tcp_ready(p) for p in PORTS), "final cleanup closes ports")

if __name__ == "__main__":
    try:
        main()
    finally:
        REPORT.write_text(json.dumps({
            "server_release": "1.1.16",
            "expected_archive_sha256": DIGEST,
            "checks": checks,
            "oci_strict_signalling_compatibility": "BLOCKED: 1.1.16 lacks server-first authenticated key exchange",
            "not_tested": ["Windows client connection", "desktop authentication handshake", "actual desktop session", "VPN deployment", "unattended access", "Windows reboot"],
        }, indent=2) + "\n")
