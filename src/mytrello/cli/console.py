"""The terminal of one `mt` call: streams, environment and working directory."""

import io
import os
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

ENCODING = "utf-8"
LINE_END = "\n"


@dataclass(frozen=True)
class Console:
    """Where `mt` reads from and writes to; tests pass in-memory streams."""

    stdin: TextIO
    stdout: TextIO
    stderr: TextIO
    environment: Mapping[str, str]
    cwd: Path

    @classmethod
    def system(cls) -> "Console":
        """The real terminal; all streams in UTF-8 so titles survive any pipe."""
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            _use_utf8(stream)
        return cls(sys.stdin, sys.stdout, sys.stderr, os.environ, Path.cwd())

    def write(self, lines: Iterable[str]) -> None:
        """Write lines to stdout; the only place where `mt` prints results."""
        for line in lines:
            self.stdout.write(line + LINE_END)

    def fail(self, message: str) -> None:
        """Write the one error line to stderr."""
        self.stderr.write(message + LINE_END)


def _use_utf8(stream: TextIO) -> None:
    if not isinstance(stream, io.TextIOWrapper):
        return
    stream.reconfigure(encoding=ENCODING)
