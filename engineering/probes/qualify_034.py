"""Offline Dumb Queue qualification."""

import unittest
import weakref
from unittest.mock import patch

from clonker.dumb_queue import DumbQueue


class QueueTests(unittest.TestCase):
    def test_empty(self):
        queue = DumbQueue()
        self.assertIsNone(queue.take())
        self.assertEqual(queue.clear_pending(), 0)
        self.assertEqual(queue.status(), {
            "pending": 0, "outstanding": 0, "capacity": 128,
            "peak_outstanding": 0, "oldest_age_seconds": None,
        })

    def test_invalid_capacity(self):
        for capacity in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                DumbQueue(capacity)

    def test_full_fifo_and_recovery(self):
        queue = DumbQueue()
        payload = []
        items = [queue.admit(payload) for _ in range(128)]
        with self.assertRaises(OverflowError):
            queue.admit(None)
        for item in items:
            self.assertIs(queue.take(), item)
            self.assertIs(item.payload, payload)
            queue.retire(item)
        self.assertEqual(queue.outstanding, 0)
        queue.admit(None)
        self.assertEqual(queue.status()["peak_outstanding"], 128)

    def test_bypass(self):
        queue = DumbQueue()
        a, b, c, d = [queue.admit(value) for value in range(4)]
        self.assertIsNone(queue.take(lambda item: False))
        self.assertIs(queue.take(lambda item: item is c), c)
        self.assertEqual([queue.take() for _ in range(3)], [a, b, d])
        self.assertEqual(queue.outstanding, 4)

    def test_continuation_at_capacity(self):
        queue = DumbQueue(2)
        first = queue.admit([])
        second = queue.admit([])
        self.assertIs(queue.take(), first)
        with self.assertRaises(OverflowError):
            queue.admit(None)
        queue.requeue(first)
        self.assertIs(queue.take(), second)
        queue.retire(second)
        self.assertIs(queue.take(), first)
        queue.retire(first)
        self.assertEqual(queue.outstanding, 0)

    def test_delayed_continuation(self):
        queue = DumbQueue(1)
        item = queue.admit(10)
        queue.requeue(queue.take())
        self.assertIsNone(queue.take(lambda work: work.payload <= 9))
        with self.assertRaises(OverflowError):
            queue.admit(None)
        self.assertIs(queue.take(lambda work: work.payload <= 10), item)

    def test_clear_during_execution(self):
        queue = DumbQueue(2)
        active = queue.admit(None)
        pending = queue.admit(None)
        queue.take()
        self.assertEqual(queue.clear_pending(), 1)
        self.assertEqual(queue.outstanding, 1)
        self.assertIsNone(queue.take())
        with self.assertRaises(KeyError):
            queue.requeue(pending)
        queue.admit(None)
        with self.assertRaises(OverflowError):
            queue.admit(None)
        queue.retire(active)
        queue.admit(None)

    def test_invalid_transitions(self):
        queue = DumbQueue()
        other = DumbQueue()
        item = queue.admit(None)
        for operation in (queue.retire, queue.requeue):
            with self.assertRaises(KeyError):
                operation(item)
        queue.take()
        with self.assertRaises(KeyError):
            other.retire(item)
        queue.requeue(item)
        with self.assertRaises(KeyError):
            queue.requeue(item)
        queue.retire(queue.take())
        for operation in (queue.retire, queue.requeue):
            with self.assertRaises(KeyError):
                operation(item)
        self.assertEqual(queue.outstanding, 0)

    @patch("clonker.dumb_queue.monotonic")
    def test_diagnostics(self, clock):
        queue = DumbQueue(3)
        clock.return_value = 0
        first = queue.admit(None)
        queue.take()
        clock.return_value = 2
        queue.admit(None)
        clock.return_value = 5
        self.assertEqual(queue.status(), {
            "pending": 1, "outstanding": 2, "capacity": 3,
            "peak_outstanding": 2, "oldest_age_seconds": 5,
        })
        queue.requeue(first)
        self.assertEqual(queue.status()["oldest_age_seconds"], 5)
        queue.retire(queue.take(lambda item: item is first))
        self.assertEqual(queue.status()["oldest_age_seconds"], 3)
        queue.clear_pending()
        self.assertIsNone(queue.status()["oldest_age_seconds"])
        self.assertEqual(queue.status()["peak_outstanding"], 2)

    def test_no_retained_items(self):
        queue = DumbQueue(1)
        for _ in range(1000):
            reference = weakref.ref(queue.admit(None))
            queue.retire(queue.take())
            self.assertIsNone(reference())


if __name__ == "__main__":
    unittest.main()
