"""Pokemon ROM hacking: devkitPro, agbcc, emulators, graphics & hex tools."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from lib import brew
from lib.runner import Runner, Status, command_exists

# Official macOS .pkg installer — the old Homebrew tap no longer exists.
_DEVKITPRO_PKG_URL = (
    "https://github.com/devkitPro/pacman/releases/download/v6.0.2/"
    "devkitpro-pacman-installer.pkg"
)


def install(r: Runner, cfg: dict, romhacks_dir: Path, notes: list[str]) -> None:
    r.header("Pokemon ROM Hacking")

    if cfg.get("devkitpro", True):
        _install_devkitpro(r, notes)
    if cfg.get("agbcc", True):
        _setup_agbcc(r, romhacks_dir, notes)
    if cfg.get("mgba", True):
        brew.ensure_cask(r, "mgba", label="mGBA emulator")
    if cfg.get("desmume", True):
        brew.ensure_cask(r, "desmume", label="DeSmuME (NDS emulator)")
    if cfg.get("porymap", True):
        _install_porymap(r, notes)
    if cfg.get("poryscript", True):
        _install_poryscript(r, notes)
    if cfg.get("gimp", True):
        brew.ensure_cask(r, "gimp", label="GIMP")
    if cfg.get("aseprite", True):
        _install_aseprite(r, notes)
    if cfg.get("hex_fiend", True):
        brew.ensure_cask(r, "hex-fiend", label="Hex Fiend")
    if cfg.get("dotnet_runtime_for_wintools", True):
        notes.append(
            "Windows-only tools (HMA, Tilemap Studio): run them with Wine/CrossOver or "
            "a Parallels Windows VM. .NET SDK (installed earlier) covers the runtime; "
            "for Wine install `brew install --cask --no-quarantine wine-stable`."
        )
    if cfg.get("document_windows_tools", True):
        notes.append(
            "Hex editing on macOS: Hex Fiend replaces HxD. For Hex Maniac Advance (HMA) "
            "structure editing there is no native port — use Wine/CrossOver/Parallels."
        )


# ---------------------------------------------------------------------------
# devkitPro / devkitARM
# ---------------------------------------------------------------------------
def _install_devkitpro(r: Runner, notes: list[str]) -> None:
    devkitpro = Path("/opt/devkitpro")
    if devkitpro.exists():
        r.ok("devkitPro already installed")
        r.report.add("devkitPro", Status.SKIPPED)
        _ensure_devkitpro_shellenv(r)
        return

    # The old Homebrew tap (devkitpro/devkitpro) no longer exists.
    # devkitPro now ships a macOS .pkg installer.
    if not command_exists("dkp-pacman"):
        _install_devkitpro_pkg(r, notes)
        if not r.dry_run and not command_exists("dkp-pacman"):
            # pkg install failed; fall back to manual-install note.
            notes.append(
                "devkitPro: automatic install failed. Install manually from "
                "https://github.com/devkitPro/pacman/releases then run "
                "`sudo dkp-pacman -S gba-dev nds-dev`."
            )
            return
    else:
        r.ok("devkitPro pacman already installed")

    r.info("Installing gba-dev and nds-dev groups (needs sudo)…")
    r.run("sudo dkp-pacman --noconfirm -S gba-dev nds-dev", shell=True, check=False)
    _ensure_devkitpro_shellenv(r)
    r.report.add("devkitPro (gba-dev, nds-dev)",
                 Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _install_devkitpro_pkg(r: Runner, notes: list[str]) -> None:
    """Download and install the official devkitPro pacman .pkg for macOS."""
    r.info(f"Downloading devkitPro pacman installer from {_DEVKITPRO_PKG_URL}…")
    tmp_dir = Path(tempfile.mkdtemp())
    pkg_path = tmp_dir / "devkitpro-pacman-installer.pkg"

    r.run(["curl", "-fsSL", "-o", str(pkg_path), _DEVKITPRO_PKG_URL], check=False)

    if not r.dry_run and not pkg_path.exists():
        r.error("Failed to download devkitPro pacman installer.")
        r.report.add("devkitPro pacman", Status.FAILED, "download failed")
        return

    r.info("Running devkitPro pacman installer (needs sudo)…")
    r.run(["sudo", "installer", "-pkg", str(pkg_path), "-target", "/"], check=False)
    r.report.add("devkitPro pacman", Status.DRY_RUN if r.dry_run else Status.INSTALLED)

    if not r.dry_run:
        pkg_path.unlink(missing_ok=True)
        tmp_dir.rmdir()


def _ensure_devkitpro_shellenv(r: Runner) -> None:
    zshrc = Path.home() / ".zshrc"
    block = (
        '\n# devkitPro\n'
        'export DEVKITPRO=/opt/devkitpro\n'
        'export DEVKITARM=$DEVKITPRO/devkitARM\n'
        'export DEVKITPPC=$DEVKITPRO/devkitPPC\n'
        'export PATH="$DEVKITPRO/tools/bin:$DEVKITARM/bin:$PATH"\n'
    )
    _append_once(r, zshrc, "DEVKITPRO=/opt/devkitpro", block, "devkitPro environment")
    os.environ.setdefault("DEVKITPRO", "/opt/devkitpro")
    os.environ.setdefault("DEVKITARM", "/opt/devkitpro/devkitARM")


# ---------------------------------------------------------------------------
# agbcc — the C compiler used by pokeemerald/pokefirered (non-modern builds)
# ---------------------------------------------------------------------------
def _setup_agbcc(r: Runner, romhacks_dir: Path, notes: list[str]) -> None:
    # agbcc is built per-decomp-project; we document the canonical steps rather
    # than clone any repos here (the user manages their own decomp checkouts).
    notes.append(
        "agbcc: build once and install into each decomp project:\n"
        f"    cd {romhacks_dir}\n"
        "    git clone https://github.com/pret/agbcc.git\n"
        "    cd agbcc && ./build.sh\n"
        "    ./install.sh /path/to/pokeemerald\n"
        "  (Modern builds with `make modern` use devkitARM instead and skip agbcc.)"
    )
    r.report.add("agbcc", Status.SKIPPED, "documented build steps (per-project)")


# ---------------------------------------------------------------------------
# porymap — map editor for pokeemerald/firered/ruby
# ---------------------------------------------------------------------------
def _install_porymap(r: Runner, notes: list[str]) -> None:
    status = brew.ensure_cask(r, "porymap", label="Porymap")
    if status == Status.FAILED:
        notes.append(
            "Porymap: no cask available — download the macOS build from "
            "https://github.com/huderlem/porymap/releases (or build with Qt: "
            "`brew install qt` then `qmake && make`)."
        )


# ---------------------------------------------------------------------------
# poryscript — scripting language compiler (release binary)
# ---------------------------------------------------------------------------
def _install_poryscript(r: Runner, notes: list[str]) -> None:
    if command_exists("poryscript"):
        r.ok("poryscript already installed")
        r.report.add("poryscript", Status.SKIPPED)
        return
    notes.append(
        "poryscript: download the macOS arm64 archive from "
        "https://github.com/huderlem/poryscript/releases, then move the `poryscript` "
        "binary to /usr/local/bin and `chmod +x` it."
    )
    r.report.add("poryscript", Status.SKIPPED, "manual release download (see notes)")


# ---------------------------------------------------------------------------
# aseprite — pixel art (paid on stores; cask installs trial/compiled build)
# ---------------------------------------------------------------------------
def _install_aseprite(r: Runner, notes: list[str]) -> None:
    status = brew.ensure_cask(r, "aseprite", label="Aseprite")
    if status == Status.FAILED:
        notes.append(
            "Aseprite: the cask requires a Steam/itch.io purchase or a source build. "
            "GIMP (installed) is a free alternative for tile/sprite work."
        )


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
