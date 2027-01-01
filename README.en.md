# SkillFlow 2.2.0 English Guide

[中文](README.zh-CN.md) | [Back to bilingual home](README.md)

SkillFlow builds portable AI skill workflows. Version 2.2.0 keeps the visual editor and adds **SkillFlow-Auto**: Rust cleans external business data and validates packages, while Python assembles Prompts, runs batches, and watches directories.

## Visual editor

Import a complete Skill ZIP, connect nodes and decision branches, then export a **standalone workflow ZIP**. The exported package keeps the required scripts, templates, and reference files, and does not depend on local links or the original conversation.

### How to use it

- **Web / local HTML**: Open the editor and try the sample workflow, or import your own complete Skill ZIP. Web mode does not need the Rust service. Export a ZIP before closing the page; import that ZIP later to restore the canvas. The editor does not execute imported scripts.
- **Windows desktop**: Unzip the Release asset and run `SkillFlow.exe`. The editor is served on the local loopback interface and saves automatically. Quit the old build and back up existing data before upgrading. The binary is unsigned; if the environment blocks it, use the bundled HTML editor.
- **Hand-off to another AI**: If the target AI can read attachments, give it the complete ZIP and start from the top-level `SKILL.md`. If it can only chat, use `PROMPT.txt`. When the original Skill requires JSON, CSV, or a fixed template only, the final output must not add extra commentary. If a required attachment, calculation, or external action is unavailable, the target AI must report the unfinished work instead of substituting an explanation for the deliverable.
- **Restore older workflows**: Complete 2.0-series ZIPs can be imported and exported again. If an older export kept only `SKILL.md`, re-import the source Skill ZIP. Missing scripts and attachments cannot be reconstructed from `SKILL.md` alone.

### Recovering local desktop data

The desktop build checks its local data at startup. If `data.json` is missing or corrupt and the backup `data.bak` is valid, it restores the backup and shows a notice in the editor. The corrupt original is kept as `data.corrupt-*.json`. If both files are unreadable, the program reports the failure and leaves them in place; copy the whole data directory before attempting a manual recovery.

The static entry is `docs/index.html`, and it must stay identical to `ui.html`.

## SkillFlow-Auto

SkillFlow-Auto is the dual-form program built on this repository: a **CLI** and **single-file Windows / Ubuntu desktop apps**. It assembles Prompts only and does not bind to an external LLM API.

### Rust layer

- `src/data_cleaner.rs`: Pure-Rust cleaners for external business data, with no new crate dependencies.
  - **CSV**: RFC 4180 parsing, deduplication, malformed-row detection, optional PII redaction.
  - **Logs `.log`**: Strip ANSI escapes, filter by `DEBUG` / `INFO` / `WARN` / `ERROR`, and collapse consecutive duplicate lines.
  - **Documents `.md` / `.txt`**: Strip HTML tags, deduplicate paragraphs, and chunk by character count.
- `src/data_engine.rs`: SHA-256 integrity checks, `manifest.json` boundary checks, and `workflow.json` DAG / branch validation.
- **Dual bridge**:
  1. Native PyO3 + maturin extension (`rust_pyext/`, producing `.pyd` / `.so`), loaded first when available.
  2. Subprocess CLI + JSON IPC (`src/bin/skillflow-engine.rs` → `skillflow-engine`).
- If Rust is not compiled yet, Python uses a schema-identical fallback. Pass `--require-rust` to fail when no Rust backend is available.

### Python layer

- Supports single-file `run`, directory `batch`, and directory `watch`.
- Controlled execution of package `scripts/`: files are checked against the `manifest.json` SHA-256 first, then `scripts/run.py` and activated module `scripts/*.py` run in a timed subprocess.
- Cleaned data and script output are written into the final `.prompt.md`.
- `desktop_app.py` provides a zero-dependency desktop UI that can launch the original SkillFlow visual editor and operate batch / watch jobs.
- Branch steps can be resolved with `--choose STEP=LABEL`, or with keyword / regex rules from `--rules`.

