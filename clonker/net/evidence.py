# The Clonker 20000
# clonker/net/evidence.py
# Clonker Designed by David Jacobson

"""Transport correlation and safe scalar extraction. Owners decide delivery.

A child task inherits context, but never implicitly inherits an action.
Only dedicated LG setup workers explicitly borrow it until ready.
"""

import asyncio
from contextvars import ContextVar
from itertools import count
from weakref import ref

_numbers = count(1)
_binding = ContextVar("transport_action", default=None)


def number():
    return next(_numbers)


def bind(invocation, step):
    return _binding.set((ref(asyncio.current_task()), invocation, step) if invocation else None)


def reset(token):
    _binding.reset(token)


def action():
    binding = _binding.get()
    if binding:
        try:
            task = binding[0]()
            if task is not None and task is asyncio.current_task():
                return binding[1:]
        except RuntimeError:
            pass  # Standalone synchronous TCP.
    return None, None


def kind(error):
    name = type(error).__name__
    return name if len(name) <= 56 and name.isascii() and name.isidentifier() else "Exception"


def errno(error):
    for item in (error, error.__cause__, error.__context__):
        if isinstance(item, OSError) and type(item.errno) is int and item.errno.bit_length() <= 64:
            return item.errno
