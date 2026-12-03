<!--
  Modèle d'une règle générée dans .claude/rules/<nom>.md par l'agent generator (v0.3).

  Règles de remplissage :
  - Une règle = un sujet, quelques lignes, propres à CE projet (vraies commandes, vrais chemins).
  - {{source}} : la source de la ligne du plan (« analyse : <chemin> » ou « entretien : [id] »).
    La ligne de justification est obligatoire : scripts/forge_tool.py check la contrôle.
  - paths (facultatif) : motifs de fichiers auxquels la règle s'applique. Sans paths, la règle
    vaut pour tout le projet. Supprimer tout le bloc --- … --- s'il n'y a pas de paths.
  - Pas de consigne de sécurité qui doit toujours s'appliquer : c'est le rôle d'un hook.
  - Aucun secret. Ne pas recopier ce commentaire.
-->
---
paths:
  - "{{motif}}"
---
<!-- project-forge: source = {{source}} -->
# {{titre}}

{{consigne_1}}
{{consigne_2}}
