# project-forge

> Une configuration Claude Code sur mesure, justifiée et sûre, pour chaque projet.
> *(nom provisoire)*

**Statut : v0.1.0 publiée — socle de sécurité (trois hooks testés). Pas encore utilisable pour générer une configuration (v0.2).**

## Pourquoi

Configurer Claude Code pour un projet, c'est s'y retrouver parmi des centaines de skills, hooks, règles, agents et serveurs MCP. project-forge fait ce travail à votre place :

1. **Analyse** le dépôt (code, fichiers de configuration, historique git).
2. **Interroge** l'utilisateur, uniquement sur ce que l'analyse n'a pas permis de trouver.
3. **Propose un plan** où chaque élément est justifié par l'analyse ou par une réponse de l'entretien.
4. **Génère** une configuration sur mesure : `CLAUDE.md`, `.claude/settings.json`, rules, skills, agents et hooks.
5. **Recherche** si besoin des skills externes dans les catalogues que **vous** choisissez, les vérifie (scanner déterministe + agent `security`), puis les **adapte** à votre projet, qu'il soit web, mobile ou de niche (commit figé + empreinte).
6. **Apprend** de ses erreurs grâce à un fichier de leçons versionné.

Objectif : un Claude aussi autonome que possible, **sans jamais sacrifier la sécurité**, dans un dépôt propre et maintenable. Détails dans [VISION.md](VISION.md).

## Principes

- **Automatiser ce qui est réversible, verrouiller ce qui ne l'est pas.** Quatre niveaux d'action : libre, réversible, sensible, irréversible.
- **Des hooks déterministes plutôt que des consignes.** Ce qui doit toujours s'appliquer passe par un hook testé.
- **Le moindre privilège.** Chaque agent n'a que les outils dont il a besoin.
- **Le bon modèle pour chaque tâche.** Claude orchestre et délègue : Haiku fait l'inventaire des fichiers, Sonnet analyse et rédige, Opus examine les contenus externes potentiellement hostiles. Un hook (`model-router`, v0.2) fera respecter cette répartition.
- **Générer plutôt que télécharger.** Les sources externes passent par `registry/allowlist.json`.
- **Peu mais juste.** Chaque fichier généré répond à un besoin réel.
- **Une mémoire protégée.** Les leçons ne viennent que de l'utilisateur et des échecs constatés.
- **L'honnêteté.** Aucun système n'empêche totalement l'injection de prompt : voir [SECURITY.md](SECURITY.md).

## Ce que contient la v0.1

Trois hooks `PreToolUse`, déclarés dans `hooks/hooks.json` :

| Hook | Bloque |
|---|---|
| `block-destructive.sh` | `rm -rf` hors des dossiers temporaires, `git push --force`, `git reset --hard`, `git clean -fd`, suppression de branches distantes… Le message explique ce qui aurait été touché. |
| `protect-secrets.sh` | Lecture et écriture de `.env*`, des clés (`*.pem`, `id_rsa*`…) et des fichiers d'identifiants. |
| `confine-to-project.sh` | Toute écriture en dehors du dossier du projet. |

Ils sont accompagnés de tests automatiques (cas bloqués, cas autorisés, tentatives de contournement) lancés par GitHub Actions à chaque push.

Un agent `reviewer` (sonnet, lecture seule : `Read`, `Grep`, `Glob`) est fourni pour relire les configurations générées ; il sera utilisé par le skill `generate` à partir de la v0.2.

Les autres agents (`analyst`, `explorer`, `generator`, `scout`, `security`) sont présents sous forme de squelettes : leur modèle et leurs outils sont déjà fixés, mais ils ne sont pas encore actifs. Voir [VISION.md](VISION.md), section 6.

## Installation

Prérequis : Claude Code récent, `bash` (Linux, macOS, ou Git Bash / WSL sous Windows), `git`.

### Tester en local

```bash
git clone <url-du-depot> project-forge
claude --plugin-dir ./project-forge
```

### Vérifier le manifeste

```bash
claude plugin validate ./project-forge
```

> L'URL du dépôt et la publication sur une marketplace seront ajoutées lors de la première version publique.

### Lancer les tests des hooks

```bash
bash tests/run.sh
```

*(Le nom exact du script de test est donné dans `tests/` ; voir aussi `.github/workflows/`.)*

## Ce que le plugin générera dans votre projet (à partir de la v0.2)

```
CLAUDE.md
.claude/settings.json
.claude/rules/
.claude/skills/
.claude/agents/
.claude/hooks/
.claude/profile.md        # réponses de l'entretien
.claude/lessons.md # leçons apprises (corrections, échecs constatés)
.claude/forge.lock.json   # ce qui a été installé : provenance + empreinte
```

## Arborescence du plugin

```
project-forge/
├── .claude-plugin/plugin.json
├── skills/
│   ├── init/SKILL.md        # analyse → entretien → plan → validation → génération
│   ├── interview/    # SKILL.md + questions.md
│   ├── generate/     # SKILL.md + modèles
│   ├── research/SKILL.md    # recherche, vérification et adaptation de skills externes
│   └── audit/SKILL.md       # relit une configuration existante, trie les leçons
├── agents/
│   ├── analyst.md    # sonnet — synthèse de l'analyse, lance les explorer
│   ├── explorer.md   # haiku  — inventaire d'une zone du dépôt
│   ├── generator.md  # sonnet — écrit la configuration validée
│   ├── security.md          # détection d'injections dans les skills externes
│   ├── scout.md      # lecture de sources externes, sans Bash ni écriture
│   └── reviewer.md          # relecture de ce qui a été généré
├── hooks/
│   ├── hooks.json
│   ├── block-destructive.sh
│   ├── protect-secrets.sh
│   └── confine-to-project.sh
├── registry/allowlist.json
├── tests/
├── .github/workflows/
├── VISION.md
├── SECURITY.md
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## État d'avancement

| Version | Contenu | Statut |
|---|---|---|
| **v0.1** | Hooks de sécurité, tests, CI, documentation de base | ✅ publiée (0.1.0) |
| **v0.2** | Skills `init` et `interview`, agents `analyst` et `explorer`, hook `model-router`, génération de `CLAUDE.md` et `settings.json` | 🚧 prochaine |
| v0.3 | Agent `generator`, génération de skills, règles et agents sur mesure (modèle adapté à chaque tâche) | à venir |
| v0.4 | Skill `research`, agents `scout` et `security`, catalogues choisis par l'utilisateur, scanner, adaptation | à venir |
| v0.5 | `lessons.md`, journal des actions sensibles, commande `audit` | à venir |

Historique détaillé : [CHANGELOG.md](CHANGELOG.md).

## Sécurité

Les hooks réduisent fortement les risques mais ne garantissent pas tout. Ce qui est protégé, ce qui ne l'est pas et comment signaler une faille : [SECURITY.md](SECURITY.md).

## Contribuer

- Travaillez sur une branche, jamais directement sur `main`.
- Commits au format [Conventional Commits](https://www.conventionalcommits.org/).
- Toute modification d'un hook doit être accompagnée de tests.
- Consignes détaillées pour Claude Code : [CLAUDE.md](CLAUDE.md).

## Licence

[MIT](LICENSE)
