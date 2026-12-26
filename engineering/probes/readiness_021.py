"""Linux loopback only. Run with PYTHONPATH=. and assertions enabled."""

import argparse
import asyncio
import os
import socket
import statistics
import struct
import threading
import tracemalloc
from collections import Counter
from contextlib import ExitStack, contextmanager, suppress
from time import monotonic as now, process_time, sleep

from clonker.net.tcp import Session


class Driver:
    """One coroutine owns all Session calls. Never mutate while waiting."""

    def __init__(self, intervals, counts):
        self.session = Session()
        self.intervals = intervals  # None means EVENT
        self.counts = counts
        self.armed = None

    def wake(self, ticket, reason):
        if ticket is self.armed and not ticket.done():
            self.counts[reason] += 1
            ticket.set_result(now())

    async def wait(self, limit=None, *, idle=False):
        loop = asyncio.get_running_loop()
        s = self.session
        if s.pending:
            limit = min(limit or float('inf'), s.pending.deadline)
        ticket = self.armed = loop.create_future()
        reader = writer = False
        timer = None
        try:
            if self.intervals:
                due = now() + self.intervals[idle]
                limit = min(limit, due) if limit is not None else due
            else:
                fd = s._sock.fileno()  # sole experimental observation
                if s.connected:
                    loop.add_reader(fd, self.wake, ticket, 'read')
                    reader = True
                if s.pending:
                    loop.add_writer(fd, self.wake, ticket, 'write')
                    writer = True
            if limit is not None:
                timer = loop.call_later(max(0, limit - now()), self.wake, ticket, 'timer')
            return await ticket
        finally:
            self.armed = None
            if timer:
                timer.cancel()
            if reader:
                loop.remove_reader(fd)
            if writer:
                loop.remove_writer(fd)

    def turn(self):
        assert self.armed is None
        s = self.session
        op = s.pending
        before = op and op.accepted
        self.counts['service'] += 1
        chunk = s.service()
        if not chunk and s.pending is op and (not op or before == op.accepted):
            self.counts['empty'] += 1
        return chunk or b''

    async def connect(self, address):
        op = self.session.begin(address, now() + 2)
        while self.session.pending:
            self.turn()
            if self.session.pending:
                await self.wait()
        assert self.session.connected and self.session.connect is op


@contextmanager
def peer(handler):
    """Separate blocking owner. Record bytes against each accepted stream."""
    records = []
    errors = []
    stop = threading.Event()
    with socket.create_server(('127.0.0.1', 0)) as server:
        server.settimeout(.1)

        def run():
            while not stop.is_set():
                try:
                    conn, address = server.accept()
                except TimeoutError:
                    continue
                with conn:
                    conn.settimeout(190)
                    arrivals = []
                    records.append((address, arrivals))
                    try:
                        handler(conn, arrivals)
                    except Exception as error:
                        errors.append(error)
                        return

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        try:
            yield server.getsockname(), records
        finally:
            stop.set()
            thread.join(6)
            assert not thread.is_alive() and not errors, errors


def echo(conn, arrivals):
    while data := conn.recv(4096):
        arrivals.append((now(), data))
        conn.sendall(data)


def resources():
    with open('/proc/self/statm') as stats:
        rss = int(stats.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')
    return rss, len(os.listdir('/proc/self/task')), len(os.listdir('/proc/self/fd'))


def distribution(values):
    ordered = sorted(v * 1000 for v in values)
    return tuple(round(x, 4) for x in (
        statistics.median(ordered), ordered[int(.95 * (len(values)-1))], ordered[-1]))


async def benchmark(mode, args):
    counts = Counter()
    drivers = [Driver(mode, counts) for _ in range(args.clients)]
    with ExitStack() as stack:
        logs = []
        for d in drivers:
            address, records = stack.enter_context(peer(echo))
            logs.append(records)
            stack.enter_context(d.session)
            await d.connect(address)
        counts.clear()

        async def idle(d):
            while now() < end:
                await d.wait(end, idle=True)
                assert not d.turn()

        end = now() + args.idle
        cpu = process_time()
        await asyncio.gather(*(idle(d) for d in drivers))
        print('idle cpu ms', round(1000*(process_time()-cpu), 2), counts, resources())
        counts.clear()
        starts, elapsed, delays, gaps = [], [], [], []
        done = False

        async def ticker():
            while not done:
                due = now() + .002
                await asyncio.sleep(.002)
                gaps.append(now() - due)
                sum(range(1000))

        async def burst(d, index):
            s = d.session
            for i in range(args.commands):
                msg = f'{index}/{i}\n'.encode()
                admitted = now()
                limit = admitted + 2
                op = s.start_write(msg, limit)
                starts.append(op.started - admitted)
                reply = d.turn()
                while len(reply) < len(msg):
                    wake = await d.wait(limit)
                    delays.append(now() - wake)
                    if now() >= limit:
                        raise TimeoutError('echo')
                    reply += d.turn()
                assert reply == msg and op.accepted == len(msg) and op.outcome == 'complete'
                elapsed.append(now() - admitted)

        cpu = process_time()
        tick = asyncio.create_task(ticker())
        try:
            await asyncio.gather(*(burst(d, i) for i, d in enumerate(drivers)))
        finally:
            done = True
            await tick
        print('burst cpu ms', round(1000*(process_time()-cpu), 2), counts)
        for label, samples in zip(('start', 'exchange', 'wake', 'tick'),
                                  (starts, elapsed, delays, gaps)):
            print(label, len(samples), distribution(samples))
    for index, records in enumerate(logs):
        assert len(records) == 1
        assert b"".join(data for _, data in records[0][1]) == b"".join(
            f'{index}/{i}\n'.encode() for i in range(args.commands))


async def lifecycle(mode):
    counts = Counter()
    d = Driver(mode, counts)
    loop = asyncio.get_running_loop()
    reused = 0
    cancellations = []
    with peer(echo) as (address, records), d.session as s:
        old = fd = None
        for i in range(30):
            await d.connect(address)
            current = s._sock.fileno()  # test instrumentation
            reused += current == fd
            task = asyncio.create_task(d.wait(idle=True))
            await asyncio.sleep(0)
            assert d.armed
            if old:
                d.wake(old, 'stale')
                assert not d.armed.done()
            old, fd = d.armed, current
            start = now()
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert d.armed is None
            assert not loop.remove_reader(fd) and not loop.remove_writer(fd)
            op = s.start_write(b'never', now()+1)
            s.retire()
            cancellations.append(now()-start)
            assert op.outcome == 'cancelled' and not op.accepted
            # Let the independent listener catch up before shutdown.
            async with asyncio.timeout(1):
                while len(records) <= i:
                    await asyncio.sleep(.001)
    assert len(records) == 30 and not any(log for _, log in records)
    print('fd reuse', reused, 'cancel+retire ms', distribution(cancellations))

    with socket.socket() as unused:
        unused.bind(('127.0.0.1', 0))
        try:
            await d.connect(unused.getsockname())
        except ConnectionRefusedError as error:
            assert not s.endpoint and s.connect.outcome == 'failed'
            assert '9001' in error.__notes__[0]
        else:
            raise AssertionError('expected refusal')

    for reset in (False, True):
        def status(conn, log):
            sleep(.01)
            conn.sendall(b'a')
            sleep(.03)
            conn.sendall(b'b' * 5000)
            if reset:
                sleep(.05)
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))

        with peer(status) as (address, _), s:
            await d.connect(address)
            result = b''
            try:
                while True:
                    await d.wait(idle=True)
                    result += d.turn()
            except (ConnectionResetError if reset else EOFError):
                assert result == b'a' + b'b'*5000 and not s.endpoint


