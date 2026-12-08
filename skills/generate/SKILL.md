---
name: generate
description: Génère la configuration Claude Code validée par l'utilisateur à partir du plan, de l'analyse et de .claude/profile.md — CLAUDE.md, .claude/settings.json, lessons.md, règles, skills et agents sur mesure, hooks dans le projet et forge.lock.json. Utilisé uniquement par le skill init, étape 5, après validation explicite du plan.
allowed-tools: Read, Grep, Glob
---

<!--
  Skill `generate` du plugin project-forge — actif depuis la v0.2, complet depuis la v0.3.
  allowed-tools ne pré-approuve que la lecture : chaque écriture passe par les permissions
  normales et par les hooks du plugin.
  Modèles : ${CLAUDE_PLUGIN_ROOT}/skills/generate/templates/
    CLAUDE.md, settings.base.json, profile.md, lessons.md, rule.md, skill.md, agent.md,
    forge.lock.json (forme de référence ; le fichier réel est écrit par forge_tool.py).
  Opérations déterministes : ${CLAUDE_PLUGIN_ROOT}/scripts/forge_tool.py (install-hooks, lock, check, adopt)
  et ${CLAUDE_PLUGIN_ROOT}/scripts/forge_lessons.py (init de la mémoire du projet, v0.5).
-->

# Génération (skill `generate`)

## Prérequis

- Un plan **validé explicitement** par l'utilisateur (étape 4 de `init`). Sans validation : ne rien générer.
- `.claude/profile.md` écrit par le skill `interview`.

## Ce qui est généré

