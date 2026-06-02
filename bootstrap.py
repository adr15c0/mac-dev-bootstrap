#!/usr/bin/env python3
"""
mac-dev-bootstrap — one-shot setup for a new Apple Silicon MacBook Pro.

Installs and configures three development domains:
  1. Local application development → Azure
  2. Agentic / GenAI development
  3. Pokemon ROM hacking

Usage:
    python3 bootstrap.py                 # interactive menu
    python3 bootstrap.py --all           # run everything in config.toml
    python3 bootstrap.py --dry-run --all # preview without changing anything
    python3 bootstrap.py --only azure containers
    python3 bootstrap.py --config path/to/config.toml

Runs on the stock macOS python3 (3.9+). Uses only the standard library:
tomllib is used when available (3.11+), otherwise a small built-in TOML
reader parses config.toml so no upgrade or pip install is needed first.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Make sibling packages importable when run from anywhere.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.runner import Runner, Status, make_color, default_log_path  # noqa: E402
from modules import (  # noqa: E402
    foundation,
    languages,
    azure,
    containers,
    agentic,
    romhacking,
    scaffold,
)


# Domains in execution order. Foundation always runs first (Homebrew, shell, git).
DOMAINS = [
    ("foundation", "Foundation: Homebrew, shell, fonts, editors, git/SSH/GPG"),
    ("languages", "Languages: Python, Node, Java, .NET, C/C++"),
    ("azure", "Azure: CLI, azd, Bicep, Terraform, Functions, Cosmos"),
    ("containers", "Containers & data: Docker, kubectl, Postgres, Redis"),
    ("agentic", "Agentic: AI SDK venv, Ollama models, pgvector"),
    ("romhacking", "ROM hacking: devkitPro, emulators, graphics & hex tools"),
    ("scaffold", "Scaffold: ~/dev workspace folders + starter READMEs"),
]


def _load_config(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"Config file not found: {path}")
    text = path.read_text(encoding="utf-8")

    # Prefer the stdlib parser on 3.11+, then an installed tomli, and finally
    # fall back to a minimal built-in reader so this runs on stock macOS 3.9
    # before Homebrew (and a newer Python) ever exists.
    try:
        import tomllib  # Python 3.11+
        return tomllib.loads(text)
    except ModuleNotFoundError:
        pass
    try:
        import tomli  # optional backport, if present
        return tomli.loads(text)
    except ModuleNotFoundError:
        pass
    return _minimal_toml_load(text)


def _strip_toml_comment(line: str) -> str:
    """Remove a trailing # comment, ignoring # inside quoted strings."""
    in_str: str | None = None
    out: list[str] = []
    for ch in line:
        if in_str:
            out.append(ch)
            if ch == in_str:
                in_str = None
        elif ch in ('"', "'"):
            in_str = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out)


def _split_top_level_commas(s: str) -> list[str]:
    """Split on commas that are not inside quoted strings."""
    parts: list[str] = []
    buf: list[str] = []
    in_str: str | None = None
    for ch in s:
        if in_str:
            buf.append(ch)
            if ch == in_str:
                in_str = None
        elif ch in ('"', "'"):
            in_str = ch
            buf.append(ch)
        elif ch == ",":
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf))
    return parts


def _parse_toml_value(raw: str):
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [_parse_toml_value(v) for v in _split_top_level_commas(inner)]
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ('"', "'"):
        return raw[1:-1]
    if raw == "true":
        return True
    if raw == "false":
        return False
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        pass
    return raw


def _minimal_toml_load(text: str) -> dict:
    """Tiny TOML reader covering exactly what config.toml uses:
    [tables], [nested.tables], key = value, booleans, strings, ints/floats,
    and single-line arrays of strings. Not a general TOML parser.
    """
    data: dict = {}
    current: dict = data
    for raw_line in text.splitlines():
        line = _strip_toml_comment(raw_line).strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            path = line[1:-1].strip()
            current = data
            for part in path.split("."):
                part = part.strip()
                node = current.setdefault(part, {})
                if not isinstance(node, dict):
                    node = current[part] = {}
                current = node
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        current[key.strip()] = _parse_toml_value(value)
    return data


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Bootstrap a new Mac for Azure, agentic, and ROM-hacking dev.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--dry-run", action="store_true",
                   help="Preview every action without making changes.")
    p.add_argument("--all", action="store_true",
                   help="Run all domains non-interactively.")
    p.add_argument("--only", nargs="+", metavar="DOMAIN",
                   choices=[d for d, _ in DOMAINS],
                   help="Run only the named domains (foundation auto-included).")
    p.add_argument("--config", type=Path, default=Path(__file__).resolve().parent / "config.toml",
                   help="Path to config.toml (default: alongside this script).")
    p.add_argument("--no-color", action="store_true", help="Disable colored output.")
    return p.parse_args()