async def pressure(mode):
    overshoot = []
    for i in range(12):
        def stalled(conn, log):
            sleep(.06)
            while data := conn.recv(65536):
                log.append((now(), data))

        d = Driver(mode, Counter())
        with peer(stalled) as (address, records), d.session as s:
            await d.connect(address)
            s._sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
            op = s.start_write(b'x' * 4_000_000, now() + (4 if i == 11 else .03))
            try:
                d.turn()
                assert 0 < op.accepted < op.requested
                if not i:
                    fd = s._sock.fileno()
                    task = asyncio.create_task(d.wait())
                    await asyncio.sleep(0)
                    assert d.armed
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
                    loop = asyncio.get_running_loop()
                    assert not loop.remove_reader(fd) and not loop.remove_writer(fd)
                    s.retire()
                    assert op.outcome == 'cancelled'
                else:
                    while s.pending:
                        await d.wait()
                        d.turn()
                    assert i == 11 and op.accepted == op.requested and op.calls > 1
            except TimeoutError as error:
                assert i != 11 and op.outcome == "failed" and not s.endpoint and '9001' in error.__notes__[0]
                overshoot.append(op.ended - op.deadline)
        assert len(records) == 1
        assert b''.join(data for _, data in records[0][1]) == b'x' * op.accepted
    print('deadline ms', distribution(overshoot))


async def joint(mode):
    from unittest.mock import patch

    def greeting(conn, log):
        conn.sendall(b'hello')
        echo(conn, log)

    d = Driver(mode, Counter())
    with peer(greeting) as (address, records), d.session as s:
        await d.connect(address)
        async with asyncio.timeout(1):
            while s.snapshot()[1] < 5:
                await asyncio.sleep(.001)
        op = s.start_write(b'one', now()+1)
        await d.wait()
        with patch.object(s, '_recv', side_effect=BlockingIOError) as read:
            assert not d.turn()
            read.assert_called_once()
        assert op.outcome == 'complete' and op.accepted == 3
        reply = b''
        while len(reply) < 8:
            await d.wait()
            reply += d.turn()
        assert reply == b'helloone'
    assert len(records) == 1 and b''.join(x for _, x in records[0][1]) == b'one'


async def silent(mode):
    def sink(conn, log):
        while data := conn.recv(4096):
            log.append((now(), data))

    d = Driver(mode, Counter())
    with peer(sink) as (address, records), d.session as s:
        await d.connect(address)
        op = s.start_write(b'once', now()+1)
        d.turn()
        assert op.outcome == 'complete'
        limit = now()+.025
        while now() < limit:
            await d.wait(limit)
            assert not d.turn()
        assert s.connected and not s.pending
        s.retire()
        assert op.accepted == 4 and op.outcome == 'complete'
    assert len(records) == 1 and b''.join(x for _, x in records[0][1]) == b'once'


async def main(args):
    for mode in [None] + [tuple(v/1000 for v in pair) for pair in args.poll or [(1, 50), (5, 250)]]:
        print('intervals', mode, resources(), flush=True)
        await lifecycle(mode)
        await joint(mode)
        await silent(mode)
        await pressure(mode)
        if args.trace:
            tracemalloc.start()
        await benchmark(mode, args)
        if args.trace:
            print('traced current/peak', tracemalloc.get_traced_memory())
            tracemalloc.stop()
        print('after', resources(), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument('--poll', nargs=2, action='append', type=float, metavar=('ACTIVE_MS', 'IDLE_MS'))
    parser.add_argument('--idle', type=float, default=10)
    parser.add_argument('--commands', type=int, default=100)
    parser.add_argument('--clients', type=int, default=4)
    parser.add_argument('--trace', action='store_true')
    asyncio.run(asyncio.wait_for(main(parser.parse_args()), 180))
