"""Foundation: preflight checks, Homebrew, shell, fonts, editors, and git/SSH/GPG."""

from __future__ import annotations

import os
import platform
from pathlib import Path

from lib import brew
from lib.runner import Runner, Status, command_exists


# ---------------------------------------------------------------------------
# Preflight
# ---------------------------------------------------------------------------
def preflight(r: Runner) -> None:
    r.header("Preflight")

    system = platform.system()
    if system != "Darwin":
        r.warn(f"This script targets macOS; detected {system}. Continuing anyway (dry-run advised).")
    else:
        r.ok(f"macOS {platform.mac_ver()[0]} detected")

    machine = os.uname().machine if hasattr(os, "uname") else platform.machine()
    if machine != "arm64":
        r.warn(f"Expected Apple Silicon (arm64); detected {machine}.")
    else:
        r.ok("Apple Silicon (arm64) detected")

    _ensure_xcode_clt(r)
    brew.ensure_homebrew(r)


def _ensure_xcode_clt(r: Runner) -> None:
    # `xcode-select -p` exits 0 when the CLT path is configured.
    result = r.run(["xcode-select", "-p"], check=False, capture=True)
    if result.returncode == 0 and not r.dry_run:
        r.ok("Xcode Command Line Tools already installed")
        r.report.add("Xcode CLT", Status.SKIPPED)
        return
    r.info("Triggering Xcode Command Line Tools install (a GUI dialog may appear)…")
    r.run(["xcode-select", "--install"], check=False)
    r.report.add("Xcode CLT", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                 "Finish any GUI prompt before re-running.")


# ---------------------------------------------------------------------------
# Shell + fonts
# ---------------------------------------------------------------------------
def shell(r: Runner, cfg: dict) -> None:
    r.header("Shell & Fonts")

    if cfg.get("oh_my_zsh", True):
        _install_oh_my_zsh(r)
    if cfg.get("zsh_autosuggestions", True):
        _install_zsh_plugin(r, "zsh-autosuggestions",
                            "https://github.com/zsh-users/zsh-autosuggestions")
    if cfg.get("zsh_syntax_highlighting", True):
        _install_zsh_plugin(r, "zsh-syntax-highlighting",
                            "https://github.com/zsh-users/zsh-syntax-highlighting")
    if cfg.get("zsh_autosuggestions", True) or cfg.get("zsh_syntax_highlighting", True):
        _enable_zsh_plugins(r, cfg)
    if cfg.get("nerd_font", True):
        brew.ensure_cask(r, "font-meslo-lg-nerd-font", label="Meslo Nerd Font")


def _omz_dir() -> Path:
    return Path.home() / ".oh-my-zsh"