| Fichier | Qui l'écrit | Modèle / outil |
|---|---|---|
| `CLAUDE.md` | toi (orchestrateur) | `templates/CLAUDE.md` |
| `.claude/settings.json` | toi | `templates/settings.base.json` + règles ci-dessous |
| `.claude/lessons.md` | `forge_lessons.py init`, seulement s'il n'existe pas | `templates/lessons.md` |
| `.claude/rules/<nom>.md` | agent `project-forge:generator` | `templates/rule.md` |
| `.claude/skills/<nom>/SKILL.md` | agent `project-forge:generator` | `templates/skill.md` |
| `.claude/skills/<nom>/SKILL.md` (skill de rôle, préchargé par l'équipe, v0.6) | agent `project-forge:generator` | `templates/role-skill.md` |
| `.claude/skills/mission/SKILL.md` (chef de projet, `/mission`, v0.6) | agent `project-forge:generator` | `templates/mission.md` |
| `.claude/agents/<nom>.md` | agent `project-forge:generator` | `templates/agent.md` |
| `.claude/hooks/` | `forge_tool.py install-hooks` | copie exacte des hooks du plugin |
| `.claude/forge.lock.json` | `forge_tool.py lock` | inventaire et empreintes SHA-256 |

Les skills externes ne sont pas récupérés ici : c'est le rôle du skill `research`. `generate` intervient seulement pour les **adapter** (section « Adapter une pièce externe »).

## Déroulé

1. Relire le plan validé et `.claude/profile.md` : générer **exactement** les lignes du plan.
2. **Fichier existant** : ne jamais l'écraser en silence. Montrer les différences et demander l'accord, fichier par fichier.
   - `CLAUDE.md` existant : proposer de **compléter** (ajouter les sections manquantes) plutôt que de remplacer.
   - `.claude/settings.json` existant : **fusionner** (voir plus bas).
3. Écrire `CLAUDE.md` et `.claude/settings.json` (règles ci-dessous), puis créer la mémoire du projet si elle n'existe pas :
   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/forge_lessons.py" init --project "$CLAUDE_PROJECT_DIR"
   ```
   Tu n'écris jamais `.claude/lessons.md` toi-même : le hook `confine-to-project` le bloque, et Claude Code demande l'accord de l'utilisateur pour chaque commande d'écriture de `forge_lessons.py`.
4. **Règles, skills, agents** : si le plan en contient, lancer l'agent `project-forge:generator` (sans préciser de modèle) avec seulement ces lignes du plan, le chemin de `.claude/profile.md`, le résumé de l'analyse et le chemin des modèles ; si le plan contient une équipe (v0.6), ajouter la sortie de `forge_tool.py team` (rôles, skills préchargés, skills à préparer). `forge_tool.py check` refuse ensuite tout skill préchargé absent de `.claude/skills/` ou marqué `disable-model-invocation`. Reprendre ses « Signalements » dans le rapport final.
5. **Hooks dans le projet** : si le plan le prévoit (voir « Hooks de sécurité »), lancer :
   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/forge_tool.py" install-hooks --project "$CLAUDE_PROJECT_DIR"
   ```
   Sous Windows, si `python3` est introuvable : `python`, puis `py`.
6. **Inventaire** : `forge_tool.py lock --project "$CLAUDE_PROJECT_DIR"`.
7. **Contrôle mécanique** : `forge_tool.py check --project "$CLAUDE_PROJECT_DIR"`. Code 1 : corriger chaque `PROBLÈME`, relancer `lock` si un fichier a changé, puis `check`, jusqu'au code 0. Ne jamais corriger un problème en affaiblissant une règle ou un hook.
8. Faire relire par l'agent `project-forge:reviewer` (sans préciser de modèle), en lui donnant la liste des fichiers écrits, le plan, `.claude/profile.md` et la sortie de `check`. Corriger tant que le verdict est **À CORRIGER** ou **REFUSÉ**, puis relancer `lock`, `check` et la relecture.
9. Rendre à `init` la liste des fichiers écrits, la sortie de `check`, le verdict du `reviewer` et les signalements du `generator`.

## `CLAUDE.md`

- Partir de `templates/CLAUDE.md` ; ne pas recopier son commentaire d'en-tête.
- `{{nom_du_projet}}` : nom du manifeste (`package.json` `name`, `pyproject.toml` `[project] name`…), sinon nom du dossier.
- **Supprimer** toute ligne dont la valeur est `non renseigné` ou `sans objet`, et toute section devenue vide (par exemple, pas de commande de test → pas de section « Avant de terminer une tâche »).
- `{{sensible.fichiers_liste}}` : `, ` suivi des chemins de `[sensible.fichiers]`, ou rien.
- `{{missions_proposees}}` : une ligne par axe de cible `projet` retenu à l'étape 3 bis d'`init`, sous la forme `- <mission en une phrase> (rôle : <nom> ; source : conseil, axe <n>)`. Aucun axe retenu : supprimer toute la section « Premières missions ». Sans équipe, remplacer « à confier à l'équipe par `/mission` » par « à réaliser ».
- Section « Équipe du projet » : la supprimer si `[equipe.active]` vaut `non` ou `non renseigné`, ou si le plan ne contient aucun rôle.
- Commandes recopiées exactement, sans en inventer.

## `.claude/settings.json`

Partir de `templates/settings.base.json`, puis appliquer le profil. Une règle déjà présente n'est pas ajoutée deux fois.

| Réponse du profil | Effet |
|---|---|
| `[equipe.autonomie]` = prudent | `[autonomie.edition]` et `[autonomie.commit]` valent `ask`, quelle que soit leur réponse : rien dans `allow` pour `Edit`, `Write` ni les commits (`forge_tool.py check` le vérifie) |
| `[autonomie.edition]` = allow | `allow` : `Edit`, `Write` |
| `[autonomie.edition]` = ask | rien (Claude Code demande par défaut) |
| `[autonomie.commit]` = allow | `allow` : `Bash(git add *)`, `Bash(git commit *)`, `Bash(git switch *)`, `Bash(git checkout -b *)`, `Bash(git stash *)` |
| `[autonomie.commit]` = ask | les mêmes règles dans `ask` |
| `[autonomie.dependances]` = ask / deny | dans `ask` / `deny` : les commandes d'installation du gestionnaire détecté (ex. `Bash(npm install *)`, `Bash(npm i *)`, `Bash(pnpm add *)`, `Bash(yarn add *)`, `Bash(pip install *)`, `Bash(uv add *)`, `Bash(poetry add *)`, `Bash(cargo add *)`, `Bash(go get *)`) |
| `[autonomie.reseau]` = deny | déplacer `WebFetch`, `WebSearch`, `Bash(curl *)`, `Bash(wget *)` de `ask` vers `deny` |
| `[autonomie.push]` = deny | déplacer `Bash(git push *)` de `ask` vers `deny` |
| `[commandes.test]`, `[commandes.lint]`, `[commandes.build]` renseignées | `allow` : `Bash(<commande>)` et `Bash(<commande> *)` |
| `[commandes.dev]` renseignée | `ask` : `Bash(<commande>)` (lance un processus durable) |
| `[git.workflow]` = branche + PR | `deny` : `Bash(git push origin <branche>)`, `Bash(git push origin HEAD:<branche>)` pour `[git.branche_principale]` |
| `[sensible.fichiers]` renseigné | `deny` : `Read(<chemin>)` et `Edit(<chemin>)` pour chaque chemin |
| `[sensible.production]` ou `[sensible.deploiement]` renseignés | `deny` : `Bash(<commande>*)` pour chaque commande citée |

Règles fixes, quelles que soient les réponses :

- Les niveaux *libre* (lire, chercher, tester) sont toujours autorisés, et les règles `deny` de base ne sont jamais retirées.
- Aucune action *sensible* ne va dans `allow` ; aucune action *irréversible* ailleurs que dans `deny`.
- `[autonomie.skills_externes]` n'a pas d'effet sur `settings.json` : la recherche passe par le skill `research`, et le réseau de l'agent `scout` est contrôlé par le hook `fetch-allowlist`.
- `forge_tool.py` (install-hooks, lock, check, adopt) et `forge_quarantine.py` sont lancés par toi, avec l'accord habituel de l'utilisateur ; ne pas l'ajouter dans `allow`.

**Hooks de sécurité.** Deux options, à présenter dans le plan :

| Option | Effet | Quand la proposer |
|---|---|---|
| **Plugin seul** (défaut) | Les hooks viennent du plugin activé ; rien n'est copié. | Personne seule qui utilise toujours le plugin. |
| **Hooks dans le projet** | `install-hooks` copie `block-destructive`, `protect-secrets` et `confine-to-project` dans `.claude/hooks/` et les déclare dans `.claude/settings.json`. Ils sont versionnés : ils protègent toute personne qui clone le dépôt, même sans le plugin. | Équipe, contributeurs externes (`[projet.equipe]`), projet en production. |

Avec les deux (plugin activé et hooks copiés), chaque action est contrôlée deux fois par les mêmes règles : c'est sans danger. `model-router` n'est jamais copié : il ne concerne que les agents du plugin. Les hooks copiés sont protégés par `confine-to-project` : seul `install-hooks` peut les mettre à jour, jamais une écriture de Claude.

**Fusion avec un `settings.json` existant.** Garder toutes les clés et règles de l'utilisateur ; ajouter les règles calculées ; si une règle de l'utilisateur contredit une règle fixe (par exemple `allow` sur `Bash(git push --force*)`), ne pas la supprimer d'office : la signaler et demander. Le JSON produit doit rester valide.

## Adapter une pièce externe

Appelé par le skill `research` (étape 7), après l'analyse automatique et l'agent `security`, et avec l'accord de l'utilisateur. La pièce est un skill, ou depuis la v0.6 un agent, une règle ou une méthode (champ `kind` de `manifest.json`).

1. Lancer l'agent `project-forge:generator` en **mode adaptation** avec : le dossier `.claude/forge-quarantine/<catalogue>--<pièce>/`, le rapport de `security`, le type et le nom de la pièce à écrire, `.claude/profile.md` et le résumé de l'analyse.
2. La pièce est **réécrite** à sa place : `.claude/skills/<nom>/SKILL.md` (skill, méthode), `.claude/agents/<nom>.md` (agent) ou `.claude/rules/<nom>.md` (règle) ; vraies commandes du projet, permissions minimales, rien de la liste « à ne pas reprendre ».
3. Rendre la main à `research` : relecture par le `reviewer`, accord de l'utilisateur, puis `forge_tool.py adopt --kind <type>` (jamais `lock` seul pour une pièce adaptée : il l'inscrirait comme « générée »).

## Règles

- Les hooks de sécurité ne sont jamais retirés ni affaiblis.
- Aucune commande, convention ou valeur inventée : sans source, l'élément n'est pas généré.
- Aucun secret dans un fichier généré ; les fichiers sensibles sont cités par leur nom seulement.
- Écrire uniquement dans le projet de l'utilisateur (le hook `confine-to-project` le garantit).
- Ne jamais committer : proposer un message au format Conventional Commits, par exemple `chore: add Claude Code configuration (project-forge)`.

## Interdits

- Générer avant la validation du plan.
- Modifier un `.claude/lessons.md` existant.
- Écrire dans `.claude/hooks/` autrement que par `forge_tool.py install-hooks`.
- Écrire `.claude/forge.lock.json` à la main.
- Récupérer ou installer une pièce externe hors du skill `research`, ou inscrire une pièce adaptée autrement que par `forge_tool.py adopt`.
