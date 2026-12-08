<h1 align="center">project-forge</h1>

<p align="center">
  <strong>Eine maßgeschneiderte, begründete und sichere Claude-Code-Konfiguration für jedes Projekt — mit dem passenden Agenten-Team für seine Domäne.</strong>
</p>

<p align="center">
  <strong>Sprache:</strong>
  <a href="../../README.md">English</a> |
  <a href="../fr/README.md">Français</a> |
  <a href="../es/README.md">Español</a> |
  <a href="../de/README.md">Deutsch</a> |
  <a href="../pt-BR/README.md">Português (Brasil)</a> |
  <a href="../zh-CN/README.md">简体中文</a> |
  <a href="../ja/README.md">日本語</a>
</p>

<p align="center">
  <a href="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml"><img src="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml/badge.svg" alt="Tests" /></a>
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="Neueste Version" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT-Lizenz" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Claude-Code-Plugin" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## Inhalt

- [Warum project-forge](#warum-project-forge)
- [Ablauf](#ablauf)
- [Funktionen](#funktionen)
- [Schnellstart](#schnellstart)
- [Was in deinem Projekt erzeugt wird](#was-in-deinem-projekt-erzeugt-wird)
- [Aufbau des Repositorys](#aufbau-des-repositorys)
- [Roadmap](#roadmap)
- [Sicherheit](#sicherheit)
- [Mitwirken](#mitwirken)
- [Lizenz](#lizenz)

## Warum project-forge

Claude Code für ein Projekt einzurichten heißt, sich in Hunderten von Skills, Hooks, Regeln, Agenten und MCP-Servern zurechtzufinden. project-forge übernimmt diese Arbeit für dich, für **jede Art von Projekt**: eine Web-App, ein Roblox-Spiel, ein Minecraft-Mod, ein Blender-Video, eine Reverse-Engineering-Analyse…

1. **Analysiert** dein Repository (Code, Konfigurationsdateien, Git-Verlauf) — oder startet mit einem leeren.
2. **Befragt** dich, aber nur zu dem, was die Analyse nicht gefunden hat.
3. **Recherchiert**, was es für deine Domäne bereits gibt (mit deiner Zustimmung): Referenz-Repositorys, Skills, MCP-Server.
4. **Schlägt einen Plan vor**, in dem jedes Element durch die Analyse oder eine deiner Antworten begründet ist, mit einem **Team spezialisierter Subagenten**, das aus den Ergebnissen abgeleitet wird, die dein Projekt liefern muss.
5. **Prüft den Plan** mit einem Berater-Agenten, der Verbesserungen vorschlägt: eine fehlende Rolle, ein besseres Werkzeug, Tests, CI…
6. **Erzeugt** die Konfiguration, sobald du sie freigibst: `CLAUDE.md`, `.claude/settings.json`, Regeln, Skills, Agenten, Hooks.
7. **Passt externe Skills an** — aus Katalogen, die **du** auswählst, nach Quarantäne und Sicherheitsanalyse, niemals unverändert kopiert.
8. **Lernt** aus deinen Korrekturen über eine geschützte Lektionen-Datei.

Ziel: ein Claude, der so selbstständig wie möglich arbeitet, **ohne je die Sicherheit zu opfern**, in einem sauberen und wartbaren Repository. project-forge legt das Claude-Code-Gerüst deines Projekts an; das Projekt selbst baut es nicht.

## Ablauf

```
Analyse ─► Befragung ─► Recherche ─► Plan + Team ─► Berater ─► Freigabe ─► Erzeugung ─► Prüfungen ─► Externe Skills
           (du)         (optional, du) (geprüft)     (du)       (du)                     (automatisch) (du, je Element)
```

| Schritt | Wer | Was passiert |
|---|---|---|
| Analyse | `analyst` (sonnet) + `explorer` (haiku) | Schreibgeschützte Bestandsaufnahme: Stack, Befehle, Struktur. |
| Befragung | Hauptmodell | Nur die fehlenden Fragen; Antworten werden in `.claude/profile.md` gespeichert. |
| Domänen-Recherche | `researcher` (sonnet) | Web, GitHub-Metadaten und der skills.sh-Index. Nur Erkundung: nichts wird heruntergeladen. |
| Plan + Team | Hauptmodell + `forge_tool.py team` | Ergebnis-Raster (Werkzeug → Ersteller → Prüfer), Rollen, Skills, Regeln, Berechtigungen. Das Team wird maschinell geprüft. |
| Berater | `advisor` (opus, schreibgeschützt) | Bis zu 10 Verbesserungsvorschläge, jeder durch einen Befund belegt. Übernommene Vorschläge ändern den Plan oder werden zu **ersten Missionen**. |
| Erzeugung | `generator` (sonnet) | Schreibt genau das, was du freigegeben hast. Bestehende Dateien werden nie stillschweigend überschrieben. |
| Prüfungen | `forge_tool.py check` + `reviewer` (sonnet) | Maschinelle Prüfungen, dann Review bis zum Urteil **FREIGEGEBEN**. |
| Externe Skills | `scout`, `security` (opus), SkillSpector | Fixierter Commit, Quarantäne, Analyse, Umschreiben für dein Projekt, deine Zustimmung. |

Danach tippst du `/mission <Aufgabe>`: Der Haupt-Claude wird zum **Projektleiter**, setzt das Team ein und produziert selbst nie etwas.

## Funktionen

### Ein Team, gebaut für dein Projekt

- **Für jedes Projekt neu zusammengestellt, nie aus einer festen Vorlage.** `init` listet auf, was das Projekt liefern muss (Code, Daten, 3D-Modelle, Sounds, Karten, Dokumentation…), und für jedes Ergebnis das Werkzeug, die erstellende und die prüfende Rolle.
- **Geprüfte Regeln**: das passende Modell für jede Aufgabe (haiku für Bestandsaufnahmen, sonnet für Erstellung und Urteil, opus für Architektur und feindliche Inhalte), minimale Werkzeuge, weder `Agent` noch Netzwerk für Rollen, eingeschränktes `Bash`, Prüfer schreiben nie, mindestens eine erstellende und eine prüfende Rolle.
- **Vorab geladene Skills pro Rolle** (`conventions-projet`, `metier-<rolle>`, `outils-<werkzeug>`), aus deinem Projekt erzeugt oder aus externen Bausteinen angepasst, die du auswählst.
- **Ein Projektleiter** (`/mission`): plant, setzt ein und prüft gegen deine Definition von „fertig“, höchstens drei Versuche pro Aufgabe.

### Deterministische Sicherheits-Hooks

Fünf `PreToolUse`-Hooks, durch automatische Tests unter Linux, macOS und Windows abgedeckt:

| Hook | Blockiert |
|---|---|
| `block-destructive` | Kritische rekursive Löschungen, `sudo`, `git push --force` oder auf `main`, `git reset --hard`, `git clean -f`, Formatieren von Datenträgern, `curl … \| sh`… |
| `protect-secrets` | Jeden Zugriff auf `.env*`, Schlüssel (`*.pem`, `id_rsa*`…) und Zugangsdaten-Dateien. |
| `confine-to-project` | Jeden Schreibzugriff außerhalb des Projektordners. |
| `model-router` | Einen Plugin-Agenten, der mit einem anderen als seinem Modell gestartet wird, oder eine nicht vorgesehene Delegation. |
| `fetch-allowlist` | Jeden Webzugriff eines Plugin-Agenten außerhalb seiner Positivliste; Suchanfragen, die wie ein Geheimnis aussehen. |

### Externe Skills, nie blind kopiert

- Nur aus Katalogen, die **du** auswählst; [ECC](https://github.com/affaan-m/ECC) (MIT) wird für Softwareprojekte vorausgewählt vorgeschlagen, mit einem geprüften **Starter-Kit**.
- Commit fixiert per `git ls-remote`, SHA-256-Fingerabdrücke, Quarantäne, der Scanner von project-forge und [SkillSpector](https://github.com/NVIDIA/SkillSpector) (statischer und LLM-Durchlauf), danach der Agent `security` (opus).
- Jeder Baustein — Skill, Agent, Regel oder Arbeitsmethode — wird für dein Projekt **umgeschrieben**, geprüft und mit seiner Herkunft in `forge.lock.json` eingetragen.

### Gedächtnis und Audit

- **`.claude/lessons.md`**: nur Lektionen aus deinen Korrekturen und beobachteten Fehlern, geschrieben über eine einzige Tür (`forge_lessons.py`) mit deiner Zustimmung.
- **`/project-forge:audit`**: liest Konfiguration, Lektionen und das Protokoll sensibler Aktionen erneut und schlägt Korrekturen einzeln vor.

## Schnellstart

Voraussetzungen: ein aktuelles Claude Code, `git`, Python 3.8+ und `bash` (Linux, macOS oder Git Bash / WSL unter Windows).

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

Dann im Projekt, das eingerichtet werden soll:

```text
/project-forge:init
```

Optional, für externe Skills: [SkillSpector](https://github.com/NVIDIA/SkillSpector) installieren, zum Beispiel mit `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`. Ohne SkillSpector funktioniert alles andere, es wird nur kein externer Skill hinzugefügt.

Manifest prüfen und Tests ausführen:

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> Die Veröffentlichung in einem Marketplace folgt mit der ersten öffentlichen Version.

## Was in deinem Projekt erzeugt wird

Nur was der freigegebene Plan enthält, jede Datei mit ihrer Quelle:

```
CLAUDE.md                 # Befehle, Konventionen, Team, erste Missionen
.claude/settings.json     # Berechtigungen nach Aktionsstufe
.claude/rules/
.claude/skills/           # Rollen-Skills, /mission
.claude/agents/           # ein Agent pro Rolle
.claude/hooks/            # optionale Kopie der Sicherheits-Hooks
.claude/profile.md        # Antworten aus der Befragung
.claude/lessons.md        # gelernte Lektionen
.claude/forge.lock.json   # was installiert wurde: Herkunft + Fingerabdruck
```

Eine Konfiguration jederzeit prüfen:

```bash
python3 <plugin-pfad>/scripts/forge_tool.py check --project .
```

## Aufbau des Repositorys

```
project-forge/
├── .claude-plugin/plugin.json   # Manifest
├── skills/                      # init, interview, generate, research, audit
├── agents/                      # analyst, explorer, generator, scout, researcher,
│                                # security, reviewer, advisor
├── hooks/                       # hooks.json, fünf Hooks, lib/ (Python-Logik)
├── scripts/                     # forge_tool.py, forge_quarantine.py, forge_lessons.py
├── registry/allowlist.json      # erlaubte Quellen, vorgeschlagene Kataloge, Starter-Kit
├── tests/                       # automatische Tests (GitHub Actions)
└── docs/                        # übersetzte READMEs
```

Die Design-Dokumente — [VISION.md](../../VISION.md), [SECURITY.md](../../SECURITY.md), [CHANGELOG.md](../../CHANGELOG.md) — sind auf Französisch verfasst.

## Roadmap

| Version | Inhalt | Status |
|---|---|---|
| v0.1 | Sicherheits-Hooks, Tests, CI | ✅ veröffentlicht |
| v0.2 | `init` und `interview`, `analyst` und `explorer`, `model-router` | ✅ veröffentlicht |
| v0.3 | `generator`: maßgeschneiderte Skills, Regeln und Agenten | ✅ veröffentlicht |
| v0.4 | Externe Skills: `research`, `scout`, `security`, SkillSpector, Anpassung | ✅ veröffentlicht |
| v0.5 | Geschütztes Gedächtnis, Protokoll sensibler Aktionen, `audit` | ✅ veröffentlicht |
| v0.6 | Projekt-Team: Domänen-Recherche, Rollen-Skills, `/mission`, Autonomiestufen, ECC-Starter-Kit | ✅ veröffentlicht (0.6.0) |
| unveröffentlicht | Team pro Projekt, Ergebnis-Raster, Berater-Agent, skills.sh-Suche | ✅ auf `main` |
| v0.7 | Geprüfte MCP-Server pro Rolle, Zone für feindliche Inhalte | 🚧 als Nächstes |

## Sicherheit

Die Hooks senken die Risiken deutlich, garantieren aber nicht alles: Kein System verhindert Prompt-Injection vollständig. Was geschützt ist, was nicht, und wie man eine Schwachstelle meldet: [SECURITY.md](../../SECURITY.md).

## Mitwirken

Beiträge sind willkommen. Bitte lies [CONTRIBUTING.md](../../CONTRIBUTING.md) (auf Englisch) und beachte den [Verhaltenskodex](../../CODE_OF_CONDUCT.md).

## Lizenz

[MIT](../../LICENSE)
