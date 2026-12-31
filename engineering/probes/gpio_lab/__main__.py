"""Run from the installed app directory."""

from datetime import datetime, timezone
from pathlib import Path
import os
import signal

from .report import report
from .session import Journal, session


def main(directory=None, run=session):
    directory = directory or Path.home() / "clonker-20000/runtime"
    directory.mkdir(exist_ok=True, parents=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = (directory / f"gpio-lab-{stamp}.txt").absolute()
    journal = Journal()
    status = "complete"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as output:
        os.fchmod(fd, 0o600)
        try:
            run(journal)
        except KeyboardInterrupt:
            status = "partial Ctrl-C"
        except Exception as error:
            status = f"partial {type(error).__name__} {error}"
        # Finish the private file even if another interrupt arrives during formatting.
        previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            for line in report(journal, status):
                print(line, file=output)
            output.flush()
        finally:
            signal.signal(signal.SIGINT, previous)
    print(f"\n{status}. Saved {path}")
    return int(status != "complete")


if __name__ == "__main__":
    raise SystemExit(main())
