"""Linux loopback only. Run in a dedicated process without -O. See investigation 121."""

import asyncio
import gc
import json
import os
import socket
import sys
import warnings
from importlib.metadata import version
from unittest.mock import patch

from anyio._backends._asyncio import AsyncIOBackend, TaskGroup
from httpcore._trace import Trace

from clonker.net import http

NEW = version("anyio") == "4.17.0"
CASES = "before pending live exit headers swallowed expired timer_first cancel_first body split paused authorized late guarded sent response retirement"


def descriptors():
    return len(os.listdir("/proc/self/fd"))


async def trial(listener, case, budget, fence, detailed):
    loop = asyncio.get_running_loop()
    start = loop.time()
    events = []
    session = http.Session(listener.getsockname(), persistent=True,
                           limits=http.Limits(connect=budget, cleanup=.03, read=.08))
    connect = AsyncIOBackend.connect_tcp
    exit_group = TaskGroup.__aexit__
    trace = Trace.atrace
    exchange = session._exchange
    retire = session._retire
    emit = http.emit
    sock_connect = loop.sock_connect

    def mark(label):
        events.append((round((loop.time() - start) * 1e6), label))

    def cancel():
        mark("caller.cancel")
        assert caller.cancel()

    async def run(*args):
        nonlocal writer
        writer = asyncio.current_task()
        try:
            if case == "before":
                cancel()
                await asyncio.Future()
            return await exchange(*args)
        finally:
            if case == "guarded" and session.last.retirement:
                mark("write denied")
                raise asyncio.CancelledError
            mark(f"writer leaving cancelling={writer.cancelling()}")

    async def pending(sock, address):
        # Linux listen(0) queue is full. Cancel after initiating nonblocking connect.
        if case == "pending":
            loop.call_soon(cancel)
        await sock_connect(sock, address)

    async def connected(*args, **kwargs):
        stream = await connect(*args, **kwargs)
        mark("live")
        write = stream._transport.write

        def record(data):
            if case == "guarded" and session.last.retirement:
                mark("write denied")
                raise asyncio.CancelledError
            mark(f"write {len(data)}")
            write(data)
            if case == "sent" and data:
                cancel()

        stream._transport.write = record
        if case == "paused" and NEW:
            # Test-only flow control. Cancel while AnyIO waits before enqueue.
            stream._protocol.pause_writing()
        if case == "live":
            cancel()
        return stream

    async def leaving(group, *args):
        mark("group exit enter")
        if case == "exit":
            cancel()
        try:
            result = await exit_group(group, *args)
            mark(f"group exit {result} cancelling={writer.cancelling()}")
            return result
        except asyncio.CancelledError:
            mark("group propagated")
            raise

    async def observe(obj, name, info):
        op = session.last
        if name == "send_request_body.started" and case == "body":
            cancel()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                mark("body suppression")
        if name == "send_request_headers.started":
            if case in ("timer_first", "cancel_first"):
                ready = loop.create_future()
                op.deadline = loop.time() + .02

                def race():
                    # Queue the two wakeups in a known order at expiry.
                    if case == "cancel_first":
                        cancel()
                    ready.set_result(None)
                    if case == "timer_first":
                        cancel()

                loop.call_at(op.deadline, race)
                try:
                    await ready
                except asyncio.CancelledError:
                    mark("timer suppression")
            if case in ("headers", "swallowed", "expired"):
                if case == "expired":
                    op.deadline = loop.time()
                cancel()
                try:
                    await asyncio.Future()
                except asyncio.CancelledError:
                    if case == "headers":
                        raise
                    mark("injected suppression")
        if fence and name.startswith("send_request_") and name.endswith(".started"):
            if op.retirement:
                mark("denied")
                raise asyncio.CancelledError
        await trace(obj, name, info)
        mark(f"{name} possible={op.possible_send}")
        if case == "paused" and name == "send_request_headers.started":
            loop.call_soon(cancel)
        if case in ("authorized", "late", "guarded") and name == "send_request_headers.started":
            cancel()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                if case == "authorized":
                    raise
                mark("injected post-authorization suppression")
        if case in ("response", "retirement") and name == "receive_response_headers.started":
            loop.call_soon(cancel)

    handle = http.httpcore.AsyncHTTPConnection.handle_async_request

    async def fragmented(connection, request):
        async def chunks():
            yield b"da"
            cancel()
            await asyncio.Future()
            yield b"ta"

        if case == "split":
            request.stream = chunks()
        return await handle(connection, request)

    def publish(event, *args):
        if event == http.catalog.HTTP_CANCELLED:
            assert session.last.retirement and session._connection is None
            assert args == session.failure and args[-3] == "CancelledError"
            mark(f"published {args[-1]}")
        emit(event, *args)

    def detach(reason, task=None):
        mark("retire")
        retire(reason, task)
        assert session._connection is None and session.recovery_required
        mark(f"detached cancelling={writer.cancelling()}")
        if case == "retirement":
            loop.call_soon(cancel)

    def inspect(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == http.__file__:
            if frame.f_lineno in (223, 347, 387):
                mark(f"http:{frame.f_lineno}")
        if event == "exception" and arg[0] is asyncio.CancelledError:
            if asyncio.current_task() in (writer, caller):
                mark(f"{frame.f_code.co_name}:{frame.f_lineno} {str(arg[1])[:15]}")
        return inspect

    writer = caller = None
    with socket.socket() as filler, patch.object(loop, "sock_connect", pending), \
            patch.object(AsyncIOBackend, "connect_tcp", connected), \
            patch.object(TaskGroup, "__aexit__", leaving), patch.object(Trace, "atrace", observe), \
            patch.object(http.httpcore.AsyncHTTPConnection, "handle_async_request", fragmented), \
            patch.object(session, "_exchange", run), patch.object(session, "_retire", detach), \
            patch.object(http, "emit", publish), patch.object(http, "incident", publish):
        if case == "pending":
            filler.setblocking(False)
            await sock_connect(filler, listener.getsockname())
        if detailed:
            sys.settrace(inspect)
        try:
            payload = b"data" if case in ("body", "split") else b""
            caller = asyncio.create_task(session.request("POST", b"/test", payload))
            try:
                await caller
                raise AssertionError("caller returned normally")
            except asyncio.CancelledError:
                mark("caller observed")
            op = session.last
            at_return = op.cleanup
            delivery = session.failure[-1]
            if session.recovery_required:
                try:
                    await session.request("POST", b"/blocked")
                    raise AssertionError("admitted")
                except http.RetirementError:
                    pass
                await asyncio.wait({session._cleanup})
            assert caller.cancelled() and writer.done() and op.cleanup == "closed"
            assert not session.recovery_required and op.generation == 1
        finally:
            sys.settrace(None)
        filler.close()
        wire = b""
        if case != "before":
            peer, _ = await loop.sock_accept(listener)
            with peer:
                peer.setblocking(False)
                while part := await loop.sock_recv(peer, 4096):
                    wire += part
                mark("EOF" if case != "pending" else "filler EOF")
    expected = (b"POST /test HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nAccept-Encoding: identity\r\n"
                b"Content-Length: 0\r\n\r\n" % listener.getsockname()[1])
    sent = case in ("late", "sent", "response", "retirement")

    if case == "split":
        assert wire == expected.replace(b"Length: 0", b"Length: 4") + b"da", events
        sent = True
    elif case == "body":
        assert wire == expected.replace(b"Length: 0", b"Length: 4"), events
        assert op.phase == "send_request_headers", events
        sent = True
    else:
        assert wire == (expected if sent else b""), (case, wire, events)
    assert op.event == 9102 and op.primary is None, events
    assert delivery == ("uncertain" if sent or case in ("authorized", "guarded", "paused") else "unsent"), events
    assert op.possible_send == bool(wire or case in ("authorized", "guarded", "paused")), events

    if case in ("live", "exit"):
        assert writer.cancelled()
        assert ("group propagated" in [label for _, label in events]) == NEW
    if case == "late":
        labels = [label for _, label in events]
        assert labels.index("retire") < labels.index(f"write {len(wire)}")

    recovery = asyncio.create_task(session.request("POST", b"/next"))
    peer, _ = await loop.sock_accept(listener)
    with peer:
        peer.setblocking(False)
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = await loop.sock_recv(peer, 4096)
            assert chunk
            data += chunk
        assert data == expected.replace(b"/test", b"/next")
        await loop.sock_sendall(peer, b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n")
        assert (await recovery).status == 200 and session.generation == 2
        await session.aclose()
        assert await loop.sock_recv(peer, 4096) == b""
    return dict(case=case, budget=budget, fence=fence, delivery=delivery, phase=op.failure_phase,
                wire=wire.decode(), posts=wire.count(b"\r\n\r\n"), cleanup_at_return=at_return,
                writer_cancelled=writer.cancelled(), events=events)


async def main(repeat):
    gc.disable()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        for i in range(repeat):
            for budget in (.5, 1.5):
                for fence in (False, True):
                    for case in CASES.split():
                        if case == "paused" and not NEW:
                            continue
                        before = descriptors()
                        with socket.socket() as listener:
                            listener.bind(("127.0.0.1", 0))
                            listener.listen(0)
                            listener.setblocking(False)
                            async with asyncio.timeout(3):
                                row = await trial(listener, case, budget, fence, i == 0)
                        await asyncio.sleep(.005)
                        row.update(fd_delta=descriptors() - before, extra=len(asyncio.all_tasks()) - 1)
                        gc.collect()
                        assert not row["fd_delta"] and not row["extra"] and not caught, (row, caught)
                        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    assert version("anyio") in ("4.14.2", "4.17.0") and __debug__
    asyncio.run(main(int(sys.argv[1])))
