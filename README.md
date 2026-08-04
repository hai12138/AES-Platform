# AES Lab 1.0.0-rc.4

AES Lab is a local, open-source Agent Engineering Standard Laboratory. It
helps you define, validate, evaluate and continuously improve agent
engineering projects against a standards library that is derived from the
`ai-agent-book` knowledge base — with every rule, skill and validation result
kept traceable to its source.

This README answers what AES Lab is, what it does, which platforms it
supports, which file to download, how the installer and portable builds
differ, whether Python/Node/Docker are required, how to start and audit, how
to connect a Coding Agent, current limitations, and how to back up and
uninstall.

## Features

* Audit an agent project against the AES standards library and produce
  actionable gap reports.
* Evaluate agent behavior with deterministic runtime evaluations and semantic
  review.
* Plan and apply controlled, staged project migrations (including worktree
  isolation).
* Install Canonical Skills and an MCP server into Coding Agent hosts such as
  Cursor, Claude Code and Codex.
* Run a local Web UI and a CLI (`aes` / `aes-lab`) that never require network
  access for core functionality.

## Supported platforms

* Windows 10 (x86_64) and Windows 11 (x86_64), user-level install without
  administrator rights.
* Linux and macOS builds are not part of this 1.0.0 release.

## Which file should I download?

Two artifacts are published for Windows x86_64:

| File | Use |
| --- | --- |
| `AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe` | Installer (RC4 E1): per-user install with a custom data directory, Start Menu/desktop shortcuts, repair, upgrade and uninstall. |
| `AES-Lab-1.0.0-rc.4-E1-win-x64-portable.zip` | Portable (RC4 E1): unzip and run, no installation, no registry entries, data stays inside the portable folder. |

Verify the SHA-256 checksums published next to the download before first run.

## Do I need Python, Node.js, uv or Docker?

No. The standalone packages bundle the Python runtime, every runtime
dependency, the compiled web assets and the SQLite components. A clean Windows
machine needs no Python, Node.js, uv, Docker or Git installation.

## First start

1. Run the installer (or unzip the portable archive).
2. Double-click **AES Lab** (Installer shortcut) or `aes-lab-launcher.exe`
   (portable folder). The launcher starts the backend, waits for the health
   check, opens your default browser and keeps running. Alternatively run
   `aes ui start` from a terminal.
3. Open http://127.0.0.1:8766 in your browser.
4. Complete the first-run Setup screen (Session Bootstrap), then the Setup
   page to initialize the local database.

Startup logs live in `data\logs` (`launcher.log` and `backend.log`); failures
surface as an error dialog instead of a silent exit.

See [First Run](docs/getting-started/first-run.md) for details.

## Your first audit

From the Dashboard, create a project or point AES Lab at an existing agent
project, then run an audit:

```text
aes audit <project-path>
```

The audit report lists findings per standard rule with traceability back to
the knowledge source. See [Quick Start](docs/getting-started/quick-start.md)
and [Project Audit](docs/user-guide/project-audit.md).

## Connecting a Coding Agent host

Host integration is opt-in. Detect the host, review the plan, approve, then
install the Canonical Skills and MCP server:

```text
aes tools detect
aes tools capabilities <host>
aes tools integrate <host> --dry-run
aes tools approve <plan-id> --reason "approved by user"
aes tools integrate <host>
aes tools verify <host>
```

See [MCP and Coding Agents](docs/user-guide/mcp-and-coding-agents.md).

## Current limitations

* Windows binaries are not Authenticode-signed; SmartScreen or
  unknown-publisher prompts may appear.
* Clean Windows 11 validation was not executed for this release. The Windows
  Installer and Portable have been verified in a local isolated environment
  and against the publicly downloaded artifacts, but have not been accepted on
  a clean, independent Windows 11 machine without Python/Node/uv/Docker
  installed. Windows support status is **Limited Support**.
* Coding Agent hosts are currently verified at fixture level
  (`FIXTURE_VERIFIED_ONLY`); model-backed host validation is documented per
  host in [docs/integrations](docs/integrations/).
* The `v1.0.0` release tag has not been created yet; the current artifacts are
  Release Candidate 4 (`v1.0.0-rc.4`) for public download verification.

## Backup and uninstall

Create a backup, verify it, and restore it when needed:

```text
aes backup create
aes backup list
aes backup verify <backup-id>
aes backup restore <backup-id> --approved
```

Uninstalling keeps your data directory by default:

```text
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved
```

See [Backup and Restore](docs/operations/backup-and-restore.md) and
[Uninstall](docs/operations/uninstall.md).

## More documentation

* [Getting started](docs/getting-started/installation.md)
* [User guide](docs/user-guide/project-audit.md)
* [Integrations](docs/integrations/cursor.md)
* [Operations](docs/operations/backup-and-restore.md)
* [Troubleshooting](docs/troubleshooting/startup.md)
