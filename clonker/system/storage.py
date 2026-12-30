# The Clonker 20000
# clonker/system/storage.py
# Clonker Designed by David Jacobson

"""Bounded recovery reads and durable single-file replacement.

The caller validates each candidate and signals invalid content with
ValueError. Recovery never repairs, promotes or consumes a file.
"""

import errno
import os
import tempfile
from pathlib import Path

from clonker.system import diagnostic_catalog as events, diagnostics


def read_validated(path, limit, validate, *, strict=False):
    """Return the first usable result or raise on exhaustion.

    Strict save checks allow missing or invalid candidates but propagate
    ambiguous I/O failures, including short reads.
    """
    primary = Path(path)
    for suffix in ("", ".bak", ".bak.old"):
        candidate = primary.with_name(primary.name + suffix)
        try:
            with candidate.open("rb") as stream:
                size = os.fstat(stream.fileno()).st_size
                if size > limit:
                    raise ValueError("File exceeds byte limit")
                contents = stream.read(size + 1)
            if len(contents) != size:
                raise OSError("File size changed during read")
            return validate(contents)
        except (OSError, ValueError) as error:
            if strict and isinstance(error, OSError) and not isinstance(error, FileNotFoundError):
                raise
            # Parser exceptions may contain credentials.
            diagnostics.file_event(events.FILE_REJECTED, suffix or "primary", type(error).__name__)
    raise RuntimeError(f"No valid file or backup for {primary}")


class WriteFailure(Exception):
    """A failed replacement. None means rename may have taken effect."""

    def __init__(self, destination, phase, replaced):
        super().__init__(destination, phase, replaced)
        self.destination = destination
        self.phase = phase
        self.replaced = replaced


def replace_bytes(destination, contents, validate):
    """Install validated bytes privately and durably in a trusted directory."""
    destination = Path(destination)
    temporary = None
    replaced = False
    phase = "create"
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            phase = "write"
            if stream.write(contents) != len(contents):
                raise OSError("Short write")
            phase = "flush"
            stream.flush()
            phase = "file sync"
            os.fsync(stream.fileno())
            phase = "close"
        phase = "verify"
        with temporary.open("rb") as stream:
            actual = stream.read(len(contents) + 1)
        if actual != contents:
            raise ValueError("Readback mismatch")
        validate(actual)

        phase = "replace"
        try:
            os.replace(temporary, destination)
        except OSError as error:
            # POSIX excludes EIO from the no-change guarantee.
            if error.errno in (None, errno.EIO):
                replaced = None
            raise
        temporary = None
        replaced = True
        phase = "directory sync"
        directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except Exception as error:
        raise WriteFailure(destination, phase, replaced) from error
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                diagnostics.file_event(events.TEMP_CLEANUP, type(error).__name__)
