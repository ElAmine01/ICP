<!--
  Modèle de `.claude/profile.md` — généré dans le projet de l'utilisateur par project-forge.
  Statut : v0.1 — modèle documenté. Rempli par le skill `interview` à partir de la v0.2.

  Rôle : conserver les réponses de l'entretien pour que chaque élément de la configuration
  puisse être justifié (colonne « Source » du plan du skill `init`) et que les exécutions
  suivantes ne reposent pas les mêmes questions.

  Règles :
  - Les identifiants entre crochets (ex. [commandes.test]) sont ceux de skills/interview/questions.md.
    Ne pas les renommer sans mettre à jour les deux fichiers.
  - Champ « Source » : `entretien` (réponse de l'utilisateur) ou `analyse : <chemin>` (constat confirmé).
  - Valeur inconnue : écrire `non renseigné` — ne jamais inventer.
  - Aucun secret dans ce fichier (pas de clé, mot de passe, jeton, URL avec identifiants).
  - Ce fichier est versionné. Il est relu par l'agent `reviewer`.
  - Les placeholders {{…}} sont remplacés par le skill `generate`.
-->

# Profil du projet

| Champ | Valeur |
|---|---|
| Généré par | project-forge {{forge_version}} |
| Date de l'entretien | {{date_iso}} |
| Dernière mise à jour | {{date_iso}} |

## 1. Le projet

| Id | Question | Réponse | Source |
|---|---|---|---|
| [projet.objectif] | À quoi sert ce projet, en une phrase ? | {{projet.objectif}} | {{source}} |
| [projet.type] | Type de projet (web front, web back / API, full-stack, mobile, desktop, CLI, bibliothèque, data / IA, embarqué, jeu, vidéo / 3D, rétro-ingénierie, infra / DevOps, autre) | {{projet.type}} | {{source}} |
| [projet.statut] | Prototype, projet en production, bibliothèque publiée, projet scolaire… ? | {{projet.statut}} | {{source}} |
| [projet.equipe] | Qui travaille sur le dépôt (seul, équipe, contributeurs externes) ? | {{projet.equipe}} | {{source}} |

## 1 bis. Le domaine

| Id | Question | Réponse | Source |
|---|---|---|---|
| [domaine.recherche] | Rechercher ce qui existe déjà pour le domaine (accès réseau, découverte seulement) ? | {{domaine.recherche}} | {{source}} |
| [domaine.references] | Dépôts, outils ou méthodes de référence connus de l'utilisateur | {{domaine.references}} | {{source}} |
| [domaine.outils] | Outils du domaine que l'utilisateur possède ou utilise | {{domaine.outils}} | {{source}} |

## 1 ter. L'équipe

| Id | Question | Réponse | Source |
|---|---|---|---|
| [equipe.profil] | Profil d'équipe de départ (application, roblox, video-blender, retro-ingenierie, aucune) | {{equipe.profil}} | {{source}} |
| [equipe.taille] | Taille de l'équipe (petit, moyen, grand) | {{equipe.taille}} | {{source}} |
| [equipe.fini] | Critère de « fini » d'une tâche, et commande qui le mesure | {{equipe.fini}} | {{source}} |
| [equipe.autonomie] | Niveau d'autonomie de l'équipe (equipe, prudent) | {{equipe.autonomie}} | {{source}} |

## 2. Stack et commandes

| Id | Question | Réponse | Source |
|---|---|---|---|
| [stack.langages] | Langages et frameworks principaux | {{stack.langages}} | {{source}} |
| [commandes.build] | Commande de build | {{commandes.build}} | {{source}} |
| [commandes.test] | Commande pour lancer les tests | {{commandes.test}} | {{source}} |
| [commandes.lint] | Commande de lint / formatage | {{commandes.lint}} | {{source}} |
| [commandes.dev] | Commande pour lancer le projet en local | {{commandes.dev}} | {{source}} |

## 3. Conventions

| Id | Question | Réponse | Source |
|---|---|---|---|
| [git.branche_principale] | Nom de la branche protégée | {{git.branche_principale}} | {{source}} |
| [git.commits] | Format des messages de commit (ex. Conventional Commits) | {{git.commits}} | {{source}} |
| [git.workflow] | Travail par branche + pull request, ou directement sur la branche principale ? | {{git.workflow}} | {{source}} |
| [conventions.langue] | Langue du code, des commentaires et de la documentation | {{conventions.langue}} | {{source}} |
| [conventions.autres] | Autres règles à respecter (style, architecture, nommage) | {{conventions.autres}} | {{source}} |

## 4. Autonomie souhaitée

Les niveaux *libre* et *irréversible* ne sont pas négociables (toujours autorisé / toujours bloqué).
Seuls les niveaux intermédiaires sont ajustables.

| Id | Action | Niveau | Choix de l'utilisateur | Source |
|---|---|---|---|---|
| — | Lire, chercher, lancer les tests | libre | autorisé (fixe) | — |
| [autonomie.edition] | Modifier les fichiers du projet | réversible | {{allow\|ask}} | {{source}} |
| [autonomie.commit] | Commit local, création de branche | réversible | {{allow\|ask}} | {{source}} |
| [autonomie.dependances] | Installer une dépendance | sensible | {{ask\|deny}} | {{source}} |
| [autonomie.reseau] | Accéder au réseau (WebFetch, curl…) | sensible | {{ask\|deny}} | {{source}} |
| [autonomie.push] | `git push` (hors --force) | sensible | {{ask\|deny}} | {{source}} |
| [autonomie.skills_externes] | Rechercher et ajouter des skills externes (catalogues choisis ci-dessous, après vérification) | sensible | {{ask\|deny}} | {{source}} |
| — | push --force, suppression hors git, déploiement, base de production, paiements | irréversible | bloqué (fixe) | — |

## 5. Catalogues de skills

Rempli seulement si `[autonomie.skills_externes]` vaut `ask`. Catalogues choisis **par l'utilisateur** ; Claude n'en ajoute aucun de lui-même.

| Id | Catalogue | URL | Ajouté le | Source |
|---|---|---|---|---|
| [skills.catalogues] | {{catalog_id}} | {{catalog_url}} | {{date_iso}} | entretien |

## 6. Zones sensibles

| Id | Question | Réponse | Source |
|---|---|---|---|
| [sensible.fichiers] | Fichiers ou dossiers à ne jamais lire ni modifier (en plus de `.env*`, clés et identifiants) | {{sensible.fichiers}} | {{source}} |
| [sensible.production] | Le projet a-t-il accès à une production, une base de données réelle ou des paiements ? Par quelles commandes ? | {{sensible.production}} | {{source}} |
| [sensible.deploiement] | Commandes ou scripts de déploiement à bloquer | {{sensible.deploiement}} | {{source}} |

## 7. Questions restées sans réponse

Liste des identifiants non renseignés. Aucun élément de configuration ne peut s'appuyer dessus.

- {{questions_sans_reponse}}

## Historique des modifications

| Date | Id modifié | Ancienne valeur → nouvelle valeur | Motif |
|---|---|---|---|
| {{date_iso}} | — | création | entretien initial |
