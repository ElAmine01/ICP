<!--
  Modèle d'un skill généré dans .claude/skills/<nom>/SKILL.md par l'agent generator (v0.3).

  Règles de remplissage :
  - name = nom du dossier (minuscules, chiffres, tirets).
  - description : ce que fait le skill ET quand l'utiliser, en une ou deux phrases : c'est ce
    que Claude lit pour décider de le charger.
  - allowed-tools : lecture (Read, Grep, Glob) et, si le plan le justifie, des commandes précises
    (ex. Bash(npm test *)). Jamais « Bash » seul.
  - disable-model-invocation: true si le skill modifie des fichiers ou lance un processus ;
    supprimer la ligne sinon.
  - {{source}} : source de la ligne du plan. La ligne de justification est obligatoire.
  - Étapes : les vraies commandes et les vrais chemins du projet, recopiés exactement.
  - Aucun secret. Ne pas recopier ce commentaire.
-->
---
name: {{nom}}
description: {{description}}
allowed-tools: Read, Grep, Glob
disable-model-invocation: true
---
<!-- project-forge: source = {{source}} -->
# {{titre}}

## Quand l'utiliser

{{contexte}}

## Étapes

1. {{etape_1}}
2. {{etape_2}}

## Vérifier

- {{verification}}
