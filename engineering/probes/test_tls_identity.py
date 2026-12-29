"""Disposable loopback peers only. No private profiles or household access."""

import asyncio
import os
import pty
import socket
import ssl
import tempfile
import threading
import time
import unittest
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from pathlib import Path
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ec import SECP256R1, generate_private_key
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import InvalidStatus

from . import den_tls as d
from .qualify_lg import Endpoint

HOST = "127.0.0.1"
PEM = serialization.Encoding.PEM


def key():
    return generate_private_key(SECP256R1())


def name(value):
    return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, value)])


def issue(public, issuer, signer, case):
    ca = case == "ca"
    identity = "wrong.test" if case == "wrong" else d.LABEL
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name("issuer" if ca else identity))
        .issuer_name(name(issuer))
        .serial_number(x509.random_serial_number())
        .public_key(public)
        .not_valid_before(now + timedelta(days=1 if case == "future" else -2))
        .not_valid_after(now + timedelta(days=-1 if case == "expired" else 2))
        .add_extension(x509.BasicConstraints(ca, 0 if ca else None), True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()),
            False,
        )
        .add_extension(
            x509.KeyUsage(True, False, False, False, False, ca, ca, False, False), True
        )
    )
    if case in ("ip", "dns"):
        san = (
            x509.IPAddress(ip_address(HOST))
            if case == "ip"
            else x509.DNSName("peer.test")
        )
        cert = cert.add_extension(x509.SubjectAlternativeName([san]), False)
    if case == "purpose":
        cert = cert.add_extension(
            x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.CLIENT_AUTH]), False
        )
    return cert.sign(key() if case == "signature" else signer, hashes.SHA256())


@contextmanager
def peer(default, selected=None, stall=None):
    # Separate thread keeps server descriptors stable during client drains.
    names, data, errors = [], [], []

    def choose(channel, sni, initial):
        names.append(sni)
        if selected and sni == d.LABEL:
            channel.context = selected

    if default:
        default.sni_callback = choose
    with socket.create_server((HOST, 0)) as listener:
        listener.settimeout(0.05)
        done = threading.Event()

        def serve():
            while not done.is_set():
                try:
                    raw, _ = listener.accept()
                except TimeoutError:
                    continue
                with raw:
                    raw.settimeout(3)
                    try:
                        if default is None:
                            stall.set()
                            while raw.recv(4096):
                                pass
                            continue
                        with default.wrap_socket(raw, server_side=True) as tls:
                            request = tls.recv(4096)
                            data.append(request)
                            if request:
                                tls.sendall(
                                    b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n"
                                )
                                continue
                            if stall:
                                done.wait(2)
                            tls.unwrap().close()
                    except (ssl.SSLError, ConnectionResetError, BrokenPipeError):
                        pass
                    except Exception as exc:  # noqa: BLE001 - propagate thread failures
                        errors.append(exc)

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            yield Endpoint("wss", HOST, listener.getsockname()[1]), names, data
        finally:
            done.set()
            thread.join(4)
            if thread.is_alive() or errors:
                raise RuntimeError(errors)


class Certificates:
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.anchor = Path(tmp.name) / "issuer"
        issuer = key()
        cls.anchor.write_bytes(
            issue(issuer.public_key(), "root", key(), "ca").public_bytes(PEM)
        )
        cls.servers = {}
        cls.der = {}
        path = Path(tmp.name) / "server"
        for case in [
            "ip",
            "dns",
            "legacy",
            "wrong",
            "other",
            "renewal",
            "signature",
            "expired",
            "future",
            "purpose",
            "foreign",
        ]:
            private = key()
            leaf = issue(
                private.public_key(),
                "issuer",
                key() if case == "foreign" else issuer,
                case,
            )
            cls.der[case] = leaf.public_bytes(serialization.Encoding.DER)
            path.write_bytes(
                leaf.public_bytes(PEM)
                + private.private_bytes(
                    PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
                )
            )
            server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server.load_cert_chain(path)
            cls.servers[case] = server

    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)
        self.before = d.owners()

    async def asyncTearDown(self):
        await asyncio.sleep(0.02)
        after = d.owners()
        self.assertEqual(self.before[:2], after[:2])
        self.assertEqual(len(self.before[2]), len(after[2]))


