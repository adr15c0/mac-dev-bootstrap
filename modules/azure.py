"""Azure toolchain: CLI, azd, Bicep, Terraform, Functions, SWA, Storage, Cosmos."""

from __future__ import annotations

from lib import brew
from lib.runner import Runner, Status, command_exists


def install(r: Runner, cfg: dict, notes: list[str]) -> None:
    r.header("Azure")

    if cfg.get("azure_cli", True):
        brew.ensure_formula(r, "azure-cli", label="Azure CLI (az)")
    if cfg.get("azure_developer_cli", True):
        brew.ensure_formula(r, "azd", label="Azure Developer CLI (azd)")
    if cfg.get("bicep", True):
        _install_bicep(r)
    if cfg.get("terraform", True):
        _install_terraform(r)
    if cfg.get("functions_core_tools", True):
        _install_functions_tools(r)
    if cfg.get("static_web_apps_cli", True):
        _install_swa_cli(r)
    if cfg.get("storage_explorer", True):
        brew.ensure_cask(r, "microsoft-azure-storage-explorer", label="Azure Storage Explorer")
    if cfg.get("azurite", True):
        _install_azurite(r)
    if cfg.get("cosmos_emulator", True):
        _setup_cosmos_emulator(r, notes)


def _install_bicep(r: Runner) -> None:
    if not command_exists("az") and not r.dry_run:
        r.warn("az not available; skipping Bicep (install azure-cli first)")
        r.report.add("Bicep", Status.SKIPPED, "requires az")
        return
    r.info("Installing/upgrading Bicep via az…")
    r.run(["az", "bicep", "install"], check=False)
    r.report.add("Bicep", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _install_terraform(r: Runner) -> None:
    # HashiCorp's official tap provides the maintained terraform formula.
    brew.tap(r, "hashicorp/tap")
    brew.ensure_formula(r, "hashicorp/tap/terraform", label="Terraform")


def _install_functions_tools(r: Runner) -> None:
    brew.tap(r, "azure/functions")
    brew.ensure_formula(r, "azure-functions-core-tools@4", label="Azure Functions Core Tools v4")


def _install_swa_cli(r: Runner) -> None:
    if not command_exists("npm") and not r.dry_run:
        r.warn("npm not available yet; skipping SWA CLI (Node installs earlier in the run)")
        r.report.add("Static Web Apps CLI", Status.SKIPPED, "requires npm")
        return
    r.info("Installing Azure Static Web Apps CLI (npm global)…")
    r.run("npm install -g @azure/static-web-apps-cli", shell=True, check=False)
    r.report.add("Static Web Apps CLI", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _install_azurite(r: Runner) -> None:
    if not command_exists("npm") and not r.dry_run:
        r.warn("npm not available yet; skipping Azurite")
        r.report.add("Azurite", Status.SKIPPED, "requires npm")
        return
    r.info("Installing Azurite storage emulator (npm global)…")
    r.run("npm install -g azurite", shell=True, check=False)
    r.report.add("Azurite", Status.DRY_RUN if r.dry_run else Status.INSTALLED)


def _setup_cosmos_emulator(r: Runner, notes: list[str]) -> None:
    """Pull the Linux-based Cosmos DB emulator image. Requires Docker (started later)."""
    image = "mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:vnext-preview"
    if not command_exists("docker") and not r.dry_run:
        r.warn("Docker not available yet; will note Cosmos emulator pull for later.")
        notes.append(
            "Cosmos DB emulator: after Docker Desktop is running, pull & start with:\n"
            f"    docker pull {image}\n"
            "    docker run --detach --name cosmos-emulator --publish 8081:8081 "
            "--publish 1234:1234 " + image + "\n"
            "  Then import the cert and use endpoint https://localhost:8081 "
            "(well-known emulator key in the docs)."
        )
        r.report.add("Cosmos DB emulator", Status.SKIPPED, "Docker not ready; see report notes")
        return
    r.info("Pulling Cosmos DB Linux emulator image…")
    r.run(["docker", "pull", image], check=False)
    notes.append(
        "Cosmos DB emulator: start with\n"
        f"    docker run --detach --name cosmos-emulator --publish 8081:8081 "
        "--publish 1234:1234 " + image + "\n"
        "  Data Explorer: https://localhost:8081/_explorer/index.html"
    )
    r.report.add("Cosmos DB emulator", Status.DRY_RUN if r.dry_run else Status.INSTALLED,
                 "Image pulled; see report for run command.")
