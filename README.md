<h1 align="center">project-forge</h1>

<p align="center">
  <strong>A tailored, justified and secure Claude Code setup for any project — with the right team of agents for its domain.</strong>
</p>

<p align="center">
  <strong>Language:</strong>
  <a href="README.md">English</a> |
  <a href="docs/fr/README.md">Français</a> |
  <a href="docs/es/README.md">Español</a> |
  <a href="docs/de/README.md">Deutsch</a> |
  <a href="docs/pt-BR/README.md">Português (Brasil)</a> |
  <a href="docs/zh-CN/README.md">简体中文</a> |
  <a href="docs/ja/README.md">日本語</a>
</p>

<p align="center">
  <a href="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml"><img src="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml/badge.svg" alt="Tests" /></a>
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="Latest release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Claude Code plugin" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## Table of contents

- [Why project-forge](#why-project-forge)
- [How it works](#how-it-works)
- [Features](#features)
- [Quick start](#quick-start)
- [What it generates in your project](#what-it-generates-in-your-project)
- [Repository layout](#repository-layout)
- [Roadmap](#roadmap)
- [Security](#security)
- [Contributing](#contributing)
- [License](#license)

## Why project-forge

Setting up Claude Code for a project means finding your way through hundreds of skills, hooks, rules, agents and MCP servers. project-forge does that work for you, for **any kind of project**: a web app, a Roblox game, a Minecraft mod, a Blender video, a reverse-engineering study…

1. **Analyzes** your repository (code, configuration files, git history) — or starts from an empty one.
2. **Interviews** you, only about what the analysis could not find.
3. **Researches** what already exists for your domain (with your consent): reference repositories, skills, MCP servers.
4. **Proposes a plan** where every item is justified by the analysis or by one of your answers, including a **team of specialized sub-agents** built from what your project must deliver.
5. **Reviews the plan** with an advisor agent that suggests improvements: a missing role, a better tool, tests, CI…
6. **Generates** the configuration once you approve it: `CLAUDE.md`, `.claude/settings.json`, rules, skills, agents, hooks.
7. **Adapts external skills** from catalogs **you** choose, after quarantine and security analysis — never copied as is.
8. **Learns** from your corrections through a protected lessons file.

Goal: a Claude as autonomous as possible, **without ever trading away security**, in a clean and maintainable repository. project-forge sets up the Claude Code skeleton of your project; it does not build the project itself.

## How it works

```
Analysis ─► Interview ─► Domain research ─► Plan + team ─► Advisor ─► Approval ─► Generation ─► Checks ─► External skills
            (you)        (optional, you)    (verified)     (you)      (you)                     (auto)    (you, per piece)
```

| Step | Who | What happens |
|---|---|---|
| Analysis | `analyst` (sonnet) + `explorer` (haiku) | Read-only inventory of the repository: stack, commands, structure. |
| Interview | main model | Only the missing questions; answers saved in `.claude/profile.md`. |
| Domain research | `researcher` (sonnet) | Web, GitHub metadata and the skills.sh index. Discovery only: nothing is downloaded. |
| Plan + team | main model + `forge_tool.py team` | Deliverables grid (tool → producer → verifier), roles, skills, rules, permissions. The team is checked mechanically. |
| Advisor | `advisor` (opus, read-only) | Up to 10 improvement ideas, each backed by a fact. Kept ideas change the plan or become **first missions**. |
| Generation | `generator` (sonnet) | Writes exactly what you approved. Existing files are never overwritten silently. |
| Checks | `forge_tool.py check` + `reviewer` (sonnet) | Mechanical checks, then a review until the verdict is **APPROVED**. |
| External skills | `scout`, `security` (opus), SkillSpector | Pinned commit, quarantine, scanning, rewrite for your project, your approval. |

Then type `/mission <task>`: the main Claude becomes the **project lead**, deploys the team and never produces anything itself.

## Features

### A team built for your project

- **Composed per project, never from a fixed template.** `init` lists what the project must deliver (code, data, 3D models, sounds, maps, docs…) and, for each deliverable, the tool, the role that produces it and the role that verifies it.
- **Checked rules**: right model per task (haiku for inventory, sonnet for production and judgment, opus for architecture and hostile content), minimal tools, no `Agent` or network for roles, restricted `Bash`, verifiers never write, at least one producer and one verifier.
- **Skills preloaded per role** (`conventions-projet`, `metier-<role>`, `outils-<tool>`), generated from your project or adapted from external pieces you pick.
- **A project lead** (`/mission`): plans, deploys, verifies against your definition of "done", at most three attempts per task.

### Deterministic security hooks

Five `PreToolUse` hooks, covered by automated tests on Linux, macOS and Windows:

| Hook | Blocks |
|---|---|
| `block-destructive` | Critical recursive deletes, `sudo`, `git push --force` or to `main`, `git reset --hard`, `git clean -f`, disk formatting, `curl … \| sh`… |
| `protect-secrets` | Any access to `.env*`, keys (`*.pem`, `id_rsa*`…) and credential files. |
| `confine-to-project` | Any write outside the project folder. |
| `model-router` | A plugin agent launched with another model than its own, or an unplanned delegation. |
| `fetch-allowlist` | Any web access by a plugin agent outside its allowlist; search queries that look like secrets. |

### External skills, never copied blindly

- Only from catalogs **you** choose; [ECC](https://github.com/affaan-m/ECC) (MIT) is proposed, pre-checked, for software projects, with a verified **starter kit**.
- Commit pinned by `git ls-remote`, SHA-256 fingerprints, quarantine, project-forge's own scanner plus [SkillSpector](https://github.com/NVIDIA/SkillSpector) (static and LLM passes), then the `security` agent (opus).
- Each piece — skill, agent, rule or working method — is **rewritten** for your project, reviewed, and recorded in `forge.lock.json` with its provenance.

### Memory and audit

- **`.claude/lessons.md`**: lessons from your corrections and observed failures only, written through a single gate (`forge_lessons.py`) with your approval.
- **`/project-forge:audit`**: re-reads the configuration, the lessons and the log of sensitive actions, then proposes fixes one at a time.

## Quick start

Requirements: a recent Claude Code, `git`, Python 3.8+, and `bash` (Linux, macOS, or Git Bash / WSL on Windows).

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

Then, inside the project to configure:

```text
/project-forge:init
```

Optional, for external skills: install [SkillSpector](https://github.com/NVIDIA/SkillSpector), for example `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`. Without it, everything else works and no external skill is added.

Validate the manifest and run the test suite:

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> Marketplace publication will come with the first public release.

## What it generates in your project

Only what the approved plan contains, each file with its source:

```
CLAUDE.md                 # commands, conventions, team, first missions
.claude/settings.json     # permissions by action level
.claude/rules/
.claude/skills/           # role skills, /mission
.claude/agents/           # one agent per role
.claude/hooks/            # optional copy of the security hooks
.claude/profile.md        # interview answers
.claude/lessons.md        # lessons learned
.claude/forge.lock.json   # what was installed: provenance + fingerprint
```

Check a configuration at any time:

```bash
python3 <plugin-path>/scripts/forge_tool.py check --project .
```

## Repository layout

```
project-forge/
├── .claude-plugin/plugin.json   # manifest
├── skills/                      # init, interview, generate, research, audit
├── agents/                      # analyst, explorer, generator, scout, researcher,
│                                # security, reviewer, advisor
├── hooks/                       # hooks.json, five hooks, lib/ (Python logic)
├── scripts/                     # forge_tool.py, forge_quarantine.py, forge_lessons.py
├── registry/allowlist.json      # allowed sources, proposed catalogs, starter kit
├── tests/                       # automated tests (run by GitHub Actions)
└── docs/                        # translated READMEs
```

Design documents — [VISION.md](VISION.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md) — are written in French.

## Roadmap

| Version | Content | Status |
|---|---|---|
| v0.1 | Security hooks, tests, CI | ✅ released |
| v0.2 | `init` and `interview`, `analyst` and `explorer`, `model-router` | ✅ released |
| v0.3 | `generator`: tailored skills, rules and agents | ✅ released |
| v0.4 | External skills: `research`, `scout`, `security`, SkillSpector, adaptation | ✅ released |
| v0.5 | Protected memory, sensitive-action log, `audit` | ✅ released |
| v0.6 | Project team: domain research, role skills, `/mission`, autonomy levels, ECC starter kit | ✅ released (0.6.0) |
| unreleased | Team composed per project, deliverables grid, advisor agent, skills.sh search | ✅ on `main` |
| v0.7 | Verified MCP servers assigned per role, hostile-content zone | 🚧 next |

## Security

Hooks greatly reduce risks but cannot guarantee everything — no system fully prevents prompt injection. What is protected, what is not, and how to report a vulnerability: [SECURITY.md](SECURITY.md).

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE)
