"""Containers & local data: Docker Desktop, kubectl/helm/k9s, PostgreSQL, Redis."""

from __future__ import annotations

from lib import brew
from lib.runner import Runner, Status


# Pinned PostgreSQL major used for the service + pgvector.
POSTGRES_FORMULA = "postgresql@16"


def install(r: Runner, cfg: dict, notes: list[str]) -> None:
    r.header("Containers & Local Data")

    if cfg.get("docker_desktop", True):
        brew.ensure_cask(r, "docker", label="Docker Desktop")
        notes.append("Docker Desktop: launch it once from /Applications to finish setup "
                     "and start the daemon before using docker/kubectl locally.")
    if cfg.get("kubectl", True):
        brew.ensure_formula(r, "kubectl", label="kubectl")
    if cfg.get("helm", True):
        brew.ensure_formula(r, "helm", label="Helm")
    if cfg.get("k9s", True):
        brew.ensure_formula(r, "k9s", label="k9s")
    if cfg.get("postgresql", True):
        _install_postgres(r)
    if cfg.get("redis", True):
        _install_redis(r)


def _install_postgres(r: Runner) -> None:
    status = brew.ensure_formula(r, POSTGRES_FORMULA, label="PostgreSQL 16")
    if status != Status.FAILED:
        r.info("Starting PostgreSQL service…")
        brew.start_service(r, POSTGRES_FORMULA)


def _install_redis(r: Runner) -> None:
    status = brew.ensure_formula(r, "redis", label="Redis")
    if status != Status.FAILED:
        r.info("Starting Redis service…")
        brew.start_service(r, "redis")
