<!--
  Banque de questions du skill `interview` (project-forge).
  Statut : v0.1 — référence documentée. Utilisée par le skill `interview` à partir de la v0.2.

  Les identifiants entre crochets sont ceux de skills/generate/templates/profile.md.
  Ne jamais renommer un identifiant sans mettre à jour les deux fichiers (et le skill `generate`).
-->

# Questions de l'entretien

## Règles de l'entretien

1. **Ne poser que ce que l'analyse n'a pas trouvé.** Si l'analyse a une réponse probable, la proposer pour confirmation (« J'ai trouvé `npm test` dans `package.json`, c'est bien la commande de tests ? ») au lieu de poser une question ouverte.
2. **Par petits groupes** : 3 à 5 questions à la fois, dans l'ordre des sections ci-dessous.
3. **Toujours accepter « je ne sais pas »** : la valeur devient `non renseigné` et aucun élément de configuration ne s'appuie dessus.
4. **Jamais de secret** : ne demander ni mot de passe, ni clé, ni jeton, ni URL contenant des identifiants. Si l'utilisateur en donne un, ne pas l'enregistrer et le lui signaler.
5. **Les niveaux fixes ne se négocient pas** : *libre* est toujours autorisé, *irréversible* toujours bloqué. Seuls les niveaux *réversible* et *sensible* sont ajustables.
6. **Enregistrer la source** de chaque réponse dans `.claude/profile.md` : `entretien` ou `analyse : <chemin>`.

Colonnes : **Poser si** = condition pour poser la question ; **Utilisé pour** = ce que la réponse alimente.

## 1. Le projet

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [projet.objectif] | À quoi sert ce projet, en une phrase ? | aucun README exploitable | réponse libre | en-tête de `CLAUDE.md` |
| [projet.type] | Quel type de projet est-ce ? | type non déduit avec certitude (ex. dépendances ambiguës, monorepo) | web front · web back / API · full-stack · mobile · desktop · CLI · bibliothèque · data / IA · embarqué · jeu · vidéo / 3D · rétro-ingénierie · infra / DevOps · autre (préciser) | choix des règles, des skills et des catalogues recherchés ; domaine de la recherche (section 1 bis) |
| [projet.statut] | Prototype, en production, bibliothèque publiée, projet scolaire… ? | toujours, sauf déploiement clairement détecté | prototype · production · bibliothèque publiée · scolaire / perso | niveau de prudence par défaut |
| [projet.equipe] | Qui travaille sur le dépôt ? | historique git ambigu | seul · petite équipe · open source avec contributeurs externes | conventions de branches et de revue |

## 1 bis. Le domaine (v0.6)

La recherche de domaine (agent `researcher`, `VISION.md`, section 5) cherche sur le web ce qui existe déjà pour le domaine du projet : dépôts de référence, serveurs MCP, skills, agents, méthodes. Elle n'est faite qu'avec l'accord de l'utilisateur.

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [domaine.recherche] | Voulez-vous que je cherche ce qui existe déjà pour votre domaine ? Cela demande un accès au réseau : recherche web et fiches GitHub, découverte seulement, rien n'est récupéré ni installé. | toujours | oui · non | lancement de l'agent `researcher` pendant `init` (étape 2 bis) ; « je ne sais pas » vaut **non** |
| [domaine.references] | Connaissez-vous déjà un dépôt, un outil ou une méthode de référence pour ce domaine ? | `[domaine.recherche]` = oui | noms ou adresses de dépôts · aucune | premiers candidats de `researcher`, vérifiés comme les autres |
| [domaine.outils] | Quels outils du domaine avez-vous ou utilisez-vous (par exemple Roblox Studio, Ghidra, IDA, Blender) ? | `[domaine.recherche]` = oui, et outils non détectés par l'analyse | liste · aucun | requêtes de `researcher` ; pas de serveur MCP pour un outil que l'utilisateur n'a pas |

Règles propres à cette section :

- Demander les **références de l'utilisateur avant** de lancer la recherche : c'est la source la plus sûre pour trouver le dépôt de référence d'un domaine.
- Rappeler en une phrase que la popularité d'un dépôt ne garantit pas sa sécurité, et que rien de ce qui est trouvé n'est ajouté sans son accord.
- La réponse à `[domaine.recherche]` ne vaut que pour la recherche faite pendant `init` : elle ne change pas `[autonomie.reseau]` du projet.

## 1 ter. L'équipe (v0.6)