def _interactive_select() -> list[str]:
    print("\nWhich domains do you want to set up?\n")
    for i, (key, desc) in enumerate(DOMAINS, start=1):
        print(f"  {i}. {desc}")
    print("\nEnter numbers separated by spaces (e.g. 1 2 3), or 'a' for all.")
    raw = input("Selection: ").strip().lower()
    if raw in ("a", "all", ""):
        return [d for d, _ in DOMAINS]
    chosen: list[str] = []
    for tok in raw.replace(",", " ").split():
        if tok.isdigit() and 1 <= int(tok) <= len(DOMAINS):
            chosen.append(DOMAINS[int(tok) - 1][0])
    # Foundation is a prerequisite for everything else.
    if chosen and "foundation" not in chosen:
        chosen.insert(0, "foundation")
    return chosen or [d for d, _ in DOMAINS]


def _selected_domains(args: argparse.Namespace) -> list[str]:
    if args.all:
        return [d for d, _ in DOMAINS]
    if args.only:
        sel = list(args.only)
        if "foundation" not in sel:
            sel.insert(0, "foundation")
        # Preserve canonical order.
        return [d for d, _ in DOMAINS if d in sel]
    return _interactive_select()


def _run_domain(name: str, r: Runner, cfg: dict, dirs: dict, notes: list[str]) -> None:
    home = Path.home()
    dev = home / "dev"
    if name == "foundation":
        foundation.preflight(r)
        foundation.shell(r, cfg.get("foundation", {}))
        foundation.editors_and_git(r, cfg.get("editors_git", {}))
    elif name == "languages":
        languages.install(r, cfg.get("languages", {}), cfg.get("runtime_versions", {}))
    elif name == "azure":
        azure.install(r, cfg.get("azure", {}), notes)
    elif name == "containers":
        containers.install(r, cfg.get("containers_data", {}), notes)
    elif name == "agentic":
        agentic.install(r, cfg.get("agentic", {}), dev / "agents", notes)
    elif name == "romhacking":
        romhacking.install(r, cfg.get("romhacking", {}), dev / "romhacks", notes)
    elif name == "scaffold":
        scaffold.create(r, cfg.get("scaffold", {}), dev)


def _print_summary(r: Runner, notes: list[str]) -> None:
    c = r.color
    r.header("Summary")
    counts = r.report.counts()
    print(f"  {c.green('installed')}: {counts[Status.INSTALLED]}   "
          f"{c.dim('skipped')}: {counts[Status.SKIPPED]}   "
          f"{c.yellow('dry-run')}: {counts[Status.DRY_RUN]}   "
          f"{c.red('failed')}: {counts[Status.FAILED]}")
    print()

    failures = [x for x in r.report.results if x.status is Status.FAILED]
    if failures:
        print(c.red("Failed components:"))
        for f in failures:
            detail = f" — {f.detail}" if f.detail else ""
            print(f"  ✗ {f.name}{detail}")
        print()

    if notes:
        print(c.bold("Manual follow-up steps:"))
        for n in notes:
            print(c.yellow("  ▸ ") + n.replace("\n", "\n    "))
        print()

    print(c.bold("Standard post-install steps:"))
    for step in (
        "Restart your terminal (or `source ~/.zprofile ~/.zshrc`) to load PATH changes.",
        "`gh auth login` — authenticate the GitHub CLI.",
        "`az login` — authenticate the Azure CLI.",
        "Launch Docker Desktop once to start the daemon.",
        "Open VS Code, run 'Shell Command: Install code command in PATH', then re-run "
        "to add Copilot extensions if they were skipped.",
    ):
        print(c.blue("  ▸ ") + step)
    print(f"\nFull log: {r.log_path}")


def main() -> int:
    args = _parse_args()
    cfg = _load_config(args.config)

    color = make_color(False if args.no_color else None)
    log_path = default_log_path()
    r = Runner(dry_run=args.dry_run, log_path=log_path, color=color)

    if args.dry_run:
        r.warn("DRY-RUN mode: no changes will be made.")

    domains = _selected_domains(args)
    r.info(f"Selected domains: {', '.join(domains)}")

    notes: list[str] = []
    dirs: dict = {}
    try:
        for name in domains:
            _run_domain(name, r, cfg, dirs, notes)
    except KeyboardInterrupt:
        r.error("Interrupted by user.")
        return 130
    finally:
        _print_summary(r, notes)
        r.close()

    failed = r.report.counts()[Status.FAILED]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
