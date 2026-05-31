"""Core command-execution, logging, and reporting helpers for the bootstrap script.

Pure standard library only — this module must import and run on the stock
``python3`` that ships with macOS, before Homebrew or any other tooling exists.
"""

from __future__ import annotations

import datetime as _dt
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


# ---------------------------------------------------------------------------
# ANSI colors (auto-disabled when stdout is not a TTY)
# ---------------------------------------------------------------------------
class _Color:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, t: str) -> str:
        return self._wrap("1", t)

    def green(self, t: str) -> str:
        return self._wrap("32", t)

    def yellow(self, t: str) -> str:
        return self._wrap("33", t)

    def red(self, t: str) -> str:
        return self._wrap("31", t)

    def blue(self, t: str) -> str:
        return self._wrap("34", t)

    def dim(self, t: str) -> str:
        return self._wrap("2", t)


# ---------------------------------------------------------------------------
# Result tracking
# ---------------------------------------------------------------------------
class Status(str, Enum):
    INSTALLED = "installed"
    SKIPPED = "skipped"
    FAILED = "failed"
    DRY_RUN = "dry-run"


@dataclass
class ComponentResult:
    name: str
    status: Status
    detail: str = ""


@dataclass
class Report:
    results: list[ComponentResult] = field(default_factory=list)

    def add(self, name: str, status: Status, detail: str = "") -> ComponentResult:
        result = ComponentResult(name=name, status=status, detail=detail)
        self.results.append(result)
        return result

    def counts(self) -> dict[Status, int]:
        out: dict[Status, int] = {s: 0 for s in Status}
        for r in self.results:
            out[r.status] += 1
        return out


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
class Runner:
    """Executes shell commands with dry-run support and tee'd logging."""

    def __init__(self, dry_run: bool, log_path: Path, color: _Color) -> None:
        self.dry_run = dry_run
        self.log_path = log_path
        self.color = color
        self.report = Report()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = log_path.open("a", encoding="utf-8")
        self.log(f"\n===== bootstrap run {_dt.datetime.now().isoformat()} (dry_run={dry_run}) =====")

    # -- logging ------------------------------------------------------------
    def log(self, message: str) -> None:
        self._log_fh.write(message + "\n")
        self._log_fh.flush()

    def info(self, message: str) -> None:
        print(self.color.blue("• ") + message)
        self.log("INFO " + message)

    def ok(self, message: str) -> None:
        print(self.color.green("✓ ") + message)
        self.log("OK   " + message)

    def warn(self, message: str) -> None:
        print(self.color.yellow("! ") + message)
        self.log("WARN " + message)

    def error(self, message: str) -> None:
        print(self.color.red("✗ ") + message, file=sys.stderr)
        self.log("ERR  " + message)

    def header(self, title: str) -> None:
        bar = "═" * (len(title) + 2)
        print()
        print(self.color.bold(self.color.blue(f"╔{bar}╗")))
        print(self.color.bold(self.color.blue(f"║ {title} ║")))
        print(self.color.bold(self.color.blue(f"╚{bar}╝")))
        self.log(f"\n## {title}")

    # -- command execution --------------------------------------------------
    def run(
        self,
        cmd: list[str] | str,
        *,
        check: bool = True,
        capture: bool = False,
        shell: bool = False,
        env: dict | None = None,
        input_text: str | None = None,
    ) -> subprocess.CompletedProcess:
        """Run a command. In dry-run mode the command is logged but not executed."""
        printable = cmd if isinstance(cmd, str) else " ".join(cmd)
        self.log("RUN  " + printable)

        if self.dry_run:
            print(self.color.dim(f"  [dry-run] {printable}"))
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        print(self.color.dim(f"  $ {printable}"))
        result = subprocess.run(
            cmd,
            shell=shell,
            check=False,
            text=True,
            input=input_text,
            capture_output=capture,
            env=env,
        )
        if capture and result.stdout:
            self.log(result.stdout.rstrip())
        if result.returncode != 0:
            self.log(f"EXIT {result.returncode}")
            if check:
                raise subprocess.CalledProcessError(
                    result.returncode, cmd, output=result.stdout, stderr=result.stderr
                )
        return result

    def close(self) -> None:
        self.log(f"===== end run {_dt.datetime.now().isoformat()} =====\n")
        self._log_fh.close()


# ---------------------------------------------------------------------------
# Misc helpers
# ---------------------------------------------------------------------------
def command_exists(name: str) -> bool:
    """Return True if an executable is on PATH."""
    return shutil.which(name) is not None


def make_color(enabled: bool | None = None) -> _Color:
    if enabled is None:
        enabled = sys.stdout.isatty()
    return _Color(enabled)


def default_log_path() -> Path:
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return Path.home() / "dev" / f"bootstrap-{stamp}.log"
