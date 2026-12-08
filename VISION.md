# Vision — project-forge

> Une configuration Claude Code sur mesure, justifiée et sûre, pour chaque projet — une application web, un jeu Roblox, de la rétro-ingénierie, des vidéos réalisées avec Blender, ou le plus niche des projets — avec une équipe dédiée prête à travailler.

## 1. Le problème

Configurer Claude Code pour un projet demande aujourd'hui de s'y retrouver parmi des centaines de skills, de hooks, de règles, d'agents et de serveurs MCP. La plupart des utilisateurs copient une configuration trouvée en ligne : trop large, mal adaptée, parfois dangereuse.

## 2. Ce que fait project-forge

project-forge fait ce travail à la place de l'utilisateur :

1. **Analyser** le dépôt : code, fichiers de configuration, historique git.
2. **Interroger** l'utilisateur, uniquement sur ce que l'analyse n'a pas permis de trouver : d'abord le projet lui-même (« des vidéos YouTube avec Blender »), ses outils et son cadre.
3. **Rechercher le domaine** (v0.6) : ce qui existe déjà pour ce type de projet (serveurs MCP, skills, agents, méthodes de travail), rassemblé dans un dossier de domaine (section 5).
4. **Proposer un plan** dans lequel chaque élément est justifié par l'analyse, l'entretien ou le dossier de domaine.
5. **Générer** une configuration sur mesure : `CLAUDE.md`, `.claude/settings.json`, rules, skills, agents et hooks.
6. **Rechercher et adapter** les pièces externes retenues, depuis les catalogues choisis par l'utilisateur, après vérification de sécurité (section 4).
7. **Apprendre** de ses erreurs grâce à un fichier de leçons versionné.
8. **Installer l'équipe du projet** (v0.6) : un chef de projet et des sous-agents spécialisés pour ce domaine, chacun avec son modèle, ses outils, ses skills et ses serveurs MCP (section 7).

project-forge est **général** : il n'est pas réservé au développement logiciel. Une application web, un jeu Roblox, un projet de rétro-ingénierie ou une chaîne de production vidéo avec Blender reçoivent chacun la configuration et l'équipe de leur domaine.

project-forge pose le **squelette Claude Code** du projet, et rien d'autre : il ne produit pas le projet lui-même (code, vidéo, analyse). Le travail se fait ensuite au fil des échanges entre l'utilisateur et le chef de projet, qui fait travailler l'équipe. Pour un nouveau projet (dépôt vide), il n'y a rien à analyser : c'est l'entretien qui pilote.

**Objectif :** que Claude soit le plus autonome possible, sans jamais sacrifier la sécurité, dans un dépôt propre et maintenable.

## 3. Les principes non négociables

### Automatiser ce qui est réversible, verrouiller ce qui ne l'est pas

| Niveau | Exemples | Traitement |
|---|---|---|
| **libre** | lire, chercher, tester | autorisé |
| **réversible** | modifier des fichiers, commit local, créer une branche | autorisé ou soumis à confirmation, selon `.claude/profile.md` |
| **sensible** | installer une dépendance, accéder au réseau, ajouter un skill externe, installer un serveur MCP | toujours soumis à confirmation |
| **irréversible** | `push --force`, suppression hors git, déploiement, base de production, paiements | interdit et bloqué par un hook |

### Des hooks déterministes plutôt que des consignes

Tout ce qui doit toujours s'appliquer passe par un hook testé, jamais par une simple instruction dans un prompt. Une consigne peut être oubliée ou contournée ; un hook `PreToolUse` qui sort en code 2 bloque l'action à chaque fois.

### Le moindre privilège

Chaque agent n'a que les outils dont il a besoin :