def _install_oh_my_zsh(r: Runner) -> None:
    if _omz_dir().exists():
        r.ok("Oh My Zsh already installed")
        r.report.add("Oh My Zsh", Status.SKIPPED)
        return
    r.info("Installing Oh My Zsh (unattended)…")
    url = "https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh"
    # RUNZSH=no keeps the installer from dropping us into a subshell.
    r.run(f'RUNZSH=no CHSH=no sh -c "$(curl -fsSL {url})"', shell=True, check=False)
    r.report.add("Oh My Zsh", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _custom_plugins_dir() -> Path:
    base = os.environ.get("ZSH_CUSTOM") or str(_omz_dir() / "custom")
    return Path(base) / "plugins"


def _install_zsh_plugin(r: Runner, name: str, repo: str) -> None:
    dest = _custom_plugins_dir() / name
    if dest.exists():
        r.ok(f"{name} already installed")
        r.report.add(name, Status.SKIPPED)
        return
    if not _omz_dir().exists() and not r.dry_run:
        r.warn(f"Oh My Zsh not present; skipping {name}")
        r.report.add(name, Status.SKIPPED, "requires Oh My Zsh")
        return
    r.info(f"Installing {name}…")
    if not r.dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
    r.run(["git", "clone", "--depth=1", repo, str(dest)], check=False)
    r.report.add(name, Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _enable_zsh_plugins(r: Runner, cfg: dict) -> None:
    """Ensure the plugins are listed in ~/.zshrc's plugins=(...) line."""
    zshrc = Path.home() / ".zshrc"
    if not zshrc.exists():
        return
    wanted = []
    if cfg.get("zsh_autosuggestions", True):
        wanted.append("zsh-autosuggestions")
    if cfg.get("zsh_syntax_highlighting", True):
        wanted.append("zsh-syntax-highlighting")

    text = zshrc.read_text(encoding="utf-8")
    if all(p in text for p in wanted):
        r.ok("zsh plugins already enabled in ~/.zshrc")
        return
    if r.dry_run:
        r.info(f"[dry-run] would enable plugins {wanted} in ~/.zshrc")
        return

    import re
    plugins_line = "plugins=(git " + " ".join(wanted) + ")"
    if "plugins=(" in text:
        text = re.sub(r"plugins=\([^)]*\)", plugins_line, text, count=1)
    else:
        text += f"\n{plugins_line}\n"
    zshrc.write_text(text, encoding="utf-8")
    r.ok("Enabled zsh plugins in ~/.zshrc")


# ---------------------------------------------------------------------------
# Editors + Git
# ---------------------------------------------------------------------------
def editors_and_git(r: Runner, cfg: dict) -> None:
    r.header("Editors & Git")

    if cfg.get("vscode", True):
        brew.ensure_cask(r, "visual-studio-code", label="VS Code")
    if cfg.get("vscode_copilot", True):
        _install_vscode_extensions(r)
    if cfg.get("github_cli", True):
        brew.ensure_formula(r, "gh", label="GitHub CLI")
    if cfg.get("git_global_config", True):
        _configure_git(r)
    if cfg.get("ssh_key", True):
        _generate_ssh_key(r)
    if cfg.get("gpg_signing", True):
        _configure_gpg_signing(r)


def _install_vscode_extensions(r: Runner) -> None:
    if not command_exists("code") and not r.dry_run:
        r.warn("`code` CLI not on PATH yet; open VS Code once and run "
               "'Shell Command: Install code command in PATH'. Skipping extensions.")
        r.report.add("VS Code Copilot extensions", Status.SKIPPED, "code CLI missing")
        return
    for ext in ("GitHub.copilot", "GitHub.copilot-chat"):
        r.run(["code", "--install-extension", ext, "--force"], check=False)
    r.report.add("VS Code Copilot extensions",
                 Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _configure_git(r: Runner) -> None:
    name = _get_git_config(r, "user.name")
    email = _get_git_config(r, "user.email")

    if not name:
        name = _prompt(r, "Git user.name (e.g. Alex Ruiz): ")
        if name:
            r.run(["git", "config", "--global", "user.name", name], check=False)
    if not email:
        email = _prompt(r, "Git user.email (e.g. alex@example.com): ")
        if email:
            r.run(["git", "config", "--global", "user.email", email], check=False)

    # Sensible global defaults (idempotent).
    defaults = {
        "init.defaultBranch": "main",
        "pull.rebase": "false",
        "push.autoSetupRemote": "true",
        "core.editor": "code --wait",
        "alias.co": "checkout",
        "alias.br": "branch",
        "alias.st": "status",
        "alias.last": "log -1 HEAD",
        "alias.lg": "log --oneline --graph --decorate --all",
    }
    for key, value in defaults.items():
        r.run(["git", "config", "--global", key, value], check=False)
    r.ok("Configured git global defaults + aliases")
    r.report.add("git global config", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _get_git_config(r: Runner, key: str) -> str:
    if r.dry_run:
        return ""
    result = r.run(["git", "config", "--global", "--get", key], check=False, capture=True)
    return (result.stdout or "").strip()


def _prompt(r: Runner, message: str) -> str:
    if r.dry_run:
        r.info(f"[dry-run] would prompt: {message!r}")
        return ""
    try:
        return input(message).strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def _generate_ssh_key(r: Runner) -> None:
    key = Path.home() / ".ssh" / "id_ed25519"
    if key.exists():
        r.ok("SSH key already exists (~/.ssh/id_ed25519)")
        r.report.add("SSH key", Status.SKIPPED)
        return
    email = _get_git_config(r, "user.email") or "your_email@example.com"
    r.info("Generating ed25519 SSH key…")
    if not r.dry_run:
        key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    r.run(["ssh-keygen", "-t", "ed25519", "-C", email, "-f", str(key), "-N", ""], check=False)
    r.report.add("SSH key", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                 "Add the public key to GitHub: gh ssh-key add ~/.ssh/id_ed25519.pub")


def _configure_gpg_signing(r: Runner) -> None:
    # GPG + a pinentry that works in the macOS GUI.
    brew.ensure_formula(r, "gnupg", label="GnuPG")
    brew.ensure_formula(r, "pinentry-mac", label="pinentry-mac")

    gpg_conf_dir = Path.home() / ".gnupg"
    if not r.dry_run:
        gpg_conf_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        agent_conf = gpg_conf_dir / "gpg-agent.conf"
        pinentry = Path(brew.brew_prefix()) / "bin" / "pinentry-mac"
        line = f"pinentry-program {pinentry}\n"
        existing = agent_conf.read_text(encoding="utf-8") if agent_conf.exists() else ""
        if "pinentry-program" not in existing:
            agent_conf.write_text(existing + line, encoding="utf-8")

    r.info("GPG installed. To create a signing key run: gpg --full-generate-key")
    r.info("Then: git config --global user.signingkey <KEYID>; "
           "git config --global commit.gpgsign true")
    r.run(["git", "config", "--global", "gpg.program",
           str(Path(brew.brew_prefix()) / "bin" / "gpg")], check=False)
    r.report.add("GPG signing", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                 "Generate a key with `gpg --full-generate-key`, then set user.signingkey.")
