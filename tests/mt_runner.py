"""`mt` run in-process, as a shell would run it, with fixed clock and ids."""

import io
from dataclasses import dataclass
from pathlib import Path

from helpers import (
    FixedClock,
    FixedTicker,
    RecordingLauncher,
    RecordingOpener,
    SequenceIds,
)
from mytrello.cli.console import Console
from mytrello.cli.main import run
from mytrello.cli.session import TextProblemReport
from mytrello.wiring import Ports


@dataclass(frozen=True)
class Result:
    code: int
    out: str
    err: str

    @property
    def lines(self) -> list[str]:
        return self.out.splitlines()


class Mt:
    """Runs `mt` command lines in a working directory, like a shell would."""

    def __init__(self, cwd: Path, clock: FixedClock) -> None:
        self.cwd = cwd
        self.clock = clock
        self.ids = SequenceIds()
        self.ticker = FixedTicker()
        self.launcher = RecordingLauncher()
        self.environment: dict[str, str] = {}

    def __call__(self, *argv: str, stdin: str = "") -> Result:
        out, err = io.StringIO(), io.StringIO()
        console = Console(io.StringIO(stdin), out, err, self.environment, self.cwd)
        ports = Ports(
            report=TextProblemReport(console),
            opener=RecordingOpener(),
            clock=self.clock,
            ids=self.ids,
            ticker=self.ticker,
            launcher=self.launcher,
        )
        code = run(argv, console, ports)
        return Result(code, out.getvalue(), err.getvalue())

    def ok(self, *argv: str, stdin: str = "") -> list[str]:
        result = self(*argv, stdin=stdin)
        assert (result.code, result.err) == (0, ""), result.err
        return result.lines
