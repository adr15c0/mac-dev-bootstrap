"""Homebrew helper functions: install detection and idempotent install wrappers.

All functions take a :class:`lib.runner.Runner` and record results into its report.
Designed for Apple Silicon (Homebrew at ``/opt/homebrew``) but works on Intel too.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .runner import Runner, Status, command_exists


HOMEBREW_PREFIX_ARM = "/opt/homebrew"
HOMEBREW_PREFIX_INTEL = "/usr/local"


def brew_prefix() -> str:
    """Return the Homebrew prefix for this machine's architecture."""
    if Path(HOMEBREW_PREFIX_ARM, "bin", "brew").exists():
        return HOMEBREW_PREFIX_ARM
    if Path(HOMEBREW_PREFIX_INTEL, "bin", "brew").exists():
        return HOMEBREW_PREFIX_INTEL
    # Best guess based on architecture.
    return HOMEBREW_PREFIX_ARM if os.uname().machine == "arm64" else HOMEBREW_PREFIX_INTEL


def brew_bin() -> str:
    """Return the full path to the brew executable, falling back to PATH."""
    candidate = Path(brew_prefix(), "bin", "brew")
    if candidate.exists():
        return str(candidate)
    found = shutil.which("brew")
    return found or str(candidate)


def ensure_homebrew(r: Runner) -> bool:
    """Install Homebrew if it is missing. Returns True if brew is available afterward."""
    if command_exists("brew") or Path(brew_bin()).exists():
        r.ok("Homebrew already installed")
        r.report.add("Homebrew", Status.SKIPPED)
        return True

    r.info("Installing Homebrew…")
    install_url = "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"
    try:
        r.run(f'/bin/bash -c "$(curl -fsSL {install_url})"', shell=True)
    except Exception as exc:  # noqa: BLE001
        r.error(f"Homebrew install failed: {exc}")
        r.report.add("Homebrew", Status.FAILED, str(exc))
        return False

    # Ensure shellenv is on PATH for the current process and future shells.
    _ensure_shellenv(r)
    r.report.add("Homebrew", Status.INSTALLED if not r.dry_run else Status.DRY_RUN)
    return True


def _ensure_shellenv(r: Runner) -> None:
    """Append ``brew shellenv`` to ~/.zprofile and load it into the current process."""
    prefix = brew_prefix()
    line = f'eval "$({prefix}/bin/brew shellenv)"'
    zprofile = Path.home() / ".zprofile"

    existing = zprofile.read_text(encoding="utf-8") if zprofile.exists() else ""
    if line not in existing:
        if r.dry_run:
            r.info(f"[dry-run] would append brew shellenv to {zprofile}")
        else:
            with zprofile.open("a", encoding="utf-8") as fh:
                fh.write(f"\n# Homebrew\n{line}\n")
            r.ok(f"Added brew shellenv to {zprofile}")

    # Make brew usable for the remainder of this process.
    os.environ["PATH"] = f"{prefix}/bin:{prefix}/sbin:" + os.environ.get("PATH", "")


def _brew_list_contains(r: Runner, name: str, cask: bool) -> bool:
    """Return True if a formula/cask is already installed."""
    if r.dry_run and not command_exists("brew"):
        return False
    args = [brew_bin(), "list"]
    if cask:
        args.append("--cask")
    args.append(name)
    result = r.run(args, check=False, capture=True)
    return result.returncode == 0


def ensure_formula(r: Runner, name: str, *, label: str | None = None) -> Status:
    """Install a Homebrew formula if not already present."""
    label = label or name
    if _brew_list_contains(r, name, cask=False):
        r.ok(f"{label} already installed")
        return r.report.add(label, Status.SKIPPED).status
    r.info(f"Installing {label}…")
    try:
        r.run([brew_bin(), "install", name])
    except Exception as exc:  # noqa: BLE001
        r.error(f"Failed to install {label}: {exc}")
        return r.report.add(label, Status.FAILED, str(exc)).status
    status = Status.DRY_RUN if r.dry_run else Status.INSTALLED
    return r.report.add(label, status).status


def ensure_cask(r: Runner, name: str, *, label: str | None = None) -> Status:
    """Install a Homebrew cask (GUI app) if not already present."""
    label = label or name
    if _brew_list_contains(r, name, cask=True):
        r.ok(f"{label} already installed")
        return r.report.add(label, Status.SKIPPED).status
    r.info(f"Installing {label} (cask)…")
    try:
        r.run([brew_bin(), "install", "--cask", name])
    except Exception as exc:  # noqa: BLE001
        r.error(f"Failed to install {label}: {exc}")
        return r.report.add(label, Status.FAILED, str(exc)).status
    status = Status.DRY_RUN if r.dry_run else Status.INSTALLED
    return r.report.add(label, status).status


def tap(r: Runner, tap_name: str) -> None:
    """Add a Homebrew tap (idempotent)."""
    result = r.run([brew_bin(), "tap"], check=False, capture=True)
    if tap_name in (result.stdout or ""):
        r.ok(f"Tap {tap_name} already added")
        return
    r.run([brew_bin(), "tap", tap_name], check=False)


def start_service(r: Runner, name: str) -> None:
    """Start (and register at login) a brew service such as postgresql or redis."""
    r.run([brew_bin(), "services", "start", name], check=False)
