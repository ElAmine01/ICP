# Contributing to project-forge

Thanks for your interest in project-forge! This guide explains how to propose a change. By taking part, you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

> The design documents ([VISION.md](VISION.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md)) and the maintainer instructions for Claude Code ([CLAUDE.md](CLAUDE.md)) are written in French. Issues and pull requests are welcome in English or French.

## Ways to contribute

- **Report a bug** with the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md).
- **Suggest a feature or a domain** (a kind of project project-forge handles poorly) with the [feature request template](.github/ISSUE_TEMPLATE/feature_request.md).
- **Report a vulnerability privately** — never in a public issue. See [SECURITY.md](SECURITY.md), section 5.
- **Improve a translation** of the README in [`docs/`](docs/).
- **Send a pull request** for a fix or a feature that is on the [roadmap](README.md#roadmap).

Please open an issue before starting a large change, so we can agree on the approach first. Features planned for a later version are not merged early.

## Development setup

Requirements: `git`, Python 3.8+, `bash` (Linux, macOS, or Git Bash / WSL on Windows), and a recent Claude Code to try the plugin.

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
cd project-forge
bash tests/run.sh          # Bash syntax checks + the full Python test suite
claude --plugin-dir .      # try the plugin locally
```

CI runs the same suite on Linux, macOS and Windows, with Python 3.8 and 3.13, plus ShellCheck.

## Workflow

1. Create a branch per topic from `main` (for example `feat/model-router` or `fix/protect-secrets-quotes`). Never commit directly to `main`.
2. Keep commits small, one topic each, using [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `test:`, `docs:`, `ci:`, `chore:`, `refactor:`.
3. Run `bash tests/run.sh` before every commit. Never weaken a test to make it pass.
4. Update [CHANGELOG.md](CHANGELOG.md) (section *Non publié*) for every visible change.
5. Open a pull request using the template. It is merged once CI is green and the change is reviewed.

Force-pushes, `git reset --hard` and `git clean -fd` are blocked by the plugin's own hooks: please do not work around them.

## Project rules

### Hooks

- Bash or **standard** Python only, no external dependency (no mandatory `jq`, no pip package).
- Each hook reads the event JSON on stdin. To block: **exit code 2** and a message on stderr saying what would have been touched and why. Exit code 0 means allowed.
- When in doubt or when the input is unreadable, **block** (fail closed).
- Reference scripts through `${CLAUDE_PLUGIN_ROOT}` in `hooks/hooks.json`, never by absolute path.
- Every hook change comes with tests in `tests/`: blocked cases, allowed cases and bypass attempts (quotes, variables, relative paths, `sudo`, chained commands with `;`, `&&`, `|`).

### Agents

- Least privilege: every agent declares its `tools` explicitly; only `analyst` has the `Agent` tool, all others exclude it in `disallowedTools`.
- Every agent sets its `model` according to the table in `VISION.md`, section 6 (haiku for inventory, sonnet for judgment and writing, opus for hostile content and architecture). Never `inherit`.
- `tests/test_model_router.py` checks the agents against that table.

### Indentation-safe sources

Some Python files are generated from sources with explicit indentation in [`.forge-build/`](.forge-build/README.md). If you edit one of those files, update its `.src` source too: `tests/test_build.py` fails otherwise.

### Security

- Never read or write `.env*`, `*.pem`, `id_rsa*` or any credential file, and never write outside the project folder.
- External sources go through `registry/allowlist.json` only.
- Keep [SECURITY.md](SECURITY.md) honest: what is protected and what is not.

### Documentation and translations

- The official Claude Code documentation prevails: if it contradicts a document in this repository, follow it and point out the gap.
- The English [README.md](README.md) is the reference. When you change it, update the translations in `docs/<language>/README.md`, or say in your pull request which ones still need updating. `tests/test_readme.py` checks that every translation keeps the same sections, links every language and has no broken relative link.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