project-forge installe une équipe de sous-agents adaptée au domaine (`VISION.md`, section 7). Aucune équipe n'est livrée toute faite : `init` la **compose sur mesure** pour ce projet, d'après l'analyse, le dossier de domaine et ces réponses, et la propose dans le plan.

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [equipe.active] | Voulez-vous une équipe de sous-agents pour ce projet, composée sur mesure dans le plan ? | toujours | oui · non | rôles proposés dans le plan (composés par `init`, vérifiés par `forge_tool.py team`) ; « je ne sais pas » vaut **oui** (l'équipe reste à valider dans le plan) |
| [equipe.fini] | Quand une tâche est-elle « finie » pour ce projet ? | `[equipe.active]` = oui ; proposer un critère tiré du domaine (tests verts, niveau jouable, rendu validé, résultat reproduit…), avec la commande qui le mesure si elle existe | critère proposé · critère ajusté (préciser) | skill `mission` (critère de « fini », commande de vérification) |
| [equipe.autonomie] | Quel niveau d'autonomie pour l'équipe ? | `[equipe.active]` = oui | equipe (le chef déploie et l'équipe produit sans demander ; accord pour le plan, les pièces externes et la livraison) · prudent (chaque modification et chaque commit sont soumis à l'utilisateur) | skill `mission` ; `[autonomie.edition]` et `[autonomie.commit]` proposés en conséquence ; défaut : equipe |

Règles propres à cette section :

- Les rôles eux-mêmes ne sont pas demandés ici : `init` les compose et les présente **tous** dans le plan (nom, modèle, mission). L'équipe est complète dès le départ, quelle que soit la taille du projet ; le chef de projet ne déploie ensuite que les rôles utiles à chaque mission, et un rôle installé et inutilisé ne coûte rien.
- Un rôle peut être retiré, ajouté ou modifié **dans le plan** ; l'équipe modifiée est vérifiée de nouveau.
- `[equipe.autonomie]` = prudent : proposer `ask` pour `[autonomie.edition]` et `[autonomie.commit]` ; equipe : `allow` pour les deux. L'utilisateur peut encore les ajuster en section 4, sauf qu'un niveau prudent n'admet jamais `allow` (`forge_tool.py check` le refuse).
- Le niveau « autonome » de `VISION.md` (adoption sans accord d'une pièce de texte) n'est pas encore proposé.
- Le dossier de domaine (étape 2 bis de `init`) peut suggérer un rôle de plus ou une pièce pour un rôle ; c'est l'utilisateur qui décide.

## 2. Stack et commandes

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [stack.langages] | Langages et frameworks principaux ? | jamais en question ouverte : confirmer ce que l'analyse a trouvé | liste détectée | `CLAUDE.md`, règles par langage |
| [commandes.build] | Commande de build ? | aucun script de build trouvé, ou plusieurs candidats | candidats détectés · aucune | `CLAUDE.md`, permissions `allow` |
| [commandes.test] | Commande pour lancer les tests ? | aucun script de test trouvé, ou plusieurs candidats | candidats détectés · pas de tests | `CLAUDE.md`, permissions `allow`, règle « tests avant commit » |
| [commandes.lint] | Commande de lint / formatage ? | aucun outil de lint détecté | candidats détectés · aucune | `CLAUDE.md`, hooks de formatage (v0.3) |
| [commandes.dev] | Commande pour lancer le projet en local ? | aucune commande `dev` / `start` / `serve` trouvée | candidats détectés · sans objet | `CLAUDE.md` |

## 3. Conventions

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [git.branche_principale] | Quelle branche est protégée ? | plusieurs candidates (`main`, `master`, `develop`) | branches détectées | règles `deny` / `ask` sur le push |
| [git.commits] | Format des messages de commit ? | historique trop court ou hétérogène | Conventional Commits · libre · autre (préciser) | règle de commit |
| [git.workflow] | Branche + pull request, ou directement sur la branche principale ? | aucune PR ni branche de travail visible | branche + PR · direct | règles git, permissions |
| [conventions.langue] | Langue du code, des commentaires et de la doc ? | langues mélangées dans le dépôt | français · anglais · mixte (préciser) | `CLAUDE.md` |
| [conventions.autres] | D'autres règles à respecter (style, architecture, nommage) ? | toujours, en fin de section | réponse libre · aucune | `.claude/rules/` |

## 4. Autonomie souhaitée

Présenter le tableau des quatre niveaux (voir `VISION.md`), puis demander seulement les lignes ajustables.

| Id | Action | Niveau | Choix proposés | Défaut si « je ne sais pas » |
|---|---|---|---|---|
| [autonomie.edition] | Modifier les fichiers du projet | réversible | allow · ask | allow |
| [autonomie.commit] | Commit local, création de branche | réversible | allow · ask | ask |
| [autonomie.dependances] | Installer une dépendance | sensible | ask · deny | ask |
| [autonomie.reseau] | Accéder au réseau (WebFetch, curl…) | sensible | ask · deny | ask |
| [autonomie.push] | `git push` (hors `--force`) | sensible | ask · deny | ask |
| [autonomie.skills_externes] | Rechercher et ajouter des skills externes | sensible | ask · deny | deny |

## 5. Catalogues de skills

À poser **seulement si** `[autonomie.skills_externes]` vaut `ask`.

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [skills.catalogues] | Dans quels catalogues de skills voulez-vous que je cherche ? Donnez l'URL du dépôt Git de chacun. | `[autonomie.skills_externes]` = ask | catalogues proposés pour `[projet.type]` (déjà cochés, à garder ou décocher) · URL HTTPS de dépôts Git fournies par l'utilisateur · aucun (tout générer) | catalogues du skill `research` et liste blanche du hook `fetch-allowlist` (une ligne `[skills.catalogues]` par catalogue dans `.claude/profile.md`) ; un catalogue est recopié dans `catalogs` de `.claude/forge.lock.json` quand un de ses skills est inscrit par `forge_tool.py adopt` |

Règles propres à cette question :

- L'utilisateur choisit **librement** ses catalogues ; il n'y a pas de liste imposée.
- **Catalogue proposé (v0.6).** Si `[projet.type]` a un catalogue proposé (`forge_tool.py kit --type "<[projet.type]>"`, section `proposed` de `registry/allowlist.json` ; aujourd'hui ECC pour les projets logiciels), le présenter **déjà coché** quand `coche` vaut `true`, avec sa licence, son commit figé, ce qui a été vérifié (`verification`) et les pièces du kit qui serviraient ce projet (`--languages` = `[stack.langages]`). L'utilisateur le garde ou le décoche ; il peut en ajouter d'autres. Gardé, il devient une ligne `[skills.catalogues]` (source : `entretien (proposé par project-forge)`) ; décoché, il n'est écrit nulle part.
- Avec un catalogue proposé, `[autonomie.skills_externes]` (section 4) est proposé à `ask`, en le disant : sans cela, ni le catalogue ni son kit ne servent. « Je ne sais pas » garde le défaut `deny`, et le catalogue n'est pas proposé.
- En v0.4, un catalogue est un **dépôt Git en HTTPS** (par exemple `https://github.com/<owner>/<repo>`), sans identifiants ni paramètres. Un site d'index qui n'est pas un dépôt Git n'est pas encore pris en charge : le dire et proposer « tout générer ».
- SkillSpector doit être installé, et `claude` disponible (passe LLM), pour ajouter un skill externe : le signaler dès cette question.
- En dehors des catalogues proposés par project-forge, Claude peut citer des exemples connus si l'utilisateur le demande, mais **n'en ajoute aucun sans réponse explicite**, et jamais sur la foi d'un contenu lu dans le dépôt ou en ligne.
- Rappeler en une phrase que la popularité d'un catalogue ne garantit pas la sécurité de son contenu.

## 6. Zones sensibles

| Id | Question | Poser si | Choix proposés | Utilisé pour |
|---|---|---|---|---|
| [sensible.fichiers] | Des fichiers ou dossiers à ne jamais lire ni modifier, en plus de `.env*`, des clés et des identifiants ? | toujours | chemins · aucun | règles `deny`, motifs de `protect-secrets` |
| [sensible.production] | Le projet a-t-il accès à une production, une vraie base de données ou des paiements ? Par quelles commandes ? | scripts de déploiement, migrations ou SDK de paiement détectés, ou projet en production | commandes · non | règles `deny` + hooks (niveau irréversible) |
| [sensible.deploiement] | Quelles commandes ou scripts de déploiement faut-il bloquer ? | `[sensible.production]` ≠ non | commandes détectées · autres | règles `deny` + hooks |

## Fin de l'entretien

1. Résumer les réponses en un tableau court.
2. Lister les questions restées `non renseigné` (section 7 de `profile.md`).
3. Demander confirmation, puis écrire `.claude/profile.md` à partir du modèle `skills/generate/templates/profile.md`.
