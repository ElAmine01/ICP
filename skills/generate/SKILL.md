---
name: generate
description: Génère la configuration Claude Code validée par l'utilisateur (CLAUDE.md, .claude/settings.json, puis règles, skills et agents sur mesure) à partir du plan, de l'analyse et de .claude/profile.md. Utilisé uniquement par le skill init, étape 5, après validation explicite du plan. Disponible à partir de la v0.2 (CLAUDE.md et settings.json) et de la v0.3 (le reste).
allowed-tools: Read, Grep, Glob
---

<!--
  Skill `generate` du plugin project-forge.
  Statut : v0.1 — SQUELETTE. Le déroulé ci-dessous est la spécification des v0.2 et v0.3 ; non actif.
  allowed-tools ne pré-approuve que la lecture : chaque écriture passe par les permissions
  normales et par les hooks du plugin. À partir de la v0.3, l'écriture est déléguée à l'agent
  `generator` (sonnet ; Read, Write, Edit, Glob ; ni Bash ni réseau).
  Modèles : skills/generate/templates/ (profile.md, lessons.md, forge.lock.json).
-->

# Génération (skill `generate`)

## Statut actuel : v0.1 (non disponible)

Si ce skill est invoqué en v0.1 : ne crée, ne modifie et ne supprime aucun fichier. Réponds que la génération arrive en v0.2 (`CLAUDE.md`, `.claude/settings.json`) et en v0.3 (règles, skills, agents), puis arrête-toi.

---

## Prérequis (v0.2+)

- Un plan **validé explicitement** par l'utilisateur (étape 4 de `init`). Sans validation : ne rien générer.
- `.claude/profile.md` à jour (skill `interview`).

## Ce qui est généré

| Version | Fichier | Contenu |
|---|---|---|
| v0.2 | `CLAUDE.md` | Commandes réelles (build, test, lint), conventions, règles du projet — chaque ligne vient de l'analyse ou de l'entretien. |
| v0.2 | `.claude/settings.json` | Permissions classées selon les quatre niveaux (*libre*, *réversible* → `allow` ; *sensible* → `ask` ; *irréversible* → `deny` + hook) et les trois hooks de sécurité. |
| v0.2 | `.claude/lessons.md` | Modèle vide (`templates/lessons.md`). |
| v0.3 | `.claude/rules/`, `.claude/skills/`, `.claude/agents/` | Éléments sur mesure prévus par le plan ; chaque agent fixe son `model` selon sa tâche (`VISION.md`, section 6). |
| v0.3 | `.claude/forge.lock.json` | Ce qui a été installé : provenance, empreintes, verdicts (`templates/forge.lock.json`). |

## Déroulé

1. Relire le plan validé : générer **exactement** ses lignes, rien de plus.
2. Si un fichier cible existe déjà : montrer la différence et demander l'accord avant de le remplacer ; ne jamais écraser en silence.
3. Écrire les fichiers (v0.3 : via l'agent `generator`, lancé sans indiquer de modèle).
4. Faire relire le résultat par l'agent `reviewer` ; corriger tant que le verdict est **À CORRIGER** ou **REFUSÉ**.
5. Rendre à `init` la liste des fichiers écrits et le verdict du `reviewer`.

## Règles

- Les trois hooks de sécurité (`block-destructive`, `protect-secrets`, `confine-to-project`) sont toujours inclus ; ils ne peuvent être ni retirés ni affaiblis.
- Aucune commande, convention ou valeur inventée : sans source, l'élément n'est pas généré.
- Aucun secret dans un fichier généré ; référencer les fichiers sensibles par leur nom seulement.
- Écrire uniquement dans le projet de l'utilisateur (le hook `confine-to-project` le garantit).
- Ne jamais committer : proposer un message au format Conventional Commits.

## Interdits

- Générer avant la validation du plan.
- Modifier `.claude/lessons.md` au-delà du modèle initial.
- Installer un skill externe (réservé au skill `research`, v0.4).