class Cases(Certificates, unittest.IsolatedAsyncioTestCase):
    async def test_native(self):
        for case, hostname, check, fallback, code in [
            ("ip", HOST, True, False, 0),
            ("dns", "peer.test", True, False, 0),
            ("dns", d.LABEL, True, True, 62),
            ("legacy", d.LABEL, True, True, 0),
            ("legacy", d.LABEL, True, False, 62),
            ("legacy", "wrong.test", True, True, 62),
            ("legacy", HOST, True, True, 64),
            ("legacy", "", False, False, 0),
            ("legacy", d.LABEL, False, False, 0),
            ("signature", HOST, True, False, 64),
            ("signature", "", False, False, 7),
            ("expired", "", False, False, 10),
            ("future", "", False, False, 9),
            ("purpose", "", False, False, 26),
            ("foreign", "", False, False, 20),
            ("no-partial", "", False, False, 2),
        ]:
            with self.subTest(case=case, hostname=hostname, code=code):
                ctx = d.context(self.anchor, check)
                ctx.hostname_checks_common_name = fallback
                if case == "no-partial":
                    ctx.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN
                    case = "legacy"
                with peer(self.servers[case]) as (ep, names, data):
                    try:
                        _, writer = await asyncio.open_connection(
                            HOST, ep.port, ssl=ctx, server_hostname=hostname
                        )
                    except ssl.SSLCertVerificationError as exc:
                        actual = exc.verify_code
                    else:
                        await d.close(writer)
                        actual = 0
                print(case, names, actual)
                self.assertEqual(actual, code)
                self.assertEqual(names, [None if hostname in ("", HOST) else hostname])
                self.assertEqual(data, [] if code else [b""])
        with self.assertRaises(ssl.SSLError):
            d.context(__file__, False)

    async def test_sequence(self):
        for selected in (None, self.servers["other"]):
            with peer(self.servers["legacy"], selected) as (ep, names, data):
                run = d.sequence(ep, self.anchor, time.monotonic() + 35)
                if selected:
                    with self.assertRaises(PermissionError):
                        await run
                else:
                    await run
            self.assertEqual(names, [None, None, d.LABEL])
            self.assertEqual(data, [b"", b""])

    async def test_switched_with_name_check(self):
        with peer(self.servers["legacy"], self.servers["other"]) as (ep, names, data):
            for hostname, expected in [("", "legacy"), (d.LABEL, "other")]:
                _, writer = await asyncio.open_connection(
                    HOST,
                    ep.port,
                    ssl=d.context(self.anchor, bool(hostname)),
                    server_hostname=hostname,
                )
                try:
                    tls = writer.get_extra_info("ssl_object")
                    self.assertEqual(tls.getpeercert(True), self.der[expected])
                finally:
                    await d.close(writer)
        self.assertEqual(names, [None, d.LABEL])
        self.assertEqual(data, [b"", b""])

    async def test_before_http(self):
        # A preliminary connection sees the approved device. Fresh opens
        # below must still check the actual channel, even on the same route.
        with peer(self.servers["legacy"]) as (ep, _, seen):
            _, writer = await asyncio.open_connection(
                HOST, ep.port, ssl=d.context(self.anchor, True), server_hostname=d.LABEL
            )
            approved = writer.get_extra_info("ssl_object").getpeercert(True)
            await d.close(writer)
        self.assertEqual(approved, self.der["legacy"])
        self.assertEqual(seen, [b""])
        for case, binding, current, route, allow in [
            ("legacy", approved, True, True, True),
            ("other", approved, True, True, False),
            ("legacy", None, True, True, False),
            ("legacy", approved, True, False, False),
            ("renewal", approved, True, True, False),
            ("renewal", self.der["renewal"], False, True, False),
            ("renewal", self.der["renewal"], True, True, True),
        ]:
            with self.subTest(case=case, allow=allow):
                await self.check_http(case, binding, current, route, allow)

    async def check_http(self, case, binding, current, route, allow):
        inspected = []

        class Guard(ClientConnection):
            async def handshake(channel, *args, **kwargs):
                tls = channel.transport.get_extra_info("ssl_object")
                inspected.append(tls.getpeercert(True))
                if not current or not route or tls.getpeercert(True) != binding:
                    raise PermissionError
                await super().handshake(*args, **kwargs)

        with peer(self.servers[case]) as (ep, names, data):
            with self.assertRaises(InvalidStatus if allow else PermissionError):
                await connect(
                    "wss://authority.test/",
                    host=HOST,
                    port=ep.port,
                    ssl=d.context(self.anchor, True),
                    server_hostname=d.LABEL,
                    proxy=None,
                    create_connection=Guard,
                    open_timeout=2,
                )
            await asyncio.sleep(
                0.02
            )  # Let scheduled TLS abort run before joining the peer.
        self.assertEqual(names, [d.LABEL])
        self.assertEqual(inspected, [self.der[case]])
        if allow:
            self.assertIn(b"Host: authority.test", data[0])
        else:
            self.assertFalse(any(data))

    async def test_silent(self):
        for cancel in (False, True):
            ready = threading.Event()
            with peer(None, stall=ready) as (ep, _, _):
                task = asyncio.create_task(
                    d.sequence(
                        ep, self.anchor, time.monotonic() + (0.2 if not cancel else 5)
                    )
                )
                while not ready.is_set() and not task.done():
                    await asyncio.sleep(0.005)
                self.assertTrue(ready.is_set())
                if cancel:
                    task.cancel()
                with self.assertRaises(
                    asyncio.CancelledError if cancel else TimeoutError
                ):
                    await task

    def test_inputs(self):
        master, slave = pty.openpty()
        with closing(os.fdopen(master, "rb")), closing(os.fdopen(slave, "rb")):
            self.check_inputs(slave)

    def check_inputs(self, slave):
        for answers in (
            [b"bad\n"],
            [b"DEN-C6H\n", b""],
            [b"DEN-C6H\n", b"TLS-ONLY\n", b"bad\n"],
            None,
        ):
            with (
                patch.object(d, "profile"),
                patch.object(d.sys, "argv", ["probe"]),
                patch.object(d.sys, "stdin") as stdin,
                patch.object(d, "sequence") as run,
                patch.object(os, "read", side_effect=answers),
                patch.object(
                    d.select,
                    "select",
                    return_value=([slave] if answers else [], [], []),
                ),
            ):
                stdin.fileno.return_value = slave
                self.assertEqual(d.main(), 1)
                run.assert_not_called()
        with self.assertRaises(PermissionError):
            d.confirm(-1)
        with (
            patch.object(d.time, "monotonic", side_effect=[0, 31]),
            patch.object(d.select, "select", return_value=([slave], [], [])),
            patch.object(os, "read", return_value=b"DEN-C6H\n"),
            self.assertRaises(PermissionError),
        ):
            d.confirm(slave)

    async def test_close_timeout(self):
        with peer(self.servers["legacy"], stall=True) as (ep, _, data):
            _, writer = await asyncio.open_connection(
                HOST, ep.port, ssl=d.context(self.anchor, False), server_hostname=""
            )
            with patch.object(
                writer.transport, "abort", wraps=writer.transport.abort
            ) as abort:
                with self.assertRaises(TimeoutError):
                    await d.close(writer)
                abort.assert_called_once()
            self.assertEqual(data, [b""])
