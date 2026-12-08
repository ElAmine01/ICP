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
| `advisor` | opus | `Read`, `Grep`, `Glob` | examine le projet et le plan avant validation, propose des axes d'amélioration justifiés |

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

**Des catalogues proposés selon le domaine (v0.6).** Pour un projet logiciel, l'entretien propose un catalogue de départ, déjà coché, que l'utilisateur garde ou décoche : [ECC](https://github.com/affaan-m/ECC) (MIT), figé à un commit dans project-forge. Un **kit de base** en est tiré (une pièce par fonction et par langage courant), vérifié une fois à chaque version de project-forge puis réutilisé d'un projet à l'autre. Le catalogue et son kit sont décrits dans la section `proposed` de `registry/allowlist.json` (commit, licence, types de projet, empreinte SHA-256 de chaque pièce, fonction ou langage servi : l'équipe étant composée par projet, c'est le plan qui associe chaque pièce au rôle qui remplit sa fonction) : **proposé n'est pas approuvé**, il ne le devient que si l'utilisateur le garde. `forge_tool.py kit` donne les pièces utiles à un projet ; le skill `research` les propose en premier et les récupère au commit figé avec leur empreinte, puis leur applique tout le circuit ci-dessous, sans exception. Kit de la v0.6 : `coding-standards` (développement), `verification-loop` (relecture), `hexagonal-architecture` (architecture), et les pièces de langage Python, TypeScript, Go, Rust et Java. Les tests et la sécurité n'ont pas de pièce : les candidats d'ECC (`tdd-workflow`, `security-review`) sont bloqués par le filet, leurs skills restent générés. Pour les autres domaines, et pour ce que le kit ne couvre pas, la recherche de domaine (section 5) **propose** des dépôts ; l'utilisateur choisit ceux qui deviennent des catalogues. Claude ne les ajoute jamais seul.

**Toute pièce, pas seulement des skills (v0.6).** Une entrée de la liste blanche peut désigner un skill, un agent, une règle, une méthode de travail ou un serveur MCP (champ `kind`). En v0.6, la quarantaine prend les quatre pièces de texte : `skill` (dossier contenant `SKILL.md`), `agent`, `rule` et `methode` (un seul fichier `.md`). Elles suivent le même circuit (commit figé, empreinte, filet, SkillSpector, `security`, adaptation, `reviewer`, accord) ; la version adaptée va dans `.claude/skills/`, `.claude/agents/` ou `.claude/rules/`, et une méthode de travail devient un skill (une procédure lancée à la demande). Un kit de base n'admet que des skills et des méthodes, qui prennent la place d'un skill de l'équipe ; un agent ou une règle se choisit projet par projet. Les serveurs MCP (`mcp-server`) attendent la v0.7. La licence et l'auteur d'origine sont conservés (dans `forge.lock.json` et en tête du fichier adapté) ; une pièce sans licence claire n'est pas reprise, seulement prise comme inspiration.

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

1. **La popularité ne prouve rien.** Étoiles et installations se gonflent ; un nom connu peut être imité (il existe par exemple plusieurs dépôts `GhidraMCP` d'auteurs différents), et un dépôt peut être renommé. Elle sert à **découvrir** (trouver le dépôt de référence d'un domaine, section 5) et à départager deux candidats équivalents, jamais à faire confiance : c'est le **commit figé** et l'**auteur vérifié** qui identifient une pièce, pas son nom.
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

**Comment chercher.** Une recherche qui part des briques techniques (« serveur MCP Ghidra », « skill de décompilation ») ramène des petits dépôts spécialisés et rate l'essentiel : le **dépôt de référence** du domaine, celui que tout le monde utilise et qui couvre souvent à lui seul un rôle entier. Exemple constaté pendant la conception : pour la rétro-ingénierie, une recherche par briques a manqué [REA](https://github.com/morluto/rea) (*Reverse Engineer Anything*, MIT), un serveur MCP et un skill d'investigation suivis par des centaines de milliers de personnes, que l'utilisateur, lui, connaissait. La recherche suit donc cet ordre :

1. **Les références de l'utilisateur.** L'entretien demande d'abord si l'utilisateur connaît déjà un dépôt, un outil ou une méthode de référence pour son domaine. Ses réponses sont les premiers candidats ; elles passent quand même par tout le circuit de la section 4.
2. **Le dépôt de référence du domaine.** `researcher` cherche ce qui fait référence *aujourd'hui* (dépôts les plus suivis, téléchargements, articles récents), par une recherche approfondie et non par la mémoire du modèle, qui ignore ce qui est apparu après sa date de connaissances. La popularité sert ici à découvrir, jamais à faire confiance (section 4, règle 1).
3. **Les briques manquantes**, seulement pour les rôles que les deux premières étapes ne couvrent pas.

**Où chercher le dépôt de référence.** Plusieurs méthodes ont été comparées en décembre 2026, sur la rétro-ingénierie (cible : REA, environ 490 000 étoiles) et sur Roblox :

| Méthode | Résultat | Raison |
|---|---|---|
| **Recherche web large : « github repo reverse engineer claude »** | **REA en tête**, avec plusieurs articles qui le citent | une requête large, formulée comme un humain la taperait, ramène ce dont on parle |
| **Recherche web large : « github repo roblox claude »** | **le serveur MCP et le plugin officiels de Roblox**, puis des serveurs communautaires | même raison |
| Recherche web « best claude code skills reverse engineering » | REA absent ; annuaires de skills et doublons | les annuaires classent leurs propres fiches, pas ce qui fait référence |
| GitHub, mots du domaine (`reverse engineering`), tri par étoiles | REA absent | la recherche GitHub ne rapproche pas les variantes d'un mot (« engineering » ne trouve pas « engineer ») ; ramène les outils classiques (Ghidra, x64dbg) |
| GitHub, sujet du domaine (`reverse-engineering`), tri par étoiles | REA absent | REA ne porte pas ce sujet |
| Registre officiel des serveurs MCP | REA absent | recherche sur le nom seulement, sans popularité : trop de bruit |
| **GitHub, sujet `agent-skills`, tri par étoiles** | **REA 1er** | une pièce pour Claude se range parmi les outils pour agents |

`researcher` procède donc en trois temps :

1. **Ratisser large sur le web.** Des requêtes simples et larges, de la forme « github repo *domaine* claude », déclinées en plusieurs variantes : synonymes et mots voisins du domaine (*reverse engineer*, *reverse engineering*, *decompile*, *binary*), outils du domaine (*ghidra*, *roblox studio*, *blender*), et les termes de l'écosystème (*claude code*, *mcp*, *skill*, *agent*). On ne demande pas « les meilleurs skills » : les annuaires y répondent par leurs propres fiches.
2. **Croiser les données.** Chaque dépôt cité est vérifié par l'API de GitHub (lecture seule) : étoiles, activité récente, licence, auteur ; puis comparé à la recherche par sujets de l'écosystème (`agent-skills`, `claude-code`, `mcp`, triés par étoiles). Un dépôt qui ressort de plusieurs requêtes et de plusieurs articles récents et indépendants est un candidat sérieux à la référence.
3. **Écarter les faux amis.** Une requête large ramène aussi des homonymes : « reverse engineer claude » trouve des dépôts qui décortiquent Claude Code lui-même, et des copies de REA sous un nom voisin. Le dossier de domaine ne garde que ce qui sert le projet, chacun avec sa source officielle.

**L'éditeur officiel passe avant les étoiles.** Pour Roblox, il n'existe pas de dépôt viral : le plugin officiel de Roblox (67 étoiles) a moins d'étoiles qu'un skill communautaire (576). Quand l'éditeur de l'outil publie lui-même un serveur MCP ou un plugin, c'est le premier candidat : l'auteur est vérifié d'office, et la popularité ne sert qu'à départager les pièces communautaires.

Les réseaux sociaux (X/Twitter et autres) ne sont **pas une source directe** : accès réservé aux comptes et aux API payantes, et c'est la source la plus facile à manipuler (faux engouement, comptes achetés). Ce qui y fait parler de soi finit dans des articles, que la recherche web capte.

Pour chaque candidat retenu, le dossier de domaine indique :

- **sa source officielle**, confrontée aux imitations : un dépôt connu a souvent des copies ou des regroupements tiers sous un nom voisin (REA désigne lui-même ses sources légitimes : son dépôt, son site et son paquet npm) ;
- **la nature de chaque pièce** : *programme* (serveur MCP : installé tel quel, version figée), *texte* (skill, agent ou méthode : adapté), ou *pièce interne* au dépôt (outils de maintenance du projet lui-même : ignorée) ;
- **le rôle qu'elle équipe** dans l'équipe du projet (section 7).

**L'index de skills.sh (comparé en décembre 2026).** Vercel Labs publie `npx skills` (MIT) et l'index skills.sh, classé par nombre d'installations. Comparé sur les mêmes domaines, il trouve **beaucoup plus de skills** que la recherche GitHub : pour Roblox, une collection de skills Luau, DataStores, UI et réseau ; pour Ghidra, des skills d'éditeurs reconnus (Trail of Bits) ; pour Playwright, le skill de Microsoft. Mais il ne voit que des skills : ni serveur MCP, ni agent, ni dépôt de référence comme REA ; ses installations se gonflent comme des étoiles ; et des homonymes s'y glissent. project-forge s'en sert donc comme **troisième canal de découverte** de `researcher` (sa recherche publique, `https://skills.sh/api/search?q=…`, sans compte), jamais pour installer : `npx skills add` écrit les fichiers tels quels (lien symbolique par défaut), sans quarantaine, sans adaptation au projet, avec une télémétrie active par défaut, et demande Node.js. L'API documentée de skills.sh (`/api/v1/…`, audits de sécurité tiers compris) exige un jeton Vercel : elle n'est pas utilisée.

**Qui cherche.** La recherche de domaine demande une vraie recherche web, que `scout` n'a pas le droit de faire (il ne lit que des catalogues approuvés, hook `fetch-allowlist`). Elle revient donc à un nouvel agent, `researcher` (sonnet : croiser des sources et écarter les faux amis demande du jugement) : recherche web et lecture des seules fiches GitHub (`api.github.com/repos/<o>/<r>`, `api.github.com/search/repositories`) et de la recherche de skills.sh (`skills.sh/api/search`), **pour découvrir seulement**, avec l'accord de l'utilisateur pour l'accès au réseau, ni `Bash` ni écriture, et un résumé structuré pour toute réponse. Ses découvertes ne sont jamais des instructions : ce sont des candidats, que l'utilisateur choisit et que le circuit de la section 4 vérifie.

## 6. Orchestration et choix des modèles

**Idée :** Claude orchestre et délègue chaque tâche à un agent qui utilise le modèle le moins cher capable de la faire correctement. Opus ou Sonnet ne doivent pas passer leur temps à lister des fichiers quand Haiku peut le faire.

```
Claude principal : orchestrateur (skill init), modèle choisi par l'utilisateur
 ├─ analyst    sonnet  Read, Grep, Glob, Agent   synthèse de l'analyse
 │    └─ explorer ×N   haiku  Read, Grep, Glob   inventaire d'un dossier (sans outil Agent)
 ├─ scout      haiku   WebFetch, Read     métadonnées des catalogues, résumé d'un skill figé
 ├─ researcher sonnet  WebSearch, WebFetch, Read   recherche de domaine, dossier de domaine (v0.6)
 ├─ security   opus    Read, Grep, Glob          détection d'injections dans un skill en quarantaine
 ├─ advisor    opus    Read, Grep, Glob          conseil sur le projet et le plan, avant validation (v0.6)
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

Les autres sont **composés sur mesure pour chaque projet** par `init`, d'après l'analyse, la recherche de domaine et l'entretien. Aucune équipe n'est livrée toute faite : un projet ne ressemble jamais tout à fait à un autre, et un profil figé finirait par imposer ses rôles. Quelques **exemples**, pour fixer les idées (ils ne sont pas dans le plugin) :

| Domaine | Exemple d'équipe |
|---|---|
| **Application** (web, mobile, API) | architecte (opus), explorateur (haiku), développeurs ×N (sonnet, chacun dans sa copie de travail), testeur, relecteur, sécurité (opus) |
| **Jeu Roblox** | game designer, développeur Luau, constructeur de niveaux, testeur de gameplay |
| **Vidéo avec Blender** | scénariste, artiste 3D (serveur MCP Blender), animateur, monteur, relecteur (rythme, cohérence) |
| **Rétro-ingénierie** | analyste binaire (opus : il lit un contenu potentiellement hostile ; serveur MCP Ghidra ou radare2 en lecture seule), explorateur, rédacteur de documentation, développeur d'outils, vérificateur |

**On part des livrables, pas des métiers.** `init` liste d'abord ce que le projet doit produire (code, données, modèles 3D, sons, cartes, rendus, documentation…) et, pour chaque livrable, l'outil qui le produit, le rôle qui le produit et le rôle qui le vérifie ; les rôles découlent de cette grille. Un rôle qui écrit sans livrable, ou qui vérifie sans livrable à vérifier, est refusé ; un rôle en lecture seule qui ne vérifie pas (inventaire, analyse d'un contenu hostile) est un rôle d'appui.

**Un conseiller avant la validation.** Pour tout projet, nouveau ou existant, l'agent `advisor` (opus, lecture seule) examine le projet et le plan préparé : livrables manquants, outil inadapté (des modèles 3D pour Roblox se font mieux dans Blender), rôle manquant ou en trop, outillage de qualité (formatage, tests, CI, Git LFS pour les assets), risques et ce que l'équipe ne pourra pas faire. Chaque axe s'appuie sur un constat. L'utilisateur choisit : un axe sur le plan le modifie (l'équipe est revérifiée), un axe sur le projet lui-même devient une **première mission**, écrite dans `CLAUDE.md` et confiée plus tard à l'équipe par `/mission` (project-forge ne produit pas le projet).

L'équipe composée est une donnée JSON : pour chaque rôle, nom, modèle, mission, outils, skills (métier, outils), serveur MCP prévu, rôle de vérification ou non, lecture de contenu hostile ou non. `init` la fait vérifier par `forge_tool.py team` avant de la proposer dans le plan, et de nouveau si l'utilisateur la modifie ; l'outil refuse une équipe mal formée : modèle `inherit`, outil `Agent` ou réseau, `Bash` non restreint (seul `Bash:commandes` est admis, remplacé par les commandes réelles du projet), rôle de vérification qui écrit, rôle exposé à un contenu hostile qui n'est pas en opus ou qui écrit, nom pris par le chef ou un agent du plugin, équipe sans rôle de vérification ou sans rôle qui produit, livrable sans outil, sans producteur ou sans vérificateur, rôle sans livrable.

**L'équipe est complète dès le départ**, quelle que soit la taille du projet : tous les rôles composés sont installés, dont toujours au moins un rôle qui produit et un rôle qui vérifie, puisque le chef ne produit pas. C'est le chef qui choisit, mission par mission, les rôles à déployer : un rôle installé mais inutilisé ne consomme rien, alors qu'un rôle manquant obligerait à relancer la configuration quand le projet grandit. (Jusqu'à la 0.6.0, une question `[equipe.taille]` réduisait l'équipe d'un petit projet ; elle a été retirée.) Un exécutant spécialisé par zone dans un monorepo reste à concevoir.

Que le chef ne produit pas lui-même est d'abord une consigne (skill `mission`, le chef de projet, généré dans `.claude/skills/mission/` et appelé par `/mission`) : le Claude principal ne peut pas se voir retirer ses outils comme un sous-agent. Pour en faire une garantie, un hook pourra bloquer `Write` et `Edit` dans la session principale pendant une mission.

**Serveurs MCP par rôle.** Seul le rôle qui en a besoin reçoit un serveur MCP : l'artiste 3D a Blender, le scénariste non. D'après la documentation officielle ([sous-agents](https://code.claude.com/docs/en/sub-agents)), les agents livrés par un plugin ignorent le champ `mcpServers`, mais les agents de projet (`.claude/agents/`), ceux que génère project-forge, le prennent en charge :

- un serveur **défini dans l'en-tête de l'agent** (schéma de `.mcp.json`) ne sert qu'à ce sous-agent : il démarre avec lui et s'arrête quand le dernier agent qui l'utilise a fini ; c'est la forme retenue, car elle limite l'exposition du serveur au seul rôle concerné ;
- un serveur **cité par son nom** partage la connexion de la session principale ; à éviter, sauf pour un serveur que le chef utilise lui-même ;
- un serveur défini dans un agent de projet ne se charge qu'une fois le dossier du projet approuvé par l'utilisateur ;
- les outils du serveur s'ouvrent au rôle par `tools` (`mcp__rea__*`) et se retirent aux autres par `disallowedTools`.

Reste à confirmer par un essai en session réelle avant la v0.7.

### Des skills par rôle

Chaque agent **précharge** ses skills (champ `skills:` de son en-tête), en trois couches :

| Couche | Exemple | Origine |
|---|---|---|
| Métier du rôle | test-master, montage vidéo, analyse Ghidra, façon de coder | cherchée (kit de base, catalogues du domaine) |
| Outils et langage | python, Luau, API Python de Blender, scripts Ghidra | cherchée |
| Conventions du projet | commandes, style, structure du dépôt, format de documentation | toujours générée |

Un skill d'outil ou de langage est partagé par plusieurs rôles (une seule copie, une seule entrée dans `forge.lock.json`). Un seul skill par couche et par rôle, pour éviter les consignes contradictoires. Les skills restent courts : l'essentiel dans `SKILL.md`, le détail dans `references/`, car un skill préchargé coûte du contexte à chaque lancement. Le chef charge son propre skill, `mission`, par la commande `/mission` : il est généré dans le projet (modèle `mission.md`), pour que l'équipe fonctionne aussi chez une personne qui clone le dépôt sans le plugin. Il porte la table de l'équipe, les formats de brief et de rapport, le déroulé, le critère de « fini » et le niveau d'autonomie ; `forge_tool.py check` vérifie qu'il ne se lance que par `/mission` (`disable-model-invocation: true`) et que chaque rôle de sa table a son agent.

Ce que dit la documentation officielle du préchargement ([sous-agents](https://code.claude.com/docs/en/sub-agents)), et ce que project-forge en tire :

- le **contenu complet** de chaque skill listé est injecté au démarrage du sous-agent, pas seulement sa description, dans la limite de 32 skills : d'où l'exigence de skills courts ;
- un skill absent ou désactivé est **ignoré sans erreur** (un simple avertissement dans le journal de débogage) : `forge_tool.py check` refuse donc tout skill préchargé absent de `.claude/skills/`, d'un nom invalide ou d'un autre plugin (invérifiable), en double, ou au-delà de 32 ;
- un skill marqué `disable-model-invocation: true` ne peut pas être préchargé : les skills de rôle ont leur propre modèle (`role-skill.md`), sans ce drapeau, et `check` refuse un skill préchargé qui le porte ;
- les noms suivent la couche : `conventions-projet` (partagé par tous les rôles, toujours généré), `metier-<rôle>`, `outils-<id>` (partagé par les rôles qui utilisent le même outil) ;
- le sous-agent peut encore appeler d'autres skills par l'outil `Skill`, sauf si on le lui retire ; un rôle en lecture seule n'a pas cet outil ;
- aucune commande n'affiche les skills réellement chargés : la vérification passe par le transcript du sous-agent.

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

En v0.6, l'entretien propose **Équipe** (défaut) et **Prudent** (`[equipe.autonomie]`). Prudent met `Edit`, `Write` et les commits en `ask`, et `forge_tool.py check` refuse toute règle `allow` ou tout `defaultMode` (`acceptEdits`, `bypassPermissions`) qui le contredirait. **Autonome** n'est pas encore proposé : l'adoption sans accord demande un circuit d'adoption entièrement automatique, à concevoir et à tester à part. De même, le contrôle du critère de « fini » par un hook (quand il se mesure par une commande) reste à faire : en v0.6, c'est le rôle de vérification ou la commande lancée par l'équipe qui le vérifie.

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
| v0.6 | Équipe du projet : recherche de domaine (agent `researcher`, dossier de domaine), équipe composée sur mesure pour chaque projet, rôles spécialisés et leurs skills préchargés, skill `mission` (chef de projet, commande `/mission`), critère de « fini » par domaine, niveaux d'autonomie, catalogue ECC proposé par défaut pour le logiciel et kit de base, pièces de texte de tout type dans la liste blanche (`kind`). |
| v0.7 | Serveurs MCP : pièce de type `mcp-server` (version figée, auteur vérifié, analyse, accord), attribution par rôle, zone de contenu hostile du domaine et hooks associés. |

Voir aussi : [README.md](README.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)