| Agent | Modèle | Outils | Rôle |
|---|---|---|---|
| `analyst` | sonnet | `Read`, `Grep`, `Glob`, `Agent` | synthèse de l'analyse ; **seul** agent autorisé à lancer d'autres agents (des `explorer`) |
| `explorer` | haiku | `Read`, `Grep`, `Glob` | inventaire factuel d'une partie du dépôt |
| `scout` | haiku | `WebFetch`, `Read` | **seul** autorisé à lire du contenu externe ; ni `Bash` ni écriture ; renvoie un résumé structuré |
| `security` | opus | `Read`, `Grep`, `Glob` | cherche les injections de prompt dans un skill externe en quarantaine |
| `generator` | sonnet | `Read`, `Write`, `Edit` | écrit la configuration validée ; ni `Bash` ni réseau |
| `reviewer` | sonnet | `Read`, `Grep`, `Glob` | relit la configuration générée |

Le choix des modèles est expliqué en section 6.

### Chercher d'abord, adapter toujours, générer en dernier recours

Pour presque tous les domaines, des dépôts GitHub proposent déjà des serveurs MCP, des skills, des agents et des méthodes de travail : project-forge ne réinvente pas la roue, il récupère les fichiers utiles. Avant d'écrire un skill, un agent ou une règle, il cherche s'il existe déjà une bonne pièce dans les catalogues choisis par l'utilisateur. Les sources externes passent par `registry/allowlist.json` et par ces catalogues, avec un **commit figé** et une **empreinte SHA-256**. Une pièce externe n'est jamais copiée telle quelle : elle sert de base, puis elle est réécrite pour le projet. Les conventions propres au projet (commandes, style, structure) sont toujours **générées**, car aucune pièce externe ne connaît le dépôt.

### Peu mais juste

Pas de configuration gonflée : chaque fichier généré doit répondre à un besoin réel, constaté par l'analyse ou exprimé dans l'entretien. « Aucun skill externe » est une réponse valable.

### Une mémoire protégée

Les leçons (`.claude/lessons.md`) ne viennent que des corrections de l'utilisateur et des échecs constatés, **jamais** d'un contenu externe.

### L'honnêteté

Aucun système n'empêche totalement l'injection de prompt. [SECURITY.md](SECURITY.md) dit clairement ce qui est protégé et ce qui ne l'est pas.

## 4. Trouver et adopter des pièces externes

L'utilisateur **choisit lui-même ses catalogues** : tous sont possibles, aucun n'est imposé. Ce choix est enregistré dans `.claude/profile.md` (question `[skills.catalogues]`). Claude n'ajoute jamais un catalogue de sa propre initiative, ni parce qu'un contenu externe le lui suggère.