Supported input extensions: `.csv`, `.tsv`, `.log`, `.txt`, `.md`, `.json`.

## Install and package

If Rust / Python / maturin / PyInstaller are missing, run the bootstrap scripts. With the auto-install flag, they call `winget` / `apt-get` / `rustup` / `pip`.

### Windows x64

```powershell
# Check the environment and build the Rust CLI, PyO3 extension, and single-file EXEs
powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe

# If Python or Rust is missing, bootstrap them with winget
powershell -ExecutionPolicy Bypass -File scripts\bootstrap_windows.ps1 -Bridge both -BundleExe -AutoInstall
```

After packaging, `dist\` contains:

- `skillflow-auto.exe`: single-file CLI
- `SkillFlow-Auto-Desktop.exe`: single-file Windows desktop app

### Ubuntu / Linux x64

```bash
bash scripts/bootstrap_ubuntu.sh --bridge both --bundle-exe --auto-install
```

You can also install the Python package directly:

```bash
python -m pip install -e python_automation
```

To build the native extension:

```bash
python -m pip install maturin
maturin develop --release -m rust_pyext/Cargo.toml
```

## Common CLI commands

```bash
# Environment diagnosis
skillflow-auto env-check

# Launch the desktop UI
skillflow-auto desktop

# Validate a workflow package
skillflow-auto validate examples/meeting-actions.zip

# Clean an external CSV / log / document
skillflow-auto clean ./data/orders.csv --redact-pii
skillflow-auto --bridge pyo3 clean ./data/app.log --min-level WARN

# Single file: clean -> verify and run package scripts/ -> assemble Prompt
skillflow-auto run examples/meeting-actions.zip --input-file ./data/notes.md --output-dir ./out

# Batch-process a directory
skillflow-auto batch examples/strict-json.zip --input-dir ./inbox --output-dir ./outbox --redact-pii --min-level WARN

# Watch a directory and write .prompt.md when new files arrive
skillflow-auto watch examples/meeting-actions.zip --input-dir ./inbox --output-dir ./outbox --interval 2
```

Inspect local editor data:

```bash
skillflow-auto inspect-db ./data.json
```

## Source and checks

| Path | Contents |
| --- | --- |
| `ui.html` | Shared editor UI |
| `src/` | Local Rust service, cleaning, and validation |
| `src/bin/skillflow-engine.rs` | JSON IPC engine used by Python |
| `python_automation/` | SkillFlow-Auto Python package |
| `rust_pyext/` | Native PyO3 extension |
| `scripts/` | Bootstrap, build, and packaging |
| `tests/test_automation.py` | Python automation tests |
| `docs/index.html` | GitHub Pages entry, identical to `ui.html` |
| `examples/` | Importable standalone examples |
| `THIRD_PARTY_NOTICES.md` | Third-party license index |
| `PUBLISHING.md` | Publishing checklist |
| `CHANGELOG.md` | Changelog |

The editor crate is verified with Rust 1.100.1:

```text
cargo build --release --locked
cargo test --locked
```

Python automation tests:

```text
python -m pip install -e python_automation
python -m unittest discover -s tests -v
```

A matching Rust linker toolchain is required for local Windows builds. CI builds Rust, runs the Python tests, and checks static files. It does not publish Pages, create Releases, or push files.

The editor crate version remains `2.1.0`. The SkillFlow-Auto Python package and PyO3 extension are version `2.2.0`.

## License and release status

This project is licensed under [MIT](LICENSE). Copyright (c) 2026 ban gg.  
Third-party licenses remain separate; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Desktop startup and the basic workflow were verified on Windows 10 LTSC x64 with an isolated data directory. Not every Windows version has been tested. The executables are not publicly trusted-signed, so Windows downloads remain pre-releases.  
Do not commit real workflow data, attachments, secrets, or local caches to the public repository.
