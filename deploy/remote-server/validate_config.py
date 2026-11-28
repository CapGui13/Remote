"""Validate explicit private bind and immutable image reference; never read secrets."""
import ipaddress
import os
import re
import sys

NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10",
))
IMAGE = re.compile(r"(?:docker\.io/)?rustdesk/rustdesk-server@sha256:[a-f0-9]{64}")

def validate(bind, image):
    try:
        addr = ipaddress.IPv4Address(bind)
    except ValueError as exc:
        raise ValueError("Set REMOTE_BIND_IP to the server's private IPv4 address.") from exc
    if not any(addr in net and addr not in (net.network_address, net.broadcast_address) for net in NETWORKS):
        raise ValueError("Public, wildcard and loopback addresses are not allowed.")
    if not IMAGE.fullmatch(image):
        raise ValueError("Set REMOTE_SERVER_IMAGE to an official verified SHA256 digest, not a mutable tag.")
    return addr

if __name__ == "__main__":
    try:
        validate(os.getenv("REMOTE_BIND_IP", ""), os.getenv("REMOTE_SERVER_IMAGE", ""))
    except ValueError as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
    print("Configuration format OK. Verify VPN ACL/firewall and host address ownership before deployment.")