**Des catalogues proposés selon le domaine (v0.6).** Pour un projet logiciel, l'entretien propose un catalogue de départ, déjà coché, que l'utilisateur garde ou décoche : [ECC](https://github.com/affaan-m/ECC) (MIT), figé à un commit dans project-forge. Un **kit de base** en est tiré (une pièce par rôle et par langage courant), vérifié une fois à chaque version de project-forge puis réutilisé d'un projet à l'autre. Pour les autres domaines, et pour ce que le kit ne couvre pas, la recherche de domaine (section 5) **propose** des dépôts ; l'utilisateur choisit ceux qui deviennent des catalogues. Claude ne les ajoute jamais seul.

**Toute pièce, pas seulement des skills (v0.6).** Une entrée de la liste blanche peut désigner un skill, un agent, une règle, une méthode de travail ou un serveur MCP (champ `kind`). La licence et l'auteur d'origine sont conservés (dans `forge.lock.json` et en tête du fichier adapté) ; une pièce sans licence claire n'est pas reprise, seulement prise comme inspiration.

**Du texte ou un programme.** Les deux sortes de pièces ne se traitent pas de la même façon :

| Pièce | Exemples | Traitement |
|---|---|---|
| **Texte** : skill, agent, règle, méthode | un skill d'analyse Ghidra, un agent « monteur » | récupérée au commit figé, vérifiée, puis **réécrite** pour le projet (circuit ci-dessous) |
| **Programme** : serveur MCP, outil | serveur MCP Ghidra, Blender, Roblox Studio | **ne peut pas être réécrite** : installée telle quelle, à une version figée, après vérification de l'auteur du dépôt, analyse et accord de l'utilisateur ; seul le rôle qui en a besoin y a accès, en lecture seule quand le serveur le permet |

Un programme piégé s'exécute tel quel sur la machine de l'utilisateur, là où l'adaptation peut neutraliser un texte piégé : un serveur MCP passe donc toujours par l'accord de l'utilisateur, à tous les niveaux d'autonomie.

```
analyse + entretien
  → research    cherche des candidats dans les catalogues choisis (métadonnées seulement, via scout)
  → classement  adéquation au projet > permissions demandées > maintenance > licence > popularité
  → accord      l'utilisateur choisit 1 à 3 candidats à examiner (ou aucun)
  → quarantaine récupération au commit figé, vérification de l'empreinte SHA-256
  → scanners    SkillSpector + filet déterministe de project-forge, bloquants (Unicode caché, base64, curl | sh, Bash, hooks, URL…)
  → security    agent en lecture seule : instructions adressées à l'IA, intentions suspectes
  → adaptation  Claude réécrit le skill pour le projet (commandes, conventions, permissions minimales)
  → reviewer    relit la version adaptée
  → accord      validation finale de l'utilisateur → écriture + .claude/forge.lock.json
```

Trois règles encadrent ce déroulé :

1. **La popularité ne prouve rien.** Étoiles et installations se gonflent ; un nom connu peut être imité (il existe par exemple plusieurs dépôts `GhidraMCP` d'auteurs différents), et un dépôt peut être renommé. Elle ne sert qu'à départager deux candidats équivalents ; c'est le **commit figé** et l'**auteur vérifié** qui identifient une pièce, pas son nom.
2. **Chaque couche ne peut que durcir le verdict.** Si le scanner bloque, aucun agent ne peut débloquer. Un agent IA peut être trompé par le texte qu'il analyse ; c'est pourquoi le scanner déterministe passe en premier et l'utilisateur décide en dernier.
3. **Découvrir n'est pas lire.** La recherche ne récupère que des métadonnées (nom, description, dépôt). Le contenu d'un skill n'est récupéré qu'après l'accord de l'utilisateur, au commit figé.

Le risque d'une pièce dépend aussi du **rôle qui la reçoit** : une pièce destinée à un rôle qui écrit ou exécute (développeur, testeur) passe un seuil plus strict qu'une pièce destinée à un rôle en lecture seule.

## 5. S'adapter à tout type de projet : la recherche de domaine (v0.6)

Quand l'utilisateur expose son projet, project-forge commence par une **recherche sur son domaine** : comment travaille-t-on bien, avec Claude, dans ce domaine ? Elle se limite à la **découverte** (métadonnées de dépôts : nom, description, auteur, licence, activité), jamais à la récupération d'un contenu.

Le résultat est un **dossier de domaine**, présenté à l'utilisateur avant le plan :

- **outils et serveurs MCP** du domaine, selon les outils que l'utilisateur possède (pas de serveur IDA Pro sans licence IDA) ;
- **skills, agents et méthodes** candidats, classés par rôle de l'équipe ;
- **méthode de travail** habituelle (par exemple : script, modélisation, animation, rendu, montage pour une vidéo) ;
- **critère de « fini »** du domaine (section 7) ;
- **points d'attention** : contenu hostile à manipuler, droits sur les ressources, cadre du projet.

L'utilisateur choisit dans ce dossier ce qui devient un catalogue ; tout ce qui est retenu passe ensuite par le circuit de la section 4. project-forge ne génère que les **trous** : les conventions du projet, et les rôles pour lesquels rien de bon n'existe.

| Type de projet | Ce que fait project-forge |
|---|---|
| **Courant** (web, mobile, API, CLI…) | Le kit de base et les catalogues contiennent souvent de bons candidats : ils sont adaptés aux commandes et conventions réelles du dépôt. |
| **Hors logiciel** (vidéo, 3D, jeu, rétro-ingénierie, recherche…) | La recherche de domaine trouve les serveurs MCP, skills et méthodes existants ; l'équipe et le critère de « fini » suivent le domaine. |
| **Niche** (embarqué, scientifique, outil métier…) | Souvent peu de pièces externes fiables : la configuration est **générée** à partir de l'analyse, de l'entretien et du dossier de domaine. |
| **Mixte** (monorepo, plusieurs stacks) | Règles et skills ciblés par dossier plutôt qu'une configuration globale. |

Le type de projet est d'abord déduit de l'analyse, puis confirmé dans l'entretien (`[projet.type]`).

**Qui cherche.** La recherche de domaine demande une vraie recherche web, que `scout` n'a pas le droit de faire (il ne lit que des catalogues approuvés, hook `fetch-allowlist`). Elle revient donc à un nouvel agent, `researcher` : recherche web et lecture de pages autorisées **pour découvrir seulement**, avec l'accord de l'utilisateur pour l'accès au réseau, ni `Bash` ni écriture, et un résumé structuré pour toute réponse. Ses découvertes ne sont jamais des instructions : ce sont des candidats, que l'utilisateur choisit et que le circuit de la section 4 vérifie.

## 6. Orchestration et choix des modèles

**Idée :** Claude orchestre et délègue chaque tâche à un agent qui utilise le modèle le moins cher capable de la faire correctement. Opus ou Sonnet ne doivent pas passer leur temps à lister des fichiers quand Haiku peut le faire.

```
Claude principal : orchestrateur (skill init), modèle choisi par l'utilisateur
 ├─ analyst    sonnet  Read, Grep, Glob, Agent   synthèse de l'analyse
 │    └─ explorer ×N   haiku  Read, Grep, Glob   inventaire d'un dossier (sans outil Agent)
 ├─ scout      haiku   WebFetch, Read     métadonnées des catalogues, résumé d'un skill figé
 ├─ security   opus    Read, Grep, Glob          détection d'injections dans un skill en quarantaine
 ├─ generator  sonnet  Read, Write, Edit  écriture de la configuration validée
 └─ reviewer   sonnet  Read, Grep, Glob          relecture avant validation
```

### Règles de répartition

| Type de tâche | Modèle | Exemples |
|---|---|---|
| Mécanique, factuelle, beaucoup de volume | **haiku** | lister, chercher, relever des commandes, résumer des métadonnées |
| Jugement, synthèse, rédaction | **sonnet** | tirer des conclusions de l'analyse, écrire la configuration, la relire |
| Contenu hostile, enjeu de sécurité | **opus** | analyser un skill externe pour y trouver des injections ; analyser un échantillon suspect (rétro-ingénierie) |
| Architecture, planification, décisions structurantes | **opus** | choisir la stack, découper une mission en tâches (agent `architecte` de l'équipe, v0.6) |
| Dialogue avec l'utilisateur, plan, décisions | **modèle principal** | entretien, plan, validation |

Deux exceptions assumées :
- **`scout` utilise haiku** alors qu'il lit du contenu externe : il n'a aucun pouvoir (ni `Bash`, ni écriture), et tout ce qu'il récupère passe ensuite par le scanner puis par `security`.
- **`security` utilise opus** : un modèle plus faible serait plus facile à piéger. On n'économise pas sur cette étape.

### Quand déléguer

- **Petit dépôt** : pas d'`explorer`. Chaque sous-agent repart de zéro et relit les fichiers ; déléguer coûterait plus que lire directement.
- **Gros dépôt ou monorepo** : `analyst` découpe le dépôt et lance un `explorer` par zone, puis fait la synthèse.
- **Plusieurs explorations indépendantes** : elles sont lancées en parallèle.
- Chaque agent renvoie un **résumé structuré**, jamais le contenu brut des fichiers, pour que le contexte de l'orchestrateur reste léger.

### Ce qui garantit la répartition

Deux comportements de Claude Code empêchent de compter sur de simples consignes :

1. **Le modèle écrit dans l'agent peut être remplacé** par celui que l'orchestrateur indique au lancement. → Le hook **`model-router`** (v0.2) contrôle chaque appel de l'outil `Agent` : il **bloque** le lancement si le type d'agent n'est pas prévu, ou si un autre modèle que celui de la table est demandé. L'orchestrateur relance alors sans préciser de modèle, et c'est celui de l'agent qui s'applique.
2. **On ne peut pas limiter quels agents un sous-agent lance.** → Seul `analyst` reçoit l'outil `Agent`. `model-router` vérifie en plus qui lance quoi : `analyst` ne peut lancer que des `explorer`.

Le modèle principal reste celui que l'utilisateur a choisi : project-forge ne le change pas.

### Dans le projet de l'utilisateur

À partir de la v0.3, les agents générés dans `.claude/agents/` suivent la même logique : chacun reçoit le modèle adapté à sa tâche, et le hook `model-router` peut être installé dans le projet si l'utilisateur le souhaite.

Un sous-agent peut lancer ses propres sous-agents, jusqu'à trois niveaux sous la conversation principale (documentation officielle, *sub-agents*). project-forge s'en sert peu : seuls ceux qui en ont besoin reçoivent l'outil `Agent`.

## 7. L'équipe du projet (v0.6)

project-forge installe dans le projet une équipe de **sous-agents** spécialisés, orchestrés par le Claude principal. L'équipe dépend du **domaine** : une équipe de développement pour une application, une équipe de montage pour des vidéos, une équipe d'analyse pour de la rétro-ingénierie. Seul le chef de projet est toujours le même. Les *Agent Teams* de Claude Code (expérimentales) ne sont pas utilisées pour l'instant : elles n'appliquent pas les `skills` des agents aux coéquipiers, imposent le mode de permission du chef à tous, ne se reprennent pas, et la documentation ne garantit pas que les hooks `PreToolUse` s'appliquent aux coéquipiers. Elles pourront devenir un mode optionnel une fois ce dernier point vérifié par un test.

### Les rôles

Chaque rôle se décrit de la même façon, quel que soit le domaine : **mission, modèle, outils, skills, serveurs MCP, critère de « fini »**. Les rôles suivent la table de répartition de la section 6 (haiku pour l'inventaire, sonnet pour le jugement et la production, opus pour les décisions structurantes et le contenu hostile).

Deux rôles existent dans toutes les équipes :

| Rôle | Modèle | Outils | Ce qu'il fait |
|---|---|---|---|
| **Chef de projet** = le Claude principal | celui de l'utilisateur | lire, `Agent` | parle avec l'utilisateur, découpe le travail, déploie les sous-agents, lit leurs rapports, décide ; **ne produit pas lui-même** |
| **Éclaireur** | haiku | `WebFetch`, `Read` | trouve une pièce manquante dans les catalogues choisis (c'est `scout`, suivi du circuit de la section 4) |

Les autres viennent d'un **profil de départ** par domaine, ajusté par la recherche de domaine et l'entretien :

| Domaine | Équipe de départ |
|---|---|
| **Application** (web, mobile, API) | architecte (opus), explorateur (haiku), développeurs ×N (sonnet, chacun dans sa copie de travail), testeur, relecteur, sécurité (opus) |
| **Jeu Roblox** | game designer, développeur Luau, constructeur de niveaux, testeur de gameplay |
| **Vidéo avec Blender** | scénariste, artiste 3D (serveur MCP Blender), animateur, monteur, relecteur (rythme, cohérence) |
| **Rétro-ingénierie** | analyste binaire (opus : il lit un contenu potentiellement hostile ; serveur MCP Ghidra ou radare2 en lecture seule), explorateur, rédacteur de documentation, développeur d'outils, vérificateur |

La taille de l'équipe suit celle du projet : chef et relecteur pour un petit projet, équipe complète pour un projet moyen, un exécutant spécialisé par zone dans un monorepo.

Que le chef ne produit pas lui-même est d'abord une consigne (skill `chef-de-projet`) : le Claude principal ne peut pas se voir retirer ses outils comme un sous-agent. Pour en faire une garantie, un hook pourra bloquer `Write` et `Edit` dans la session principale pendant une mission.

**Serveurs MCP par rôle.** Seul le rôle qui en a besoin reçoit un serveur MCP : l'artiste 3D a Blender, le scénariste non. Les agents livrés par un plugin ignorent le champ `mcpServers` (documentation officielle) ; les agents générés dans `.claude/agents/` du projet ne sont pas des agents de plugin, mais leur prise en charge de `mcpServers` est **à vérifier** avant la conception.

### Des skills par rôle

Chaque agent **précharge** ses skills (champ `skills:` de son en-tête), en trois couches :

| Couche | Exemple | Origine |
|---|---|---|
| Métier du rôle | test-master, montage vidéo, analyse Ghidra, façon de coder | cherchée (kit de base, catalogues du domaine) |
| Outils et langage | python, Luau, API Python de Blender, scripts Ghidra | cherchée |
| Conventions du projet | commandes, style, structure du dépôt, format de documentation | toujours générée |

Un skill d'outil ou de langage est partagé par plusieurs rôles (une seule copie, une seule entrée dans `forge.lock.json`). Un seul skill par couche et par rôle, pour éviter les consignes contradictoires. Les skills restent courts : l'essentiel dans `SKILL.md`, le détail dans `references/`, car un skill préchargé coûte du contexte à chaque lancement. Le chef charge son propre skill, `chef-de-projet`, par la commande `/mission`.

### La boucle de travail

```
Utilisateur ─► Chef ─► Rôle de planification (plan) ─► Utilisateur valide le plan
                │
                ├─► Exécutant A ─┐
                ├─► Exécutant B ─┼─► Vérification du critère de « fini » ─► Relecture
                │                │
                ◄─── rapports ───┘   le chef décide : corriger, relancer, chercher une pièce
                │
                └─► Livraison (PR, rendu, rapport) ─► l'utilisateur valide
```

Pour une application, c'est architecte → développeurs → testeur → relecteur → PR ; pour une vidéo, scénariste → artiste 3D et animateur → rendu → monteur → relecteur.

- **Les briefs** du chef suivent un format fixe : tâche, cible, format de sortie, contraintes, entrées, contexte, public, critères de réussite, exemples (inspiré de [prompt-master](https://github.com/nidhinjs/prompt-master)).
- **Les rapports** des sous-agents aussi : statut, fichiers touchés, vérifications faites, blocages, et une case **« décision demandée »**. Les exécutants ne lancent personne : ils remontent au chef, qui décide.
- **Garde-fous** : trois tentatives au plus par tâche, puis le chef s'arrête et résume ce qui a été essayé ; un budget de sous-agents annoncé en début de mission ; une tâche n'est « finie » que si son critère est rempli, vérifié par un hook quand le critère se mesure par une commande ; chaque échec constaté alimente `lessons.md`.
- **Quand chercher une pièce** : à l'installation (selon le domaine et les outils), quand un rôle signale un manque, ou quand un même échec se répète.

### Un critère de « fini » par domaine

« Les tests passent » ne vaut que pour du code. Le critère est défini avec l'utilisateur pendant l'entretien, et mesuré par une commande chaque fois que c'est possible :

| Domaine | Critère de « fini » |
|---|---|
| Application | les tests et le linter passent |
| Jeu Roblox | le script passe le linter Luau ; le test de gameplay prévu est joué |
| Vidéo avec Blender | le rendu se termine sans erreur ; durée et format respectés |
| Rétro-ingénierie | chaque fonction analysée est renommée et documentée avec son adresse ; chaque affirmation cite sa preuve dans le binaire |

### Le contenu hostile du domaine

Certains domaines manipulent un contenu qui peut être hostile, comme les skills externes : un échantillon en rétro-ingénierie, un fichier suspect, une ressource téléchargée. Il est traité comme la quarantaine de la section 4 : rangé dans une zone dédiée (par exemple `samples/`), **jamais exécuté** (seulement analysé de façon statique), et lu par un rôle en opus, plus difficile à manipuler par un texte piégé (chaînes d'un binaire adressées à l'IA, par exemple). Les hooks qui bloquent l'exécution dans cette zone sont à concevoir avec la v0.6.

L'entretien demande aussi le **cadre du projet** quand le domaine le justifie (analyse de sécurité, interopérabilité, CTF, binaires de l'utilisateur ; droits sur les musiques et les ressources d'une vidéo). project-forge ne juge pas : il note le cadre dans le profil et adapte la configuration (par exemple, une machine virtuelle isolée recommandée pour l'analyse de logiciels malveillants).

### Le niveau d'autonomie

Réglé dans `.claude/profile.md`. Par défaut : **Équipe**.

| Action | Qui | Accord de l'utilisateur |
|---|---|---|
| Découper, déployer les sous-agents | chef | non |
| Plan | rôle de planification (architecte, scénariste…) | **oui** |
| Production réversible (branche, code, fichiers, commits locaux) | exécutants | non |
| Vérification du critère de « fini » | vérificateur, testeur | non |
| Relecture | relecteur, sécurité | non |
| Correction après échec (3 tentatives) | chef → exécutant | non |
| Pièce externe ou dépendance | éclaireur trouve, chef propose | **oui** |
| Serveur MCP | chef propose | **oui**, à tous les niveaux |
| Livraison (PR, publication, envoi) | chef | **oui** |
| Irréversible (`push --force`, déploiement…) | personne | bloqué par les hooks |

Deux autres niveaux : **Prudent** (chaque modification est soumise à l'utilisateur) et **Autonome** (s'y ajoute l'adoption sans accord d'une pièce externe **de texte** qui passe tous les contrôles et ne demande ni `Bash`, ni hooks, ni réseau ; jamais un serveur MCP). L'irréversible reste bloqué à tous les niveaux.

### Le suivi

Pas de tableau de bord à développer : l'interface de Claude Code (application ou CLI) suffit pour suivre les sous-agents en cours.

## 8. Ce que project-forge n'est pas

- Pas un producteur du projet : il configure Claude Code ; le code, la vidéo ou l'analyse se construisent ensuite avec l'équipe.
- Pas une usine à réinventer : ce qui existe déjà et tient la vérification est repris, pas réécrit de zéro.
- Pas un gestionnaire de paquets de skills : il ne synchronise rien en arrière-plan.
- Pas une garantie de sécurité absolue : il réduit les risques et les rend visibles.
- Pas un remplaçant du jugement de l'utilisateur : toute action sensible ou irréversible lui revient.

## 9. Feuille de route

| Version | Contenu |
|---|---|
| **v0.1** | Socle de sécurité : trois hooks, tests, CI, documentation, squelettes des agents (dont l'organisation par modèle). |
| v0.2 | Skills `init` et `interview`, agents `analyst` et `explorer`, hook `model-router` et ses tests, génération de `CLAUDE.md` et `settings.json`. |
| v0.3 | Agent `generator`, génération de skills, de règles et d'agents sur mesure (avec le modèle adapté à chaque tâche). |
| v0.4 | Skill `research`, agents `scout` et `security`, liste blanche, scanner déterministe (ou intégration d'un scanner existant), quarantaine et adaptation. |
| v0.5 | `lessons.md`, journal des actions sensibles, commande `audit`. |
| v0.6 | Équipe du projet : recherche de domaine (agent `researcher`, dossier de domaine), profils d'équipe par domaine, rôles spécialisés et leurs skills préchargés, skill `chef-de-projet` et commande `/mission`, critère de « fini » par domaine, niveaux d'autonomie, catalogue ECC proposé par défaut pour le logiciel et kit de base, pièces de texte de tout type dans la liste blanche (`kind`). |
| v0.7 | Serveurs MCP : pièce de type `mcp-server` (version figée, auteur vérifié, analyse, accord), attribution par rôle, zone de contenu hostile du domaine et hooks associés. |

Voir aussi : [README.md](README.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)
