"""Linux-only evidence around production LG calls. No additional reader."""

import asyncio
import json
import socket
import struct
from typing import NamedTuple

from clonker.devices import lg_webos as lg
from .qualify_lg import record

STATUS = "ssap://audio/getVolume"


class Traffic(NamedTuple):
    received: int
    incoming: int
    outgoing: int
    buffered: int

    def transmitted_since(self, before):
        return self.outgoing > before.outgoing and not self.buffered


def counters(channel):
    # Linux UAPI struct tcp_info. Count payload segments, including encrypted
    # traffic, below TLS, websockets and asyncio's receive queues.
    transport = channel._ws.transport
    info = transport.get_extra_info("socket").getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 160)
    received = struct.unpack_from("=Q", info, 128)[0]
    unsent, incoming, outgoing = struct.unpack_from("=I4xII", info, 144)
    return Traffic(received, incoming, outgoing, unsent + transport.get_write_buffer_size())


async def alongside(session, phase, deadline, operation):
    """Start exactly one read, then run one bounded operation after local send."""
    parent = session._channel
    target = session.pointer if phase == "warm" else parent
    clock = asyncio.get_running_loop().time
    start = clock()
    sent = asyncio.Event()
    ids = {}
    replies = []
    times = {}

    def stamp(event):
        times[event] = round((clock() - start) * 1000, 3)

    at_send = None
    send = parent.send

    async def measured(message, limit):
        nonlocal at_send
        request = json.loads(message)
        role = "discovery" if request["uri"] == lg._POINTER else "status"
        rid = ids[role] = request["id"]
        ticket = session.pending[rid]
        ticket.add_done_callback(lambda _: replies.append(role))
        await send(message, limit)
        stamp(role + "_sent_ms")
        if role == "status":
            sent.set()
        else:
            at_send = counters(parent)

    async def status():
        body = await session.request(STATUS, deadline)
        stamp("status_ms")
        values = body.get("volumeStatus", body)
        if (not isinstance(values, dict) or type(values.get("volume")) is not int
                or "socketPath" in body):
            raise ValueError("Unexpected volume response")

    initial = counters(parent)
    parent.send = measured
    task = asyncio.create_task(status())
    task.add_done_callback(lambda _: sent.set())
    try:
        async with asyncio.timeout_at(deadline):
            await sent.wait()
            if task.done():
                task.result()
            status_end = counters(parent)
            status_tx = status_end.transmitted_since(initial)
            before = counters(target)
            stamp("operation_start_ms")
            await operation()
            after = at_send or counters(target)
            end = at_send or counters(parent)
            stamp("operation_end_ms")
            await task
            expected = {"status"} if phase == "warm" else {"status", "discovery"}
            if (session.pending or set(ids) != expected or set(replies) != expected
                    or len(set(ids.values())) != len(ids)):
                raise RuntimeError
            operation_tx = after.transmitted_since(before)
            record("correlation", phase=phase, generation=session.generation,
                   ids=ids, reply_order=replies, **times,
                   status_tx=status_tx,
                   operation_tx=operation_tx,
                   tcp_overlap=status_tx and operation_tx and end[:2] == initial[:2],
                   parent_rx_segments=end.incoming - initial.incoming,
                   parent_rx_bytes=end.received - initial.received)
    finally:
        del parent.send
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
