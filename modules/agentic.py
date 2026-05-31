"""Agentic development: a uv-managed venv of AI SDKs, Ollama + models, pgvector."""

from __future__ import annotations

from pathlib import Path

from lib import brew
from lib.runner import Runner, Status, command_exists


# Map config flags -> PyPI packages installed into the agents venv.
_PACKAGE_MAP: dict[str, list[str]] = {
    "openai_sdk": ["openai"],
    "anthropic_sdk": ["anthropic"],
    "langchain": ["langchain", "langgraph", "langchain-openai", "langchain-anthropic"],
    "semantic_kernel": ["semantic-kernel"],
    "autogen": ["autogen-agentchat", "autogen-ext[openai]"],
    "pydantic_ai": ["pydantic-ai"],
    "azure_ai_sdks": ["azure-ai-projects", "azure-ai-inference", "azure-identity"],
    "mcp_sdk": ["mcp"],
    "jupyter": ["jupyterlab", "notebook", "ipykernel"],
}


def install(r: Runner, cfg: dict, agents_dir: Path, notes: list[str]) -> None:
    r.header("Agentic Development")

    packages = _collect_packages(cfg)
    if cfg.get("create_venv", True) and packages:
        _setup_venv(r, agents_dir, packages)

    if cfg.get("ollama", True):
        _install_ollama(r, cfg, notes)

    if cfg.get("pgvector", True):
        _install_pgvector(r, notes)


def _collect_packages(cfg: dict) -> list[str]:
    packages: list[str] = []
    for flag, pkgs in _PACKAGE_MAP.items():
        if cfg.get(flag, False):
            packages.extend(pkgs)
    return packages


def _setup_venv(r: Runner, agents_dir: Path, packages: list[str]) -> None:
    if not command_exists("uv") and not r.dry_run:
        r.warn("uv not available; skipping agent venv (install languages.python first)")
        r.report.add("Agent venv", Status.SKIPPED, "requires uv")
        return

    venv = agents_dir / ".venv"
    if not r.dry_run:
        agents_dir.mkdir(parents=True, exist_ok=True)

    r.info(f"Creating agent virtual environment at {venv}…")
    r.run(["uv", "venv", str(venv)], check=False)

    r.info(f"Installing {len(packages)} agent packages with uv…")
    r.run(["uv", "pip", "install", "--python", str(venv / "bin" / "python"), *packages],
          check=False)

    # Drop a requirements file so the environment is reproducible.
    if not r.dry_run:
        (agents_dir / "requirements.txt").write_text(
            "\n".join(sorted(packages)) + "\n", encoding="utf-8"
        )
    r.report.add("Agent venv + SDKs", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                 f"{len(packages)} packages in {venv}")


def _install_ollama(r: Runner, cfg: dict, notes: list[str]) -> None:
    brew.ensure_cask(r, "ollama", label="Ollama")
    models = cfg.get("ollama_models", {}).get("pull", [])
    if not models:
        return
    notes.append(
        "Ollama: make sure the app is running (open -a Ollama), then the script "
        "pulls models. You can manage them later with `ollama list` / `ollama pull`."
    )
    for model in models:
        r.info(f"Pulling Ollama model {model} (large download)…")
        r.run(["ollama", "pull", model], check=False)
    r.report.add("Ollama models", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                 ", ".join(models))


def _install_pgvector(r: Runner, notes: list[str]) -> None:
    status = brew.ensure_formula(r, "pgvector", label="pgvector")
    if status != Status.FAILED:
        notes.append(
            "pgvector: enable it inside your database with `CREATE EXTENSION vector;` "
            "(connect via `psql postgres`). Requires the postgresql@16 service running."
        )
