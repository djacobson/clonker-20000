"""Disposable loopback identities and deliberately scripted wire peer."""

import asyncio
import socket
import ssl
import struct
import tempfile
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ec import SECP256R1, generate_private_key
from websockets.utils import accept_key, apply_mask

HOST = "127.0.0.1"
DATA = "clönk"
BULK = b"x" * (2**22)


def identities(label):
    now = datetime.now(UTC)
    root_key = generate_private_key(SECP256R1())
    root = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, label)])

    def issue(key, ca=False, expired=False):
        subject = root if ca else x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, HOST)])
        cert = (
            x509.CertificateBuilder()
            .issuer_name(root)
            .subject_name(subject)
            .serial_number(x509.random_serial_number())
            .public_key(key.public_key())
            .not_valid_before(now - timedelta(days=2))
            .not_valid_after(now + timedelta(days=-1 if expired else 1))
            .add_extension(x509.BasicConstraints(ca, None), True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(root_key.public_key()), False
            )
            .add_extension(
                x509.KeyUsage(True, False, False, False, False, ca, ca, False, False), True
            )
        )
        if not ca:
            cert = cert.add_extension(
                x509.SubjectAlternativeName([x509.IPAddress(ip_address(HOST))]), False
            )
        return cert.sign(root_key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)

    client = ssl.create_default_context(cadata=issue(root_key, ca=True).decode())
    servers = []
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "chain"
        for expired in (False, True):
            key = generate_private_key(SECP256R1())
            path.write_bytes(
                issue(key, expired=expired)
                + key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server.load_cert_chain(path)
            servers.append(server)
    return client, *servers


async def frame(reader, masks, partial=False):
    read = reader.readexactly
    opcode, size = await read(2)
    assert size & 128
    size &= 127
    if size >= 126:
        size = int.from_bytes(await read(2 if size == 126 else 8), "big")
    mask = await read(4)
    masks.append(mask)
    return opcode, apply_mask(await read(1024 if partial else size), mask)


BAD = {
    "masked": b"\x81\x81abcdZ",
    "length": b"\x81\x7f" + (2**63).to_bytes(8, "big"),
    "oversize": b"\x81\x7e\x20\x01" + b"x" * 8193,
    "utf8": b"\x81\x01\xff",
    "control": b"\x09\x00",
    "opcode": b"\x83\x00",
}


class Peer:
    def __init__(self, ws, case, sink):
        self.ws, self.case, self.sink = ws, case, sink
        self.tasks = []
        self.upgrades = self.messages = self.partial = self.pongs = 0
        self.busy = asyncio.Event()
        self.release = asyncio.Event()
        self.ready = asyncio.Event()
        self.masks = []

    def accept(self, reader, writer):
        self.tasks.append(asyncio.create_task(self.run(reader, writer)))

    async def run(self, reader, writer):
        try:
            await self.script(reader, writer)
        except (ConnectionError, asyncio.IncompleteReadError, ssl.SSLError):
            pass
        finally:
            writer.transport.abort()

    async def script(self, reader, writer):
        case = self.case
        read, send = reader.readexactly, writer.write
        if case in ("handshake", "cancel_handshake"):
            await read(1)
            self.ready.set()
            return await self.release.wait()
        if self.ws:
            headers = await reader.readuntil(b"\r\n\r\n")
            self.upgrades += 1
            if case in ("upgrade", "cancel_upgrade"):
                self.ready.set()
                return await self.release.wait()
            if case in ("redirect", "downgrade"):
                scheme = "ws" if case == "downgrade" else self.ws
                send(
                    f"HTTP/1.1 302 Found\r\nLocation: {scheme}://{HOST}:{self.sink}/\r\nContent-Length: 0\r\n\r\n".encode()
                )
                return await reader.read()
            key = headers.split(b"Sec-WebSocket-Key: ")[1].splitlines()[0]
            value = "wrong" if case == "accept" else accept_key(key.decode())
            send(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: web")
            await asyncio.sleep(0.001)
            first = b"\x01\x03cl\xc3\x80\x03\xb6nk" if case == "pair" else b""
            send(
                f"socket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {value}\r\n\r\n".encode()
                + first
            )
            if case in BAD:
                send(BAD[case])
                op, data = await frame(reader, self.masks)
                assert op == 136
                self.code = int.from_bytes(data[:2], "big")
                return
            if case == "accept":
                return await reader.read()
        if case in ("blocked", "cancel_send", "reset"):
            if self.ws:
                op, data = await frame(reader, self.masks, True)
                assert op == 2
                send(b"\x89\x01b")
            else:
                assert int.from_bytes(await read(4), "big") == len(BULK)
                data = await read(1024)
            assert data == BULK[:1024]
            self.partial = len(data)
            if case == "reset":
                writer.get_extra_info("socket").setsockopt(
                    socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0)
                )
                return
            writer.transport.pause_reading()
            self.ready.set()
            return await self.release.wait()
        if case == "idle_drop":
            await asyncio.sleep(0.025)
            return
        if case in ("close", "cancel_close"):
            writer.transport.pause_reading()
            self.ready.set()
            return await self.release.wait()
        if self.ws and case == "pair":
            await asyncio.sleep(0.025)
            send(b"\x89\x01i")
            assert await frame(reader, self.masks) == (138, b"i")
            self.pongs += 1
            self.ready.set()
        if self.ws:
            op, data = await frame(reader, self.masks)
            if case in ("cancel_open", "write_error"):
                assert op == 136
                send(b"\x88\x02" + data)
                return await reader.read()
            if case == "pair":
                assert (op, data) == (1, b"id=1:cl")
                send(b"\x89\x01m")
                assert await frame(reader, self.masks) == (138, b"m")
                self.pongs += 1
                self.busy.set()
                op, tail = await frame(reader, self.masks)
                assert op == 0
                data += tail
                assert await frame(reader, self.masks) == (128, b"")
            else:
                assert op == 129
        else:
            data = await read(int.from_bytes(await read(4), "big"))
        if self.ws and case in ("pair", "fresh", "rotation"):
            assert data.startswith(b"id=1:")
            data = data[5:]
        assert data == DATA.encode()
        self.messages += 1
        self.ready.set()
        if case == "drop":
            return
        if case == "truncated":
            send(b"\x00\x00\x00\x06cl")
            await asyncio.sleep(0.005)
            return
        if case == "cancel_read":
            return await self.release.wait()
        if case in ("trickle", "flood"):
            for byte in b"\x00\x00\x00\x06" + data if not self.ws else b"\x81\x06" + data:
                send(b"\x81\x01?" * 16 if case == "flood" else bytes([byte]))
                await asyncio.sleep(0.012)
            return
        if self.ws:
            send(b"\x89\x01b")
            assert await frame(reader, self.masks) == (138, b"b")
            self.pongs += 1
            send(b"\x81\x04id=0")
            await asyncio.sleep(0.045)
            send(b"\x81\x0bid=1:" + data)
            op, code = await frame(reader, self.masks)
            assert op == 136 and code == b"\x03\xe8"
            send(b"\x88\x02" + code)
            self.closed = True
        else:
            send(b"\0\0")
            await asyncio.sleep(0.045)
            send(b"\0\6" + data)
        writer.close()
        await writer.wait_closed()
