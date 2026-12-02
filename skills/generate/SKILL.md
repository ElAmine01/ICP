---
name: generate
description: Génère la configuration Claude Code validée par l'utilisateur à partir du plan, de l'analyse et de .claude/profile.md. En v0.2 : CLAUDE.md, .claude/settings.json et .claude/lessons.md. Utilisé uniquement par le skill init, étape 5, après validation explicite du plan.
allowed-tools: Read, Grep, Glob
---

<!--
  Skill `generate` du plugin project-forge — actif depuis la v0.2 (CLAUDE.md, settings.json,
  lessons.md). Règles, skills et agents sur mesure, et délégation à l'agent `generator` : v0.3.
  allowed-tools ne pré-approuve que la lecture : chaque écriture passe par les permissions
  normales et par les hooks du plugin.
  Modèles : ${CLAUDE_PLUGIN_ROOT}/skills/generate/templates/
    CLAUDE.md, settings.base.json, profile.md, lessons.md, forge.lock.json (v0.3+).
-->

# Génération (skill `generate`)

## Prérequis

- Un plan **validé explicitement** par l'utilisateur (étape 4 de `init`). Sans validation : ne rien générer.
- `.claude/profile.md` écrit par le skill `interview`.

## Ce qui est généré en v0.2

| Fichier | Modèle | Contenu |
|---|---|---|
| `CLAUDE.md` | `templates/CLAUDE.md` | Commandes réelles, conventions, zones sensibles. |
| `.claude/settings.json` | `templates/settings.base.json` + règles ci-dessous | Permissions selon les quatre niveaux et le profil. |
| `.claude/lessons.md` | `templates/lessons.md` | Modèle vide ; seulement s'il n'existe pas. |

Rien d'autre en v0.2. Un élément du plan qui relève de la v0.3 (règle, skill, agent, hook) est listé dans le rapport comme « prévu en v0.3 », pas généré.

## Déroulé

1. Relire le plan validé et `.claude/profile.md` : générer **exactement** les lignes du plan.
2. Construire chaque fichier en mémoire (règles ci-dessous).
3. **Fichier existant** : ne jamais l'écraser en silence. Montrer les différences et demander l'accord, fichier par fichier.
   - `CLAUDE.md` existant : proposer de **compléter** (ajouter les sections manquantes) plutôt que de remplacer.
   - `.claude/settings.json` existant : **fusionner** (voir plus bas).
4. Écrire les fichiers acceptés.
5. Faire relire par l'agent `project-forge:reviewer` (sans préciser de modèle), en lui donnant la liste des fichiers écrits, le plan et `.claude/profile.md`. Corriger tant que le verdict est **À CORRIGER** ou **REFUSÉ**, puis relancer la relecture.
6. Rendre à `init` la liste des fichiers écrits, le verdict du `reviewer` et les éléments « prévus en v0.3 ».

## `CLAUDE.md`

- Partir de `templates/CLAUDE.md` ; ne pas recopier son commentaire d'en-tête.
- `{{nom_du_projet}}` : nom du manifeste (`package.json` `name`, `pyproject.toml` `[project] name`…), sinon nom du dossier.
- **Supprimer** toute ligne dont la valeur est `non renseigné` ou `sans objet`, et toute section devenue vide (par exemple, pas de commande de test → pas de section « Avant de terminer une tâche »).
- `{{sensible.fichiers_liste}}` : `, ` suivi des chemins de `[sensible.fichiers]`, ou rien.
- Commandes recopiées exactement, sans en inventer.

## `.claude/settings.json`

Partir de `templates/settings.base.json`, puis appliquer le profil. Une règle déjà présente n'est pas ajoutée deux fois.

| Réponse du profil | Effet |
|---|---|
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
- `[autonomie.skills_externes]` n'a pas d'effet sur `settings.json` en v0.2.

**Hooks de sécurité.** En v0.2, ils sont fournis par le plugin project-forge lui-même (son `hooks/hooks.json`), actifs tant que le plugin est activé ; ils ne sont pas recopiés dans `settings.json`. Le dire dans le rapport final, en rappelant que désactiver le plugin désactive les hooks. La copie des hooks dans `.claude/hooks/` du projet arrive en v0.3.

**Fusion avec un `settings.json` existant.** Garder toutes les clés et règles de l'utilisateur ; ajouter les règles calculées ; si une règle de l'utilisateur contredit une règle fixe (par exemple `allow` sur `Bash(git push --force*)`), ne pas la supprimer d'office : la signaler et demander. Le JSON produit doit rester valide.

## Règles

- Les hooks de sécurité ne sont jamais retirés ni affaiblis.
- Aucune commande, convention ou valeur inventée : sans source, l'élément n'est pas généré.
- Aucun secret dans un fichier généré ; les fichiers sensibles sont cités par leur nom seulement.
- Écrire uniquement dans le projet de l'utilisateur (le hook `confine-to-project` le garantit).
- Ne jamais committer : proposer un message au format Conventional Commits, par exemple `chore: add Claude Code configuration (project-forge)`.

## Interdits

- Générer avant la validation du plan.
- Modifier un `.claude/lessons.md` existant.
- Installer un skill externe (réservé au skill `research`, v0.4).
