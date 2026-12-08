<!--
  Modèle d'un skill de rôle (v0.6), généré dans .claude/skills/<nom>/SKILL.md par l'agent generator
  et préchargé par les agents de l'équipe (champ skills: de leur en-tête, VISION.md, section 7).

  Différences avec skill.md :
  - JAMAIS disable-model-invocation : Claude Code ne pourrait pas précharger le skill, et l'agent
    démarrerait sans lui, sans aucune erreur.
  - Un skill de rôle transmet un savoir (conventions, méthode, outil), il ne lance rien :
    allowed-tools reste limité à la lecture.

  Règles de remplissage :
  - name = nom du dossier, tel que forge_tool.py team le donne : conventions-projet,
    metier-<rôle> ou outils-<id>.
  - description : la couche (conventions, métier, outils) et les rôles qui le préchargent.
  - Court : son contenu entier est injecté à chaque lancement de l'agent. L'essentiel ici, le
    détail dans references/ si besoin.
  - conventions-projet : toujours généré, à partir de l'analyse et de profile.md (commandes,
    style, structure, format de documentation), recopiés exactement.
  - metier-<rôle> et outils-<id> : une pièce externe retenue par l'utilisateur et adaptée par le
    circuit du skill research, sinon généré à partir du besoin décrit par le profil d'équipe.
  - {{source}} : source de la ligne du plan. La ligne de justification est obligatoire.
  - Aucun secret. Ne pas recopier ce commentaire.
-->
---
name: {{nom}}
description: {{description}}
allowed-tools: Read, Grep, Glob
---
<!-- project-forge: source = {{source}} -->
# {{titre}}

## À savoir

- {{point_1}}
- {{point_2}}

## À faire

1. {{pratique_1}}
2. {{pratique_2}}

## À ne pas faire

- {{interdit_1}}
