"""Scaffold the ~/dev workspace with domain folders and starter READMEs."""

from __future__ import annotations

from pathlib import Path

from lib.runner import Runner, Status


_READMES = {
    "azure": (
        "# Azure Workspace\n\n"
        "Local-to-Azure application development.\n\n"
        "## Quick start\n"
        "- `az login` — sign in to Azure\n"
        "- `azd init` — scaffold a new app + infra\n"
        "- `azd up` — provision and deploy\n"
        "- `func start` — run Azure Functions locally\n"
        "- `swa start` — run Static Web Apps locally\n"
        "- `azurite` — local storage emulator (blob/queue/table)\n"
    ),
    "agents": (
        "# Agents Workspace\n\n"
        "Agentic / GenAI development. A uv-managed virtualenv lives in `.venv`.\n\n"
        "## Quick start\n"
        "- `source .venv/bin/activate`\n"
        "- `python -c \"import openai, anthropic, langchain\"`\n"
        "- `ollama list` — local models\n"
        "- `jupyter lab` — notebooks\n\n"
        "Installed SDKs are listed in `requirements.txt`.\n"
    ),
    "romhacks": (
        "# ROM Hacking Workspace\n\n"
        "Pokemon ROM hacking / decomp projects.\n\n"
        "## Quick start\n"
        "- Clone a decomp, e.g. `git clone https://github.com/pret/pokeemerald.git`\n"
        "- Build agbcc (see bootstrap report) and `./install.sh ./pokeemerald`\n"
        "- `make` (agbcc) or `make modern` (devkitARM)\n"
        "- Edit maps with Porymap, scripts with Poryscript\n"
        "- Test in mGBA (GBA) or DeSmuME (NDS)\n"
    ),
}


def create(r: Runner, cfg: dict, dev_dir: Path) -> dict[str, Path]:
    """Create ~/dev/{azure,agents,romhacks}. Returns the mapping of created dirs."""
    r.header("Workspace Scaffold")

    dirs = {name: dev_dir / name for name in ("azure", "agents", "romhacks")}

    if cfg.get("create_dev_dirs", True):
        for name, path in dirs.items():
            if path.exists():
                r.ok(f"{path} already exists")
            elif r.dry_run:
                r.info(f"[dry-run] would create {path}")
            else:
                path.mkdir(parents=True, exist_ok=True)
                r.ok(f"Created {path}")
        r.report.add("Workspace dirs", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                     str(dev_dir))

    if cfg.get("starter_readmes", True):
        for name, path in dirs.items():
            readme = path / "README.md"
            key = "agents" if name == "agents" else ("azure" if name == "azure" else "romhacks")
            content = _READMES[key]
            if readme.exists():
                r.ok(f"{readme} already exists")
            elif r.dry_run:
                r.info(f"[dry-run] would write {readme}")
            else:
                path.mkdir(parents=True, exist_ok=True)
                readme.write_text(content, encoding="utf-8")
                r.ok(f"Wrote {readme}")

    return dirs
