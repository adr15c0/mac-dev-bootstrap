"""Languages & runtimes: Python (pyenv+uv), Node (nvm), .NET, Java, C/C++ toolchain."""

from __future__ import annotations

import os
from pathlib import Path

from lib import brew
from lib.runner import Runner, Status


def install(r: Runner, cfg: dict, versions: dict) -> None:
    r.header("Languages & Runtimes")

    if cfg.get("python", True):
        _install_python(r, versions.get("python", "3.13"))
    if cfg.get("node", True):
        _install_node(r, versions.get("node", "lts"))
    if cfg.get("java", True):
        _install_java(r, versions.get("java", "21"))
    if cfg.get("dotnet", True):
        _install_dotnet(r)
    if cfg.get("cpp_toolchain", True):
        _install_cpp(r)


# ---------------------------------------------------------------------------
# Python: pyenv + uv
# ---------------------------------------------------------------------------
def _install_python(r: Runner, version: str) -> None:
    brew.ensure_formula(r, "pyenv", label="pyenv")
    brew.ensure_formula(r, "uv", label="uv")
    _ensure_pyenv_shellenv(r)

    # Resolve a concrete patch version for the requested minor (e.g. 3.13 -> 3.13.x).
    r.info(f"Ensuring Python {version} via pyenv (this can take a few minutes to compile)…")
    r.run(f'pyenv install --skip-existing {version}', shell=True, check=False)
    r.run(f'pyenv global {version}', shell=True, check=False)
    r.report.add(f"Python {version}", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _ensure_pyenv_shellenv(r: Runner) -> None:
    zshrc = Path.home() / ".zshrc"
    block = (
        '\n# pyenv\n'
        'export PYENV_ROOT="$HOME/.pyenv"\n'
        '[[ -d $PYENV_ROOT/bin ]] && export PATH="$PYENV_ROOT/bin:$PATH"\n'
        'eval "$(pyenv init - zsh)"\n'
    )
    _append_once(r, zshrc, "pyenv init", block, "pyenv shell integration")
    # Make pyenv usable for the rest of this process.
    os.environ["PYENV_ROOT"] = str(Path.home() / ".pyenv")
    os.environ["PATH"] = f"{Path.home()}/.pyenv/bin:" + os.environ.get("PATH", "")


# ---------------------------------------------------------------------------
# Node: nvm + LTS
# ---------------------------------------------------------------------------
def _install_node(r: Runner, version: str) -> None:
    nvm_dir = Path.home() / ".nvm"
    if nvm_dir.exists():
        r.ok("nvm already installed")
        r.report.add("nvm", Status.SKIPPED)
    else:
        r.info("Installing nvm…")
        url = "https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh"
        r.run(f'PROFILE=/dev/null bash -c "$(curl -fsSL {url})"', shell=True, check=False)
        r.report.add("nvm", Status.DRY_RUN if r.dry_run else Status.INSTALLED)

    _ensure_nvm_shellenv(r)

    target = "--lts" if version == "lts" else version
    r.info(f"Installing Node ({version}) via nvm…")
    # nvm is a shell function, so it must be sourced before use.
    nvm_cmd = (
        'export NVM_DIR="$HOME/.nvm"; '
        '[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"; '
        f'nvm install {target} && nvm alias default {target}'
    )
    r.run(nvm_cmd, shell=True, check=False)
    r.report.add(f"Node ({version})", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _ensure_nvm_shellenv(r: Runner) -> None:
    zshrc = Path.home() / ".zshrc"
    block = (
        '\n# nvm\n'
        'export NVM_DIR="$HOME/.nvm"\n'
        '[ -s "$NVM_DIR/nvm.sh" ] && \\. "$NVM_DIR/nvm.sh"\n'
        '[ -s "$NVM_DIR/bash_completion" ] && \\. "$NVM_DIR/bash_completion"\n'
    )
    _append_once(r, zshrc, 'export NVM_DIR', block, "nvm shell integration")


# ---------------------------------------------------------------------------
# Java: Temurin JDK
# ---------------------------------------------------------------------------
def _install_java(r: Runner, version: str) -> None:
    cask = f"temurin@{version}"
    brew.ensure_cask(r, cask, label=f"Temurin JDK {version}")


# ---------------------------------------------------------------------------
# .NET SDK
# ---------------------------------------------------------------------------
def _install_dotnet(r: Runner) -> None:
    brew.ensure_cask(r, "dotnet-sdk", label=".NET SDK")


# ---------------------------------------------------------------------------
# C/C++ toolchain (for ROM decomp builds)
# ---------------------------------------------------------------------------
def _install_cpp(r: Runner) -> None:
    # The Xcode CLT provide clang/make; llvm adds newer clang-format/clang-tidy,
    # and these GNU tools are commonly required by decomp Makefiles.
    for formula, label in (
        ("llvm", "LLVM/Clang"),
        ("make", "GNU Make"),
        ("coreutils", "GNU coreutils"),
        ("gcc", "GCC"),
    ):
        brew.ensure_formula(r, formula, label=label)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _append_once(r: Runner, path: Path, marker: str, block: str, label: str) -> None:
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if marker in existing:
        r.ok(f"{label} already configured")
        return
    if r.dry_run:
        r.info(f"[dry-run] would add {label} to {path}")
        return
    with path.open("a", encoding="utf-8") as fh:
        fh.write(block)
    r.ok(f"Added {label} to {path}")
