"""One canonical address per peer, with an explicit local proxy boundary."""

from __future__ import annotations

import hashlib
import ipaddress


def visitor_key(peer: str, values: list[str], trusted: frozenset[str]) -> str | None:
    # In proxy mode the local edge must discard inbound values and set this header
    # itself from its TCP peer. Ambiguous or missing identity fails closed.
    if trusted:
        if peer != "127.0.0.1" or peer not in trusted or len(values) != 1:
            return None
        peer = values[0]
    if "%" in peer or len(peer) > 45:
        return None
    try:
        ip = ipaddress.ip_address(peer)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address):
        ip = ip.ipv4_mapped or ipaddress.ip_network((ip, 64), strict=False).network_address
    return hashlib.sha256(b"workshop-visitor-v1/" + ip.packed).hexdigest()
