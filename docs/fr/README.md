<h1 align="center">project-forge</h1>

<p align="center">
  <strong>Une configuration Claude Code sur mesure, justifiée et sûre, pour tout projet — avec l'équipe d'agents adaptée à son domaine.</strong>
</p>

<p align="center">
  <strong>Langue :</strong>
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
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="Dernière version" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="Licence MIT" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Plugin Claude Code" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## Sommaire

- [Pourquoi project-forge](#pourquoi-project-forge)
- [Fonctionnement](#fonctionnement)
- [Fonctionnalités](#fonctionnalités)
- [Démarrage rapide](#démarrage-rapide)
- [Ce qui est généré dans votre projet](#ce-qui-est-généré-dans-votre-projet)
- [Organisation du dépôt](#organisation-du-dépôt)
- [Feuille de route](#feuille-de-route)
- [Sécurité](#sécurité)
- [Contribuer](#contribuer)
- [Licence](#licence)

## Pourquoi project-forge

Configurer Claude Code pour un projet, c'est s'y retrouver parmi des centaines de skills, hooks, règles, agents et serveurs MCP. project-forge fait ce travail à votre place, pour **tout type de projet** : une application web, un jeu Roblox, un mod Minecraft, une vidéo Blender, une étude de rétro-ingénierie…

1. **Analyse** votre dépôt (code, fichiers de configuration, historique git), ou part d'un dépôt vide.
2. **Vous interroge**, uniquement sur ce que l'analyse n'a pas trouvé.
3. **Cherche** ce qui existe déjà pour votre domaine (avec votre accord) : dépôts de référence, skills, serveurs MCP.
4. **Propose un plan** où chaque élément est justifié par l'analyse ou par l'une de vos réponses, avec une **équipe de sous-agents spécialisés** construite à partir de ce que votre projet doit livrer.
5. **Fait relire le plan** par un agent conseiller qui propose des améliorations : un rôle manquant, un meilleur outil, des tests, une CI…
6. **Génère** la configuration une fois que vous l'avez validée : `CLAUDE.md`, `.claude/settings.json`, règles, skills, agents, hooks.
7. **Adapte des skills externes** venant de catalogues que **vous** choisissez, après quarantaine et analyse de sécurité — jamais copiés tels quels.
8. **Apprend** de vos corrections grâce à un fichier de leçons protégé.

Objectif : un Claude aussi autonome que possible, **sans jamais sacrifier la sécurité**, dans un dépôt propre et maintenable. project-forge pose le squelette Claude Code de votre projet ; il ne réalise pas le projet lui-même.

## Fonctionnement

```
Analyse ─► Entretien ─► Recherche de domaine ─► Plan + équipe ─► Conseil ─► Validation ─► Génération ─► Contrôles ─► Skills externes
           (vous)       (facultative, vous)     (vérifiée)       (vous)     (vous)                       (auto)      (vous, pièce par pièce)
```

| Étape | Qui | Ce qui se passe |
|---|---|---|
| Analyse | `analyst` (sonnet) + `explorer` (haiku) | Inventaire du dépôt en lecture seule : stack, commandes, structure. |
| Entretien | modèle principal | Seulement les questions qui manquent ; réponses enregistrées dans `.claude/profile.md`. |
| Recherche de domaine | `researcher` (sonnet) | Web, fiches GitHub et index skills.sh. Découverte seulement : rien n'est téléchargé. |
| Plan + équipe | modèle principal + `forge_tool.py team` | Grille des livrables (outil → producteur → vérificateur), rôles, skills, règles, permissions. L'équipe est vérifiée mécaniquement. |
| Conseil | `advisor` (opus, lecture seule) | Au plus 10 axes d'amélioration, chacun appuyé sur un constat. Les axes retenus modifient le plan ou deviennent des **premières missions**. |
| Génération | `generator` (sonnet) | Écrit exactement ce que vous avez validé. Un fichier existant n'est jamais écrasé en silence. |
| Contrôles | `forge_tool.py check` + `reviewer` (sonnet) | Contrôles mécaniques, puis relecture jusqu'au verdict **APPROUVÉ**. |
| Skills externes | `scout`, `security` (opus), SkillSpector | Commit figé, quarantaine, analyse, réécriture pour votre projet, votre accord. |

Tapez ensuite `/mission <tâche>` : le Claude principal devient le **chef de projet**, déploie l'équipe et ne produit jamais lui-même.

## Fonctionnalités

### Une équipe construite pour votre projet

- **Composée pour chaque projet, jamais à partir d'un modèle figé.** `init` liste ce que le projet doit livrer (code, données, modèles 3D, sons, cartes, documentation…) et, pour chaque livrable, l'outil, le rôle qui le produit et le rôle qui le vérifie.
- **Des règles vérifiées** : le bon modèle pour chaque tâche (haiku pour l'inventaire, sonnet pour produire et juger, opus pour l'architecture et les contenus hostiles), des outils minimaux, ni `Agent` ni réseau pour les rôles, `Bash` restreint, des vérificateurs qui n'écrivent jamais, au moins un rôle qui produit et un qui vérifie.
- **Des skills préchargés par rôle** (`conventions-projet`, `metier-<rôle>`, `outils-<outil>`), générés d'après votre projet ou adaptés de pièces externes que vous choisissez.
- **Un chef de projet** (`/mission`) : il planifie, déploie, vérifie selon votre critère de « fini », trois tentatives au plus par tâche.

### Des hooks de sécurité déterministes

Cinq hooks `PreToolUse`, couverts par des tests automatiques sous Linux, macOS et Windows :

| Hook | Bloque |
|---|---|
| `block-destructive` | Suppressions récursives critiques, `sudo`, `git push --force` ou vers `main`, `git reset --hard`, `git clean -f`, formatage de disque, `curl … \| sh`… |
| `protect-secrets` | Tout accès à `.env*`, aux clés (`*.pem`, `id_rsa*`…) et aux fichiers d'identifiants. |
| `confine-to-project` | Toute écriture en dehors du dossier du projet. |
| `model-router` | Un agent du plugin lancé avec un autre modèle que le sien, ou une délégation non prévue. |
| `fetch-allowlist` | Tout accès web d'un agent du plugin hors de sa liste autorisée ; les requêtes qui ressemblent à un secret. |

### Des skills externes, jamais copiés à l'aveugle

- Uniquement depuis les catalogues que **vous** choisissez ; [ECC](https://github.com/affaan-m/ECC) (MIT) est proposé, déjà coché, pour les projets logiciels, avec un **kit de base** vérifié.
- Commit figé par `git ls-remote`, empreintes SHA-256, quarantaine, scanner de project-forge et [SkillSpector](https://github.com/NVIDIA/SkillSpector) (passes statique et LLM), puis l'agent `security` (opus).
- Chaque pièce — skill, agent, règle ou méthode de travail — est **réécrite** pour votre projet, relue, puis inscrite dans `forge.lock.json` avec sa provenance.

### Mémoire et audit

- **`.claude/lessons.md`** : uniquement les leçons tirées de vos corrections et des échecs constatés, écrites par une seule porte (`forge_lessons.py`) avec votre accord.
- **`/project-forge:audit`** : relit la configuration, les leçons et le journal des actions sensibles, puis propose des corrections une à une.

## Démarrage rapide

Prérequis : Claude Code récent, `git`, Python 3.8+, et `bash` (Linux, macOS, ou Git Bash / WSL sous Windows).

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

Puis, dans le projet à configurer :

```text
/project-forge:init
```

Facultatif, pour les skills externes : installer [SkillSpector](https://github.com/NVIDIA/SkillSpector), par exemple `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`. Sans lui, tout le reste fonctionne et aucun skill externe n'est ajouté.

Vérifier le manifeste et lancer les tests :

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> La publication sur une marketplace viendra avec la première version publique.

## Ce qui est généré dans votre projet

Seulement ce que contient le plan validé, chaque fichier avec sa source :

```
CLAUDE.md                 # commandes, conventions, équipe, premières missions
.claude/settings.json     # permissions selon le niveau d'action
.claude/rules/
.claude/skills/           # skills des rôles, /mission
.claude/agents/           # un agent par rôle
.claude/hooks/            # copie facultative des hooks de sécurité
.claude/profile.md        # réponses de l'entretien
.claude/lessons.md        # leçons apprises
.claude/forge.lock.json   # ce qui a été installé : provenance + empreinte
```

Vérifier une configuration à tout moment :

```bash
python3 <chemin-du-plugin>/scripts/forge_tool.py check --project .
```

## Organisation du dépôt

```
project-forge/
├── .claude-plugin/plugin.json   # manifeste
├── skills/                      # init, interview, generate, research, audit
├── agents/                      # analyst, explorer, generator, scout, researcher,
│                                # security, reviewer, advisor
├── hooks/                       # hooks.json, cinq hooks, lib/ (logique Python)
├── scripts/                     # forge_tool.py, forge_quarantine.py, forge_lessons.py
├── registry/allowlist.json      # sources autorisées, catalogues proposés, kit de base
├── tests/                       # tests automatiques (lancés par GitHub Actions)
└── docs/                        # README traduits
```

Les documents de conception — [VISION.md](../../VISION.md), [SECURITY.md](../../SECURITY.md), [CHANGELOG.md](../../CHANGELOG.md) — sont rédigés en français.

## Feuille de route

| Version | Contenu | Statut |
|---|---|---|
| v0.1 | Hooks de sécurité, tests, CI | ✅ publiée |
| v0.2 | `init` et `interview`, `analyst` et `explorer`, `model-router` | ✅ publiée |
| v0.3 | `generator` : skills, règles et agents sur mesure | ✅ publiée |
| v0.4 | Skills externes : `research`, `scout`, `security`, SkillSpector, adaptation | ✅ publiée |
| v0.5 | Mémoire protégée, journal des actions sensibles, `audit` | ✅ publiée |
| v0.6 | Équipe du projet : recherche de domaine, skills par rôle, `/mission`, niveaux d'autonomie, kit de base ECC | ✅ publiée (0.6.0) |
| non publiée | Équipe composée pour chaque projet, grille des livrables, agent conseiller, recherche skills.sh | ✅ sur `main` |
| v0.7 | Serveurs MCP vérifiés et attribués par rôle, zone de contenu hostile | 🚧 prochaine |

## Sécurité

Les hooks réduisent fortement les risques mais ne garantissent pas tout : aucun système n'empêche totalement l'injection de prompt. Ce qui est protégé, ce qui ne l'est pas et comment signaler une faille : [SECURITY.md](../../SECURITY.md).

## Contribuer

Les contributions sont les bienvenues. Lisez [CONTRIBUTING.md](../../CONTRIBUTING.md) (en anglais) et respectez le [code de conduite](../../CODE_OF_CONDUCT.md).

## Licence

[MIT](../../LICENSE)
