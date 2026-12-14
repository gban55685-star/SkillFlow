# SkillFlow 2.1.0

[简体中文](README.md)

SkillFlow is a browser-based editor for packaging AI skills so they can be handed off to another assistant. Import the original skill ZIP, connect steps and decision branches, and export a standalone workflow ZIP with the scripts, templates, and reference files it needs. The exported package does not depend on this chat or on paths on your computer.

## Try it without installing anything

1. Download `SkillFlow-v2.1.0-windows-x64.zip` and `SHA256SUMS.txt` from the [v2.1.0 release](https://github.com/gban55685-star/SkillFlow/releases/tag/v2.1.0). Compare the ZIP's SHA-256 hash with the release checksum before opening it.
2. Extract the ZIP and open the included offline HTML editor in your browser. You do not need to run the Windows executable or start the Rust service.
3. Load the sample workflow (**试用示例工作流** in the editor), connect or edit a step, and export it as a workflow ZIP.
4. Reopen the editor and import your exported ZIP to check that you can continue where you left off. Export before closing the browser if you want to keep your changes.

You can also import your own complete skill ZIP. The editor does not automatically run imported scripts.

## Hand the workflow to another assistant

| The receiving assistant can… | Start with… |
| --- | --- |
| Read file attachments | Give it the full ZIP and point it to the top-level `SKILL.md`. Keep the bundled files with the workflow. |
| Only read chat text | Use the included `PROMPT.txt`. This is a text fallback for the instructions; it does not transfer files or provide missing tools. |

Keep the skill's original output format. For example, if it requires JSON, CSV, or a fixed template, don't add prose to that output. If an attachment, calculation, or external action is needed and the receiving assistant cannot do it, have it report the incomplete step instead of claiming to have finished.

Complete workflow ZIPs from the 2.0 series can be reopened and exported again. If you only kept a `SKILL.md` from an older version, reimport the original skill ZIP. Missing resources cannot be recovered from the Markdown alone.

## Windows desktop preview

After verifying and extracting the [release archive](https://github.com/gban55685-star/SkillFlow/releases/tag/v2.1.0), you can run `SkillFlow.exe` on Windows x64. The desktop editor is served by a loopback-only Rust service and saves changes automatically. Quit the previous version and back up your data before upgrading.

Version 2.1.0 is an **unsigned preview**. Desktop startup and basic workflow operations were tested on Windows 10 LTSC x64, not on every Windows release. Use the offline HTML if you prefer not to run the executable. For a PowerShell checksum, run:

```powershell
Get-FileHash -Algorithm SHA256 .\SkillFlow-v2.1.0-windows-x64.zip
```

Compare the reported hash with the value for that file in `SHA256SUMS.txt`.

### Recovering local desktop data

In builds that include the recovery fix, SkillFlow checks its local data
when it starts. If the primary file is missing or invalid and the backup is
valid, it restores the backup and shows a notice. An invalid primary file is
kept as a separate `data.corrupt-*.json` file before replacement.

If both files are unreadable, SkillFlow reports the problem and leaves the
files in place. Copy the data directory before trying any manual recovery.
An existing release binary does not gain this behavior when the
documentation changes; use a build that contains the fix.

## Build and test from source

The desktop build uses Rust. The documented build and test run used Rust 1.100.1. On Windows, install the matching linker toolchain for your Rust target.

```sh
cargo build --release --locked
cargo test --locked
```

| Path | Purpose |
| --- | --- |
| [`ui.html`](ui.html) | Shared editor for the browser and desktop builds |
| [`src/`](src/) | Rust loopback service |
| [`docs/index.html`](docs/index.html) | Static site entry point; keep it identical to `ui.html` |
| [`examples/`](examples/) | Sample workflows you can import |
| [`PUBLISHING.md`](PUBLISHING.md) | Repository and release checklist (Chinese) |

The repository contains a static editor suitable for GitHub Pages. The static editor does not call the desktop service. The CI workflow checks build and static-file consistency; it does not itself deploy Pages or publish releases.

## License and safe sharing

SkillFlow is [MIT-licensed](LICENSE), copyright © 2026 ban gg. Bundled third-party components retain their original terms; see [Third-party notices](THIRD_PARTY_NOTICES.md).

Review the contents of any ZIP before sharing it. Don't publish private workflows, attachments, credentials, or local caches.
