# project-forge

> Une configuration Claude Code sur mesure, justifiée et sûre, pour chaque projet.
> *(nom provisoire)*

**Statut : v0.6.0 publiée — équipe du projet adaptée au domaine (recherche de domaine, équipe composée sur mesure, skills par rôle, chef de projet `/mission`), catalogue ECC proposé et kit de base, agents, règles et méthodes externes ; `/project-forge:init` génère `CLAUDE.md`, `.claude/settings.json` et les règles, skills et agents sur mesure ; hooks copiables dans le projet, configuration inventoriée et contrôlée ; cinq hooks de sécurité testés ; skills externes recherchés dans vos catalogues, mis en quarantaine, analysés par le filet et SkillSpector (statique et LLM), puis adaptés ; mémoire protégée (`lessons.md`), journal des actions sensibles et commande `audit`.**

## Pourquoi

Configurer Claude Code pour un projet, c'est s'y retrouver parmi des centaines de skills, hooks, règles, agents et serveurs MCP. project-forge fait ce travail à votre place :

1. **Analyse** le dépôt (code, fichiers de configuration, historique git).
2. **Interroge** l'utilisateur, uniquement sur ce que l'analyse n'a pas permis de trouver.
3. **Propose un plan** où chaque élément est justifié par l'analyse ou par une réponse de l'entretien.
4. **Génère** une configuration sur mesure : `CLAUDE.md`, `.claude/settings.json`, rules, skills, agents et hooks.
5. **Recherche** si besoin des skills externes dans les catalogues que **vous** choisissez, les vérifie ([SkillSpector](https://github.com/NVIDIA/SkillSpector) de NVIDIA + scanner de project-forge + agent `security`), puis les **adapte** à votre projet, qu'il soit web, mobile ou de niche (commit figé + empreinte).
6. **Apprend** de ses erreurs grâce à un fichier de leçons versionné.

Objectif : un Claude aussi autonome que possible, **sans jamais sacrifier la sécurité**, dans un dépôt propre et maintenable. Détails dans [VISION.md](VISION.md).

## Principes

- **Automatiser ce qui est réversible, verrouiller ce qui ne l'est pas.** Quatre niveaux d'action : libre, réversible, sensible, irréversible.
- **Des hooks déterministes plutôt que des consignes.** Ce qui doit toujours s'appliquer passe par un hook testé.
- **Le moindre privilège.** Chaque agent n'a que les outils dont il a besoin.
- **Le bon modèle pour chaque tâche.** Claude orchestre et délègue : Haiku fait l'inventaire des fichiers, Sonnet analyse et rédige, Opus examine les contenus externes potentiellement hostiles. Un hook (`model-router`, v0.2) fait respecter cette répartition.
- **Générer plutôt que télécharger.** Un skill externe n'est jamais copié : il est vérifié, puis réécrit pour le projet.
- **Peu mais juste.** Chaque fichier généré répond à un besoin réel.
- **Une mémoire protégée.** Les leçons ne viennent que de l'utilisateur et des échecs constatés.
- **L'honnêteté.** Aucun système n'empêche totalement l'injection de prompt : voir [SECURITY.md](SECURITY.md).

## Ce que contient le plugin

### Hooks de sécurité (v0.1, `model-router` en v0.2, `fetch-allowlist` en v0.4)

Cinq hooks `PreToolUse`, déclarés dans `hooks/hooks.json` :

| Hook | Bloque |
|---|---|
| `block-destructive.sh` | Suppressions récursives critiques, `sudo`, `git push --force` ou vers `main`, `git reset --hard`, `git clean -f`, formatage de disque, `curl … \| sh`… Le message explique ce qui aurait été touché. |
| `protect-secrets.sh` | Tout accès à `.env*`, aux clés (`*.pem`, `id_rsa*`…) et aux fichiers d'identifiants. |
| `confine-to-project.sh` | Toute écriture en dehors du dossier du projet. |
| `model-router.sh` | Un agent du plugin lancé avec un autre modèle que le sien, ou une délégation non prévue. |
| `fetch-allowlist.sh` | Toute lecture web d'un agent du plugin, sauf `scout` vers un catalogue que vous avez approuvé et `researcher` vers les fiches GitHub (`api.github.com`) et la recherche de skills.sh ; toute recherche web, sauf celle de `researcher`, refusée si la requête ressemble à un secret. |

Ils sont couverts par des tests automatiques (cas bloqués, autorisés, contournements) lancés par GitHub Actions à chaque push. Détails et limites : [SECURITY.md](SECURITY.md).

### Configuration d'un projet (v0.2, complétée en v0.3) — `/project-forge:init`

1. **Analyse** en lecture seule par l'agent `analyst` (sonnet), qui délègue l'inventaire des gros dépôts à des `explorer` (haiku).
2. **Entretien** : seulement les questions auxquelles l'analyse n'a pas répondu.
3. **Plan** justifié, ligne par ligne, avec la source de chaque élément. L'équipe (v0.6) part des livrables du projet : pour chacun, l'outil, le rôle qui le produit et celui qui le vérifie.
4. **Conseil** (v0.6) : l'agent `advisor` (opus, lecture seule) examine le projet, nouveau ou existant, et le plan, puis propose des axes d'amélioration justifiés (livrable ou rôle manquant, outil plus adapté, tests, CI…). Vous choisissez : un axe retenu modifie le plan, ou devient une première mission de l'équipe, écrite dans `CLAUDE.md`.
5. **Validation** explicite : rien n'est écrit avant.
6. **Génération** de `CLAUDE.md`, `.claude/settings.json`, `.claude/profile.md` et `.claude/lessons.md` (créé par `scripts/forge_lessons.py`, seule porte d'écriture de la mémoire, v0.5). En v0.3, l'agent `generator` (sonnet) écrit aussi les règles, skills et agents sur mesure du plan ; `scripts/forge_tool.py` copie au besoin les hooks dans le projet, inventorie tout dans `forge.lock.json` avec les empreintes SHA-256, puis contrôle la configuration.
7. **Relecture** par l'agent `reviewer`.

### Skills externes (v0.4) — skill `research`

Si vous l'acceptez pendant l'entretien (`[autonomie.skills_externes]` = ask) et indiquez des catalogues (dépôts Git HTTPS), `init` cherche des skills adaptés **après** la configuration de base :

1. `forge_quarantine.py resolve` fige le commit du catalogue (git, jamais une page web).
2. L'agent `scout` (haiku) en fait l'inventaire (métadonnées seulement) ; vous choisissez parmi 3 candidats au plus, ou « générer sur mesure », ou rien.
3. `forge_quarantine.py fetch` récupère le skill en quarantaine au commit figé ; `scan` lance le scanner de project-forge (filet) et **SkillSpector** (analyse principale) : passe statique, puis passe LLM avec votre `claude` (sans clé d'API, sur votre quota).
4. L'agent `security` (opus) relit le skill, en priorité les passages que SkillSpector n'a pas pu vérifier.
5. Le skill est **réécrit** pour votre projet par `generator`, relu par `reviewer`, puis inscrit dans `forge.lock.json` par `forge_tool.py adopt` après votre accord.

Depuis la v0.6, le même circuit vaut pour un **agent**, une **règle** ou une **méthode de travail** externes (un seul fichier `.md`, option `--kind`) : ils sont réécrits dans `.claude/agents/`, `.claude/rules/` ou `.claude/skills/`.

**Catalogue proposé (v0.6)** : pour un projet logiciel, l'entretien propose [ECC](https://github.com/affaan-m/ECC) (MIT) déjà coché ; décochez-le si vous n'en voulez pas. Gardé, il apporte un **kit de base** (façon de coder, relecture, architecture, et une pièce par langage : Python, TypeScript, Go, Rust, Java), figé à un commit et à une empreinte SHA-256 dans `registry/allowlist.json` : `research` le propose en premier, et chaque pièce passe quand même par tout le circuit ci-dessus.

**Prérequis** : SkillSpector installé et dans le `PATH`, par exemple `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git` (ou un venv Python 3.12+). La passe LLM utilise le binaire `claude` de Claude Code, déjà présent si vous utilisez le plugin. Sans eux, aucun skill externe n'est ajouté ; le reste de `init` fonctionne normalement.

### Mémoire et audit (v0.5)

- **`.claude/lessons.md`** : les leçons tirées de vos corrections et des échecs constatés. Claude ne l'écrit jamais directement (le hook `confine-to-project` le bloque) : il propose une leçon, puis l'ajoute avec `scripts/forge_lessons.py add`, et Claude Code vous demande votre accord. `CLAUDE.md` charge ce fichier ; seules les leçons « active » s'appliquent.
- **`/project-forge:audit`** (lancé par vous seulement) : relit la configuration avec `forge_tool.py check`, `forge_lessons.py lint` et le journal des actions sensibles, trie les leçons, puis propose des corrections dans un rapport. Rien n'est appliqué sans votre accord, une correction à la fois.

Voir [VISION.md](VISION.md), section 6.

## Installation

Prérequis : Claude Code récent, `bash` (Linux, macOS, ou Git Bash / WSL sous Windows), `git`.

### Tester en local

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

Puis, dans le projet à configurer : `/project-forge:init`.

### Vérifier le manifeste

```bash
claude plugin validate ./project-forge
```

> La publication sur une marketplace sera ajoutée lors de la première version publique.

### Lancer les tests des hooks

```bash
bash tests/run.sh
```

## Ce que le plugin génère dans votre projet

Seulement ce que le plan validé prévoit, chaque élément avec sa source. Les hooks de sécurité viennent du plugin activé, ou sont copiés dans `.claude/hooks/` pour protéger aussi les personnes qui clonent le projet sans le plugin.

Vérifier une configuration à tout moment :

```bash
python3 <chemin-du-plugin>/scripts/forge_tool.py check --project .
```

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
│   ├── researcher.md # sonnet — recherche de domaine, sans Bash ni écriture (v0.6)
│   ├── reviewer.md          # relecture de ce qui a été généré
│   └── advisor.md           # opus — conseil sur le projet et le plan (v0.6)
├── hooks/
│   ├── hooks.json
│   ├── block-destructive.sh
│   ├── protect-secrets.sh
│   ├── confine-to-project.sh
│   ├── model-router.sh
│   ├── fetch-allowlist.sh
│   └── lib/   # logique Python des hooks
├── scripts/forge_tool.py    # install-hooks, lock, check, adopt, team, kit (opérations déterministes)
├── scripts/forge_quarantine.py  # skills externes : fetch au commit figé, scan, clean
├── scripts/forge_lessons.py  # seule porte d'écriture de .claude/lessons.md (v0.5)
├── registry/allowlist.json  # sources autorisées ; catalogues proposés et kit de base (v0.6)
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
| **v0.2** | Skills `init` et `interview`, agents `analyst` et `explorer`, hook `model-router`, génération de `CLAUDE.md` et `settings.json` | ✅ publiée (0.2.0) |
| **v0.3** | Agent `generator`, génération de skills, règles et agents sur mesure (modèle adapté à chaque tâche), `forge_tool.py` | ✅ publiée (0.3.0) |
| **v0.4** | Skill `research`, agents `scout` et `security`, catalogues choisis par l'utilisateur, scanner SkillSpector et filet, adaptation | ✅ publiée (0.4.0) |
| **v0.5** | `lessons.md`, journal des actions sensibles, commande `audit` | ✅ publiée (0.5.0) |
| **v0.6** | Équipe du projet : recherche de domaine, équipe adaptée au domaine (logiciel, jeu, vidéo, rétro-ingénierie…), skills par rôle, `/mission`, niveaux d'autonomie, catalogue ECC et kit de base | ✅ publiée (0.6.0) |
| v0.7 | Serveurs MCP vérifiés et attribués par rôle, zone de contenu hostile | 🚧 prochaine |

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
