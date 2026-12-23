"""Linux loopback only. Run normally (assertions enabled). See investigation 008."""

import asyncio
import os
import platform
import ssl
import subprocess
import tempfile
import time
from pathlib import Path

import aiohttp
import httpx
import websockets

HOST = "127.0.0.1"


def sample(label):
    rss = Path("/proc/self/status").read_text().split("VmRSS:")[1].split()[0]
    print(label, "fd", len(os.listdir("/proc/self/fd")), "RSS KiB", rss,
          "CPU s", round(time.process_time(), 3), "wall s", round(time.monotonic(), 3))


async def lost_response():
    requests = []

    async def drop(reader, writer):
        try:
            headers = await reader.readuntil(b"\r\n\r\n")
            requests.append(headers.split(b" ", 1)[0])
        finally:
            writer.close()
            await writer.wait_closed()

    async with await asyncio.start_server(drop, HOST, 0) as server:
        url = f"http://{HOST}:{server.sockets[0].getsockname()[1]}/command"
        async with aiohttp.ClientSession() as client:
            for method in ("GET", "POST"):
                requests.clear()
                try:
                    await client.request(method, url, allow_redirects=False)
                except aiohttp.ServerDisconnectedError as error:
                    print("aiohttp", method, type(error).__name__, requests)
                assert requests == [method.encode()] * (2 if method == "GET" else 1)
        requests.clear()
        async with httpx.AsyncClient(trust_env=False) as client:
            try:
                await client.get(url)
            except httpx.RemoteProtocolError as error:
                print("httpx GET", type(error).__name__, requests)
            assert requests == [b"GET"]


async def churn(scheme, server_tls=None, client_tls=None):
    received = 0

    async def echo(ws):
        nonlocal received
        async for message in ws:
            received += 1
            await ws.send(message)

    async with websockets.serve(echo, HOST, 0, ssl=server_tls) as server:
        uri = f"{scheme}://{HOST}:{server.sockets[0].getsockname()[1]}"
        for index in range(500):
            async with websockets.connect(uri, ssl=client_tls, proxy=None,
                                          compression=None, close_timeout=1) as ws:
                try:
                    async with asyncio.timeout(0.005):
                        await ws.recv()
                except TimeoutError:
                    pass
                else:
                    raise AssertionError("unexpected initial message")
                for payload in ("one", "two"):
                    await ws.send(payload)
                    assert await ws.recv() == payload
            if index in (9, 99, 249, 499):
                sample(f"{scheme} {index + 1}")
    assert received == 1000
    sample(scheme + " stopped")


async def main():
    print(platform.platform(), platform.python_version(), ssl.OPENSSL_VERSION,
          websockets.__version__, aiohttp.__version__, httpx.__version__)
    with tempfile.TemporaryDirectory() as directory:
        cert, key = (str(Path(directory) / name) for name in ("cert", "key"))
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-nodes", "-days", "1", "-subj", "/CN=localhost",
                        "-addext", f"subjectAltName=IP:{HOST}", "-keyout", key,
                        "-out", cert], check=True, capture_output=True)
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(cert, key)
        client = ssl.create_default_context(cafile=cert)
    async with asyncio.timeout(60):
        await lost_response()
        sample("before churn")
        await churn("wss", server, client)
        await churn("ws")


if __name__ == "__main__":
    asyncio.run(main())
