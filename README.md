# mac-dev-bootstrap

One command to turn a brand-new Apple Silicon MacBook Pro (M-series) into a fully
loaded development machine across three domains:

1. **Local app development → Azure** (CLI, azd, Bicep, Terraform, Functions, Cosmos emulator)
2. **Agentic / GenAI development** (AI SDK virtualenv, Ollama + local models, pgvector)
3. **Pokemon ROM hacking** (devkitPro, emulators, graphics & hex tools)

The script is **idempotent** (safe to re-run), **config-driven** (toggle anything in
`config.toml`), and supports a full **`--dry-run`** preview. It uses only the Python
standard library and runs on the stock macOS `python3` (3.9+) **before Homebrew
exists** — no Python upgrade or `pip install` is needed to get started.

---

## Quick start

```bash
# 1. Clone the repo
git clone https://github.com/<your-user>/mac-dev-bootstrap.git
cd mac-dev-bootstrap

# 2. Preview everything first (recommended — makes no changes)
python3 bootstrap.py --dry-run --all

# 3. Run it
python3 bootstrap.py --all
```

> **Runs on the stock macOS `python3` (3.9+)** — no upgrade needed. On Python 3.11+
> the standard-library `tomllib` is used; on older versions a small built-in TOML
> reader parses `config.toml`. If `python3` is missing entirely, install the Xcode
> Command Line Tools first: `xcode-select --install`.

---

## Usage

```bash
python3 bootstrap.py                       # interactive menu — pick domains
python3 bootstrap.py --all                 # run every enabled component
python3 bootstrap.py --dry-run --all       # preview, no changes
python3 bootstrap.py --only azure containers
python3 bootstrap.py --config ./config.toml
python3 bootstrap.py --no-color
```

| Flag | Description |
| --- | --- |
| `--all` | Run all domains non-interactively. |
| `--only DOMAIN [DOMAIN ...]` | Run only named domains (`foundation` is always included). |
| `--dry-run` | Log every action without executing it. |
| `--config PATH` | Use a different config file (default: `./config.toml`). |
| `--no-color` | Disable ANSI colors. |

Domains: `foundation`, `languages`, `azure`, `containers`, `agentic`, `romhacking`, `scaffold`.

---

## What gets installed

### Foundation
Homebrew, Oh My Zsh + autosuggestions/syntax-highlighting, Meslo Nerd Font, Xcode
Command Line Tools, VS Code + Copilot extensions, GitHub CLI, git global config,
an `ed25519` SSH key, and GPG commit signing.

### Languages
Python (pyenv + uv), Node (nvm + LTS), Java (Temurin), .NET SDK, and a C/C++
toolchain (LLVM, GNU make/coreutils/gcc) for ROM decomp builds.

### Azure
`az` CLI, `azd`, Bicep, Terraform, Azure Functions Core Tools v4, Static Web Apps
CLI, Azurite, Storage Explorer, and the Linux Cosmos DB emulator (Docker image).

### Containers & data
Docker Desktop, `kubectl`, Helm, k9s, PostgreSQL 16 (as a service), Redis (as a service).

### Agentic
A uv-managed virtualenv at `~/dev/agents/.venv` with OpenAI, Anthropic,
LangChain/LangGraph, Semantic Kernel, AutoGen, Pydantic-AI, the Azure AI SDKs,
the MCP SDK, and Jupyter. Plus Ollama with `qwen2.5-coder:7b` and `llama3.2:3b`,
and `pgvector`.

### ROM hacking
devkitPro (gba-dev + nds-dev), mGBA, DeSmuME, Porymap, Poryscript, GIMP, Aseprite,
and Hex Fiend. agbcc and Windows-only tools are **documented** (see the run report).

### Scaffold
Creates `~/dev/{azure,agents,romhacks}` with starter READMEs.

---

## Configuration

Everything is toggled in [`config.toml`](config.toml). Set any component to `false`
to skip it, or change runtime versions:

```toml
[runtime_versions]
python = "3.13"
node = "lts"
java = "21"
dotnet = "9"

[agentic.ollama_models]
pull = ["qwen2.5-coder:7b", "llama3.2:3b"]
```

---

## After the run

The script prints a summary table and a list of manual follow-up steps. The standard ones:

1. Restart your terminal (or `source ~/.zprofile ~/.zshrc`) to pick up PATH changes.
2. `gh auth login` — authenticate the GitHub CLI.
3. `az login` — authenticate Azure.
4. Launch **Docker Desktop** once to start the daemon.
5. In VS Code, run *Shell Command: Install 'code' command in PATH*, then re-run the
   script to add Copilot extensions if they were skipped.

A full log is written to `~/dev/bootstrap-<timestamp>.log`.

### Notes on a few components

- **Cosmos DB emulator** runs as a Docker Linux container. The run report prints the
  exact `docker run` command and Data Explorer URL. Start Docker Desktop first.
- **agbcc** is built per decomp project; the report includes the `git clone` + `build.sh`
  + `install.sh` steps. Modern builds (`make modern`) use devkitARM instead.
- **Hex Maniac Advance / Tilemap Studio** are Windows-only. Hex Fiend is installed as
  the native hex editor; for HMA use Wine/CrossOver or a Parallels Windows VM.
- **Aseprite** may require a Steam/itch.io purchase or source build; GIMP is the free
  alternative.

---

## Project layout

```
mac-dev-bootstrap/
├── bootstrap.py          # entry point: args, interactive menu, orchestration
├── config.toml           # all component toggles + runtime versions
├── lib/
│   ├── runner.py         # command execution, logging, reporting (stdlib only)
│   └── brew.py           # Homebrew detection + idempotent install wrappers
└── modules/
    ├── foundation.py     # Homebrew, shell, fonts, editors, git/SSH/GPG
    ├── languages.py      # Python, Node, Java, .NET, C/C++
    ├── azure.py          # Azure CLI/azd/Bicep/Terraform/Functions/Cosmos
    ├── containers.py     # Docker, kubectl, Helm, k9s, Postgres, Redis
    ├── agentic.py        # AI SDK venv, Ollama, pgvector
    ├── romhacking.py     # devkitPro, emulators, graphics & hex tools
    └── scaffold.py       # ~/dev workspace folders + READMEs
```

---

## Safety

- **Idempotent**: every installer checks for existing state and skips if present.
- **Dry-run**: `--dry-run` logs intended actions without touching your system.
- A few steps need `sudo` (devkitPro pacman groups) or GUI prompts (Xcode CLT,
  Docker first launch) — these are called out in the output.
