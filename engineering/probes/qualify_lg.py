"""Credential-free LG inspection. No registration or command entry point."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import select
import ssl
import sys
import termios
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import IPv4Address, ip_network
from pathlib import Path
from urllib.parse import urlsplit

from cryptography import x509
from websockets.asyncio.client import connect

TARGETS = {"sunroom": ("SUNROOM-G1", "ws", 3000), "den": ("DEN-C6H", "wss", 3001)}
LAN = tuple(map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def record(event, **fields):
    try:
        print(json.dumps(dict(event=event, **fields)), flush=True)
    except OSError:
        # A lost diagnostic sink must not interrupt abort or join.
        if event not in {"close_failure", "abort_failure", "unresolved"}:
            raise


@dataclass(frozen=True)
class Endpoint:
    scheme: str
    host: str
    port: int

    @property
    def origin(self):
        return f"{self.scheme}://{self.host}:{self.port}"

    def validate(self, url):
        if not isinstance(url, str) or not url.startswith(self.origin + "/"):
            raise ValueError("destination")
        if not url.isascii() or any(
            ord(c) < 33 or ord(c) == 127 or c in "#\\" for c in url
        ):
            raise ValueError("path")
        if urlsplit(url).path.startswith("//"):
            raise ValueError("authority")
        return url


def profile(target, directory=Path("../private")):
    token, scheme, port = TARGETS[target]
    path = directory / target
    for item in (directory, path):
        info = item.lstat()
        if item.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError
    if not path.is_file() or info.st_size > 64:
        raise ValueError
    name, host = path.read_text("ascii").split()
    if name != token or not any(IPv4Address(host) in network for network in LAN):
        raise ValueError
    return Endpoint(scheme, host, port)


def confirm(target, fd):
    if not os.isatty(fd):
        raise PermissionError
    for token, seconds in ((TARGETS[target][0], 30), ("INSPECT", 30), ("START", 15)):
        termios.tcflush(fd, termios.TCIFLUSH)
        print(f"Enter {token} within {seconds}s", flush=True)
        end = time.monotonic() + seconds
        if not select.select([fd], [], [], seconds)[0]:
            raise TimeoutError
        if os.read(fd, 64) != token.encode() + b"\n" or time.monotonic() >= end:
            raise PermissionError


class Direct(connect):
    def process_redirect(self, exc):
        return exc


async def open_ws(endpoint, context, url=None, *, server_hostname=None):
    uri = endpoint.validate(endpoint.origin + "/" if url is None else url)
    options = {}
    if endpoint.scheme == "wss":
        if (
            not context
            or not context.check_hostname
            or context.verify_mode != ssl.CERT_REQUIRED
        ):
            raise PermissionError
        options["ssl"] = context
        if server_hostname is not None:
            if not server_hostname:
                raise PermissionError
            options["server_hostname"] = server_hostname
    elif endpoint.scheme != "ws" or context is not None:
        raise PermissionError
    return await Direct(
        uri,
        proxy=None,
        compression=None,
        ping_interval=None,
        open_timeout=None,
        close_timeout=0.4,
        max_size=8192,
        max_queue=4,
        write_limit=8192,
        **options,
    )


async def dispose(channel, role):
    # Only the cleanup task touches this owner after transfer.
    try:
        async with asyncio.timeout(0.65):
            if isinstance(channel, asyncio.StreamWriter):
                channel.close()
            else:
                await channel.close()
            await channel.wait_closed()
        return True
    except Exception as exc:  # noqa: BLE001 - isolate secondary cleanup failures
        record("close_failure", role=role, error=type(exc).__name__)
    try:
        channel.transport.abort()
    except Exception as exc:  # noqa: BLE001 - isolate secondary cleanup failures
        record("abort_failure", role=role, error=type(exc).__name__)
    try:
        async with asyncio.timeout(0.25):
            await channel.wait_closed()
    except Exception as exc:  # noqa: BLE001 - isolate secondary cleanup failures
        record("unresolved", role=role, error=type(exc).__name__)
    return False


@asynccontextmanager
async def owned(opening, role):
    # Library owns incomplete opens. No suspension between return and guard.
    channel = await opening
    if isinstance(channel, tuple):
        _, channel = channel
    try:
        yield channel
    finally:
        primary = sys.exception()
        worker = asyncio.create_task(dispose(channel, role))
        interrupted = False
        while not worker.done():
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                interrupted = True
        clean = worker.result()
        if interrupted:
            raise asyncio.CancelledError
        if not clean and primary is None:
            raise RuntimeError("cleanup")


def evidence(tls, host):
    chain = tls.get_unverified_chain()
    leaf = x509.load_der_x509_certificate(chain[0])
    try:
        san = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        san = []
    now = datetime.now(UTC)
    record(
        "presented",
        sha256=[hashlib.sha256(der).hexdigest() for der in chain],
        san_types=sorted({type(entry).__name__ for entry in san}),
        ip_match=any(
            isinstance(entry, x509.IPAddress) and str(entry.value) == host
            for entry in san
        ),
        start=leaf.not_valid_before_utc.isoformat(),
        end=leaf.not_valid_after_utc.isoformat(),
        utc=now.isoformat(),
        valid_now=leaf.not_valid_before_utc <= now <= leaf.not_valid_after_utc,
        version=tls.version(),
        cipher=tls.cipher()[0],
        sni="none (IP literal)",
    )


def budget(deadline):
    if asyncio.get_running_loop().time() >= deadline:
        raise TimeoutError
    return asyncio.timeout_at(deadline)


def contexts():
    default = ssl.create_default_context()
    historical = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    historical.load_verify_locations(cafile=str(Path(__file__).with_name("lg_ssg.pem")))
    historical.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN | ssl.VERIFY_X509_STRICT
    return {"system": default, "ssg": historical}


class LeafMismatch(PermissionError):
    """A verified connection changed identity during this inspection."""


def check_leaf(presented, leaf, phase):
    if leaf != presented:
        record("leaf_mismatch", phase=phase)
        raise LeafMismatch


async def inspect(endpoint, roots=None, seconds=35):
    loop = asyncio.get_running_loop()
    start = loop.time()
    deadline = start + seconds
    presented = None
    selected = None
    policy = "plaintext"
    if endpoint.scheme == "wss":
        probe = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        probe.check_hostname = False
        probe.verify_mode = ssl.CERT_NONE
        for name, ctx in {"presentation": probe, **(roots or contexts())}.items():
            record(
                "tls",
                policy=name,
                strict=bool(ctx.verify_flags & ssl.VERIFY_X509_STRICT),
                partial=bool(ctx.verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN),
            )
            before = loop.time()
            try:
                async with budget(deadline):
                    opening = asyncio.open_connection(
                        endpoint.host, endpoint.port, ssl=ctx
                    )
                    async with owned(opening, name) as writer:
                        tls = writer.get_extra_info("ssl_object")
                        leaf = hashlib.sha256(tls.getpeercert(True)).hexdigest()
                        record(
                            "handshake",
                            policy=name,
                            leaf=leaf,
                            ms=round((loop.time() - before) * 1000, 3),
                        )
                        if ctx is probe:
                            presented = leaf
                            evidence(tls, endpoint.host)
                            continue
                        check_leaf(presented, leaf, name)
                        if selected is None:
                            selected = ctx
                            policy = name
            except ssl.SSLCertVerificationError as exc:
                record("verification_failed", policy=name, code=exc.verify_code)
        if selected is None:
            raise PermissionError
    before = loop.time()
    async with budget(deadline), owned(open_ws(endpoint, selected), "parent") as ws:
        elapsed = loop.time() - before
        tls = ws.transport.get_extra_info("ssl_object")
        leaf = hashlib.sha256(tls.getpeercert(True)).hexdigest() if tls else None
        if selected is not None:
            check_leaf(presented, leaf, "upgrade")
        record(
            "upgrade",
            policy=policy,
            ms=round(elapsed * 1000, 3),
            leaf=leaf,
        )
    record("complete", seconds=round(loop.time() - start, 3))


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid target or inspection arguments\n")


def main():
    logging.disable(logging.CRITICAL)
    parser = Arguments(allow_abbrev=False)
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--case", choices=["inspect"], required=True)
    try:
        args = parser.parse_args()
        if not hasattr(ssl.SSLObject, "get_unverified_chain"):
            raise RuntimeError("requires Python 3.13")
        endpoint = profile(args.target)
        confirm(args.target, sys.stdin.fileno())
        asyncio.run(inspect(endpoint))
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - redact at CLI boundary
        record(
            "stopped", error=type(exc).__name__, code=getattr(exc, "verify_code", None)
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
