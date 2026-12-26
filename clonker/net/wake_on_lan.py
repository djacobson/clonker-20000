# The Clonker 20000
# clonker/net/wake_on_lan.py
# Clonker Designed by David Jacobson

"""Send one magic packet to a prepared numeric IPv4 destination.

Use a temporary nonblocking socket. Local acceptance cannot confirm wake.
"""

import socket


def send(mac, destination):
    """Send once from a validated colon-separated MAC. Fail on backpressure."""
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        if sock.sendto(packet, destination) != 102:
            raise OSError("Incomplete Wake-on-LAN transmission")
