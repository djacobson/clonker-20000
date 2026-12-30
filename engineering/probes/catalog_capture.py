"""Assert application events by rendering only the test's new history."""

from contextlib import contextmanager
from logging import WARNING
from types import SimpleNamespace

from clonker.system import diagnostic_catalog as events, diagnostics


@contextmanager
def capture(owner=None, level=WARNING):
    start = diagnostics.recorder.sequence
    output = []
    yield SimpleNamespace(output=output)
    for record in diagnostics.recorder.snapshot():
        definition = events.CATALOG[record.number]
        if (record.sequence > start and definition.level >= level
                and (owner is None or definition.owner == owner)):
            output.append(diagnostics.render(record))
    if not output:
        raise AssertionError("Missing application diagnostic")
