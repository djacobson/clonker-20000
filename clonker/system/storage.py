# The Clonker 20000
# clonker/system/storage.py
# Clonker Designed by David Jacobson

"""Bounded startup reads with last-known-good fallback.

The caller validates each candidate and signals invalid content with
ValueError. Recovery never repairs, promotes or consumes a file.
"""

import logging
import os
from pathlib import Path

_log = logging.getLogger(__name__)


def read_validated(path, limit, validate):
    """Return the first usable result, or raise if every candidate fails."""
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
                raise ValueError("File size changed during read")
            return validate(contents)
        except (OSError, ValueError) as error:
            # Parser exceptions may contain credentials.
            _log.warning("Rejected %s (%s)", candidate, type(error).__name__)
    raise RuntimeError(f"No valid file or backup for {primary}")
