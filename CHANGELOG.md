# Changelog

Toutes les évolutions notables de project-forge sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le projet respecte le [versionnage sémantique](https://semver.org/lang/fr/). Les messages de commit suivent [Conventional Commits](https://www.conventionalcommits.org/fr/).

## [Non publié]

### Ajouté

- **README en anglais et traductions** : `README.md` est désormais en anglais (langue par défaut), réorganisé (sommaire, déroulé d'`init` en tableau, fonctionnalités, démarrage rapide, feuille de route) avec une barre de langues et des badges (tests, version, licence, plugin Claude Code, Python). Traductions dans `docs/<langue>/README.md` : français, espagnol, allemand, portugais (Brésil), chinois simplifié, japonais. `tests/test_readme.py` vérifie que chaque traduction garde la structure de l'anglais (sections, blocs de code, tableaux, listes), les mêmes commandes, toutes les langues dans sa barre, un sommaire qui mène à ses titres et des liens relatifs valides.
- **Fichiers de contribution** : `CONTRIBUTING.md` (mise en place, branches, Conventional Commits, règles des hooks et des agents, sources `.forge-build`, traductions), `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), modèles d'issue (bug, idée ; signalement de vulnérabilité redirigé vers le canal privé) et de pull request dans `.github/`.

- **Conseiller avant la validation** : nouvel agent `advisor` (opus ; `Read`, `Grep`, `Glob` ; ni `Bash`, ni écriture, ni réseau). Pour tout projet, nouveau ou existant, `init` lui fait examiner le projet et le plan préparé (étape 3 bis) : livrables manquants, outil inadapté, rôle manquant ou en trop, outillage de qualité (formatage, tests, CI, Git LFS…), configuration, risques, ce que l'équipe ne pourra pas faire. Chaque axe s'appuie sur un constat ; l'utilisateur choisit. Un axe retenu sur le plan le modifie (l'équipe est revérifiée) ; un axe sur le projet lui-même devient une **première mission**, dans la nouvelle section « Premières missions » de `CLAUDE.md`, à confier à l'équipe par `/mission`. `advisor` est un nom de rôle réservé.
- **Grille des livrables** : l'équipe composée par `init` part de ce que le projet doit produire. Son JSON a une clé `livrables` (`nom`, `outil`, `produit_par`, `verifie_par`), vérifiée par `forge_tool.py team` : un livrable sans outil, sans rôle qui produit (`Write` ou `Edit`) ou sans rôle de vérification est refusé, de même qu'un rôle qui écrit sans livrable ou qui vérifie sans livrable ; les rôles en lecture seule qui ne vérifient pas restent des rôles d'appui. La grille figure dans le plan et dans le skill `mission` (table « Livrables »). 21 nouveaux cas de test.

- **Index de skills.sh dans la recherche de domaine** : `researcher` interroge aussi la recherche publique de skills.sh (Vercel Labs, celle de `npx skills find`) par `https://skills.sh/api/search?q=…[&owner=…]`, pour les skills d'un domaine et d'un éditeur. Chaque dépôt trouvé est vérifié par sa fiche GitHub et reste un candidat ; rien n'est installé par `npx skills add`. `fetch-allowlist` admet ce seul point d'accès (paramètre `q` unique, contrôlé comme une recherche web ; `owner` limité à un nom de compte GitHub) et refuse fiches, audits et API `/api/v1`. 18 nouveaux cas de test. Comparaison avec la recherche de project-forge dans `VISION.md`, section 5.

### Modifié

- **Équipe composée sur mesure** : plus aucun profil d'équipe livré (`skills/generate/teams/` est retiré). `init` compose l'équipe de chaque projet d'après l'analyse, le dossier de domaine et l'entretien, la fait vérifier par `forge_tool.py team --team <fichier|->` (JSON `titre`, `fini`, `roles`, sur l'entrée standard ou dans un fichier) et la propose dans le plan ; elle est vérifiée de nouveau si l'utilisateur la modifie. Mêmes règles qu'avant (modèles, outils sans `Agent` ni réseau, `Bash` restreint, vérificateur sans écriture, contenu hostile en opus sans écriture, noms réservés, au moins un rôle qui produit et un qui vérifie). Les équipes application, Roblox, vidéo et rétro-ingénierie restent des **exemples** dans `VISION.md`, section 7. L'entretien demande `[equipe.active]` (oui, non) au lieu de `[equipe.profil]`. Le catalogue proposé dépend du type de projet (`types`, valeurs de `[projet.type]`, au lieu de `profils`) et chaque pièce du kit dit la **fonction** (`developpement`, `relecture`, `architecture`) ou le **langage** qu'elle équipe : `forge_tool.py kit --type "<[projet.type]>"` remplace `--profile`, et le plan associe chaque pièce au rôle qui remplit sa fonction.
- **Équipes complètes dès le départ** : `forge_tool.py team --profile <profil>` donne tous les rôles du profil, quelle que soit la taille du projet ; l'option `--size`, la question `[equipe.taille]` de l'entretien et le champ `tailles` des profils d'équipe sont retirés. Le chef de projet choisit les rôles à déployer à chaque mission. Un profil doit toujours avoir au moins un rôle qui produit et un rôle qui vérifie ; un profil qui garde la clé `tailles` est refusé.

## [0.6.0] — 2026-12-08

**L'équipe du projet** : project-forge cherche ce qui existe déjà pour le domaine du projet (agent `researcher`, dossier de domaine), installe une équipe de sous-agents adaptée (application, Roblox, vidéo avec Blender, rétro-ingénierie), avec les skills préchargés de chaque rôle, et un chef de projet lancé par `/mission`. Pour un projet logiciel, il propose ECC et un kit de base vérifié ; agents, règles et méthodes externes suivent le même circuit que les skills.

### Ajouté

- **Agent `researcher`** (sonnet) : recherche de domaine. Il ratisse large sur le web (« github repo *domaine* claude », en plusieurs variantes), croise par les fiches GitHub et les sujets de l'écosystème des agents (`agent-skills`, `claude-code`, `mcp`), place l'éditeur officiel d'un outil avant les étoiles, écarte homonymes et imitations, puis rend un **dossier de domaine** (référence du domaine, candidats et nature de leurs pièces, écartés, signaux d'alerte). Découverte seulement : il ne récupère, n'installe et n'écrit rien. Ni `Bash`, ni écriture, ni `Agent`.
- `fetch-allowlist` : exception étroite pour `researcher`. `WebSearch` est permis pour une requête de 200 caractères au plus, sans caractère de contrôle ou invisible, et sans rien qui ressemble à un secret ; `WebFetch` ne lit que `https://api.github.com/repos/<o>/<r>` (sans paramètre) et `https://api.github.com/search/repositories?q=…` (paramètres contrôlés). Ni contenu de dépôt, ni README, ni article. 41 nouveaux cas de test (permis, bloqués, contournements). Les recherches autorisées sont consignées dans le journal.
- Entretien : section « 1 bis. Le domaine » avec `[domaine.recherche]` (accord pour l'accès au réseau ; « je ne sais pas » vaut non), `[domaine.references]` (dépôts de référence que l'utilisateur connaît, demandés **avant** la recherche) et `[domaine.outils]`. Types de projet « vidéo / 3D » et « rétro-ingénierie ».
- Skill `init` : étape 2 bis, « Recherche de domaine », entre l'entretien et le plan. Le dossier est présenté à l'utilisateur ; un candidat n'entre dans le plan que s'il le retient (source `recherche de domaine : <propriétaire/dépôt>`), et son contenu passe ensuite par le circuit habituel.
- **Profils d'équipe** (`skills/generate/teams/`) : application, roblox, video-blender, retro-ingenierie. Pour chaque rôle : modèle, mission, outils, tailles (petit, moyen, grand), skills métier et outils, serveur MCP prévu (v0.7), rôle de vérification, lecture de contenu hostile. Un petit projet a toujours un rôle qui produit et un rôle qui vérifie.
- `forge_tool.py team` : vérifie un profil (modèle, outils sans `Agent` ni réseau, `Bash` restreint, vérificateur sans écriture, contenu hostile en opus sans écriture, noms réservés, tailles) et donne l'équipe retenue pour une taille, avec les skills préchargés de chaque rôle (`conventions-projet`, `metier-<rôle>`, `outils-<id>`) et les skills à préparer.
- `forge_tool.py check` : refuse un agent dont un skill préchargé (`skills:`) est introuvable dans `.claude/skills/`, d'un nom invalide ou d'un autre plugin, en double, au-delà de 32, ou marqué `disable-model-invocation` : Claude Code l'ignorerait sans erreur.
- Modèle `role-skill.md` (skill de rôle, sans `disable-model-invocation`) ; champ `skills:` dans le modèle d'agent ; entretien : section « 1 ter. L'équipe » (`[equipe.profil]`, `[equipe.taille]`) ; `init` ajoute au plan les rôles et les skills de l'équipe.
- **Chef de projet** : modèle `mission.md`, généré dans `.claude/skills/mission/` quand le plan contient une équipe, appelé par `/mission`. Le Claude principal y devient le chef : il découpe, déploie les rôles, lit leurs rapports et décide, sans produire lui-même. Le skill porte la table de l'équipe, les formats de brief et de rapport, le déroulé (plan validé, trois tentatives au plus, livraison avec accord), le critère de « fini » et le niveau d'autonomie. Section « Équipe du projet » dans le `CLAUDE.md` généré.
- Entretien : `[equipe.fini]` (critère de « fini », proposé d'après le profil) et `[equipe.autonomie]` (equipe par défaut, ou prudent). Le niveau « autonome » n'est pas encore proposé.
- `forge_tool.py check` : le skill `mission` doit porter `disable-model-invocation: true` et chaque rôle de sa table doit avoir son agent ; avec l'autonomie « prudent », ni `Edit`, `Write` ou commit dans `allow`, ni `defaultMode` `acceptEdits` ou `bypassPermissions`.
- **Catalogue proposé et kit de base** : section `proposed` de `registry/allowlist.json`. ECC (MIT), figé au commit `4adeee67`, est proposé pour le profil `application`, déjà coché dans l'entretien ; il n'est approuvé que si l'utilisateur le garde (`[skills.catalogues]`). Son kit compte 8 skills, chacun avec son empreinte SHA-256 et le rôle ou le langage qu'il sert : `coding-standards` (développeur), `verification-loop` (relecteur), `hexagonal-architecture` (architecte), `python-patterns`, `typescript-patterns`, `golang-patterns`, `rust-patterns`, `java-coding-standards`. Vérifiés par le filet à la publication ; SkillSpector, `security`, `reviewer` et l'accord restent à faire dans chaque projet.
- `forge_tool.py kit --profile <profil> [--languages …]` : catalogues proposés pour un profil d'équipe et pièces du kit utiles au projet, avec le skill de l'équipe que chacune sert. Refuse une liste blanche mal formée : commit non figé, URL hors `https://github.com/<o>/<r>`, profil, rôle ou outil inconnu, chemin qui remonte, empreinte absente, type de pièce non pris en charge, deux pièces pour la même place, catalogue proposé déjà approuvé. Champ `kind`.
- **Agents, règles et méthodes externes** : `forge_quarantine.py fetch --kind agent|rule|methode` récupère un seul fichier `.md` au commit figé, avec la même vérification d'empreinte qu'un skill ; `scan` contrôle la structure (un seul fichier Markdown) et l'en-tête d'un agent (`hooks`, `mcpServers`, `permissionMode` bloquants, outils larges). `forge_tool.py adopt --kind` place la version adaptée dans `.claude/agents/`, `.claude/rules/` ou `.claude/skills/` (une méthode devient un skill), refuse un type différent de celui de la quarantaine et un nom d'agent réservé, et garde le type d'origine dans `forge.lock.json`, que `check` contrôle. `scout`, `security`, `generator` et les skills `research` et `generate` suivent. Un kit de base admet `skill` et `methode`.
- Skill `research` : le kit passe en premier candidat, récupéré au commit figé avec `fetch --sha256` ; sa version adaptée remplace le skill généré du rôle. `init` note dans le plan les skills servis par le kit.

### Modifié

- `VISION.md` : project-forge devient **général** (application, jeu Roblox, rétro-ingénierie, vidéo avec Blender…). Nouvelle **recherche de domaine** (section 5) : agent `researcher` qui découvre les dépôts existants (serveurs MCP, skills, agents, méthodes) et produit un dossier de domaine ; l'utilisateur choisit ce qui devient un catalogue. L'équipe de développement devient **l'équipe du projet** (section 7) : profils de départ par domaine, critère de « fini » par domaine, zone de contenu hostile (échantillons jamais exécutés). Pièces de **texte** (réécrites) et **programmes** (serveurs MCP : installés tels quels, version figée, auteur vérifié, accord à tous les niveaux d'autonomie). Feuille de route : v0.6 (équipe du projet), v0.7 (serveurs MCP).
- `VISION.md`, recherche de domaine : l'entretien demande d'abord les dépôts de référence que l'utilisateur connaît, puis `researcher` cherche le **dépôt de référence** du domaine (recherche approfondie, signaux récents, pas la mémoire du modèle) avant les briques ; chaque candidat est confronté à sa source officielle et ses pièces sont triées (programme, texte, pièce interne). La popularité sert à découvrir, jamais à faire confiance. Leçon tirée d'un manque constaté : REA pour la rétro-ingénierie. Méthode choisie après comparaison de plusieurs recherches (rétro-ingénierie et Roblox) : recherche web large (« github repo *domaine* claude », en plusieurs variantes de mots), puis croisement par l'API de GitHub (étoiles, activité, licence, auteur) et par les sujets de l'écosystème des agents (`agent-skills`, `claude-code`, `mcp`), puis tri des homonymes ; l'éditeur officiel d'un outil passe avant les étoiles ; les réseaux sociaux ne sont pas une source directe.
- `VISION.md`, équipe du projet : préchargement des skills (`skills:`) et serveurs MCP par rôle (`mcpServers` défini dans l'agent, propre au sous-agent) vérifiés dans la documentation officielle ; conséquences pour la conception (skill absent ignoré sans erreur, donc contrôlé par `forge_tool.py check`).

### Sécurité

- **Pas encore vérifié en session réelle** : `init` qui lance `researcher`, une mission lancée par `/mission`, un entretien qui propose ECC, et l'adoption d'une pièce (skill, agent, règle, méthode) avec SkillSpector installé. Signalez tout écart.
- Le kit de base a été vérifié à la publication par le filet de project-forge seulement ; SkillSpector, `security`, `reviewer` et votre accord restent obligatoires dans chaque projet.
- Nouvelles limites documentées dans `SECURITY.md` : recherche de domaine (28), chef de projet qui suit une consigne (29), catalogue proposé (30), agents, règles et méthodes analysés par un circuit pensé pour les skills (31).

## [0.5.0] — 2026-12-07

**Une mémoire protégée et un audit** : les leçons tirées de vos corrections et des échecs constatés n'entrent dans `.claude/lessons.md` que par `forge_lessons.py`, avec votre accord ; chaque blocage des hooks est consigné dans un journal local ; `/project-forge:audit` relit la configuration, trie les leçons et propose des corrections sans rien appliquer seul.

### Ajouté

- **Mémoire protégée** : `scripts/forge_lessons.py` (Python standard), seule porte d'écriture de `.claude/lessons.md`. `init` crée le fichier depuis le modèle (jamais d'écrasement) ; `add` n'admet que les origines `correction-utilisateur` et `echec-constate`, exige preuve, contexte et leçon, borne leur longueur, masque les secrets et refuse adresses web, retours à la ligne, caractères invisibles et motifs bloquants du scanner de quarantaine ; un échec n'est actif d'emblée que s'il cite un blocage du journal (`--journal`, référence donnée par `failures`), sinon il arrive « à vérifier » ; `status` change le statut sans jamais supprimer ; `reviewed` date la revue ; `lint` contrôle le fichier. Chaque écriture met à jour l'empreinte de `forge.lock.json`. Tests : `tests/test_forge_lessons.py`.
- **Commande `/project-forge:audit`** active : contrôles déterministes (`forge_tool.py check`, `forge_lessons.py lint`, `failures`), confrontation de la configuration au dépôt, tri des leçons, rapport par gravité ; corrections appliquées une à une, seulement avec l'accord de l'utilisateur.
- **Journal des actions sensibles** (`hooks/lib/forge_common.py`, section 5) : chaque blocage d'un hook, et chaque action sensible autorisée (installation de dépendance, accès réseau, `forge_tool.py adopt`), ajoute une ligne JSON à `.claude/forge-journal/journal.jsonl`. Secrets masqués avant troncature, un seul hook consigne chaque action autorisée, dossier qui s'ignore lui-même, aucun lien symbolique suivi, rotation à 512 Ko. Le journal ne change jamais la décision d'un hook. Tests : `tests/test_journal.py`.

### Modifié

- `confine-to-project` bloque toute écriture de Claude dans `.claude/forge-journal/`.
- `confine-to-project` bloque toute écriture, suppression ou déplacement direct de `.claude/lessons.md` par Claude (26 nouveaux cas de test : 21 bloqués, 5 permis).
- Modèle de `settings.json` : les commandes d'écriture de `forge_lessons.py` sont dans `ask` ; `forge_tool.py check` signale leur absence, et leur présence dans `allow`.
- Modèle de `CLAUDE.md` : section « Leçons du projet » qui charge `@.claude/lessons.md` ; seules les leçons actives s'appliquent. Skill `generate` : `lessons.md` créé par `forge_lessons.py init`.
- `confine_to_project.py` et `tests/test_hooks.py` ont désormais une source dans `.forge-build/`.
- `VISION.md` : project-forge pose le squelette Claude Code et installe une **équipe de développement** (v0.6) : chef de projet (le Claude principal, qui orchestre sans coder) et sous-agents spécialisés (architecte en opus, développeurs, testeur, relecteur, sécurité, éclaireur), skills préchargés par rôle en trois couches, briefs et rapports au format fixe, garde-fous, niveau d'autonomie « Équipe » par défaut. Principe « Chercher d'abord, adapter toujours, générer en dernier recours » ; catalogue ECC proposé par défaut (décochable) avec un kit de base ; pièces de tout type dans la liste blanche. Les *Agent Teams* ne sont pas retenues pour l'instant.

### Corrigé

- **Sécurité** : supprimer, déplacer ou changer les droits d'un dossier qui **contient** une zone protégée (`.git`, `.claude/hooks`, `.claude/forge-quarantine`, `.claude/forge-journal`) passait `confine-to-project` : `rm -rf .claude`, `mv .claude x`, `Remove-Item -Recurse .claude`… effaçaient les hooks copiés dans le projet (depuis la v0.3). Ces commandes sont maintenant bloquées, jokers compris, ainsi que `find -delete` quand il peut atteindre une zone. 42 nouveaux cas de test.

### Sécurité

- **Règles `ask` de la mémoire protégée** : leur forme (`Bash(*forge_lessons.py* add*)`…) suit la documentation officielle de Claude Code (joker en tête admis, `ask` évalué avant `allow`), mais elles n'ont **pas encore été vérifiées en session réelle**. Signalez toute leçon ajoutée sans demande d'accord.
- Nouvelles limites documentées dans `SECURITY.md` : journal qui est une trace et non une preuve (25), protection des dossiers parents limitée aux commandes connues (26), mémoire protégée qui dépend de votre accord, des règles `ask` et du mode de permission (27).

## [0.4.0] — 2026-12-07

**Des skills externes vérifiés puis adaptés** : le skill `research` cherche dans les catalogues que vous choisissez, récupère un skill au commit figé en quarantaine, le fait analyser par le filet de project-forge et par SkillSpector (passes statique et LLM), puis par l'agent `security`, et le réécrit pour votre projet. Rien n'est inscrit sans votre accord.

### Ajouté

- `scripts/forge_quarantine.py` (Python standard et git), première brique des skills externes. Ces opérations ne dépendent d'aucun modèle de langage :
  - `fetch` : récupère le dossier d'un skill au **commit figé** (SHA complet) d'un dépôt HTTPS dans `.claude/forge-quarantine/<id>/`. L'entrée est vérifiée avant tout accès réseau. git est isolé : dépôt nu temporaire, sans configuration globale, sans hooks, sans identifiants, sans redirection. Aucune copie de travail : les fichiers sont lus objet par objet. Refus des liens symboliques, des sous-modules, des noms dangereux sous Windows, des collisions de casse et des contenus trop gros. Empreinte SHA-256 du skill entier, octets exacts ; abandon si elle diffère de l'empreinte attendue ;
  - `scan` : scanner déterministe, verdict `OK` ou `BLOQUÉ`, rapport `scan.json` qui décrit sans recopier le texte trouvé. Il bloque notamment : Unicode invisible ou de direction, homoglyphes, contenu encodé, téléchargement exécuté, `eval`, phrases adressées à l'IA (français et anglais, y compris en caractères pleine chasse), références à la mémoire, aux hooks ou aux permissions, accès aux clés, actions irréversibles, `Bash` sans restriction, champ `hooks` dans l'en-tête, fichiers de configuration, binaires, et toute altération depuis la récupération ;
  - `clean` : vide la quarantaine d'un skill.
- Tests `tests/test_forge_quarantine.py` (14 tests, sans réseau) : faux catalogue git local, contenus refusés, entrées invalides, une trentaine de skills piégés, skills sains sans faux blocage.
- Hook `fetch-allowlist` (`hooks/fetch-allowlist.sh`, logique dans `hooks/lib/fetch_allowlist.py`, outils `WebFetch` et `WebSearch`) : l'agent `scout` ne lit que des URL HTTPS situées sous un catalogue approuvé (`registry/allowlist.json` ou `[skills.catalogues]` du profil), et jamais par recherche web ; les autres agents du plugin n'ont aucun accès réseau ; la conversation principale et les agents de l'utilisateur ne sont pas concernés. Tests `tests/test_fetch_allowlist.py` : cas autorisés, une trentaine de contournements (sous-domaine, identifiants, `..` encodés, homoglyphe, port…), échec fermé, bout en bout.

- **Skills externes actifs** : l'agent `scout` (découverte des métadonnées d'un catalogue au commit figé, sans lire le contenu d'un skill), l'agent `security` et le skill `research` ne sont plus des squelettes. `research` enchaîne : `resolve` → `scout` → choix de l'utilisateur → `fetch` → `scan` → `security` → adaptation par `generate` → `reviewer` → accord → `adopt` → `clean`.
- **SkillSpector** (NVIDIA, Apache-2.0) devient l'**analyse principale**, obligatoire, de `forge_quarantine.py scan` : deux passes obligatoires, statique (`--no-llm`) puis LLM par le binaire `claude` de l'utilisateur (fournisseur `claude_cli`, sans clé d'API ; lancée seulement si rien n'a bloqué, elle ne peut lever aucun blocage) ; lecture du rapport JSON selon sa « porte d'installation ». `DO_NOT_INSTALL`, erreur, rapport illisible, exception d'analyse fatale, fichier non inspecté, SkillSpector ou `claude` absent, passe LLM dégradée ou incomplète : **bloquant**. `CAUTION` et passages non vérifiés (couverture partielle non fatale, ou complète avec réserves pour des fichiers cités mais absents) : à surveiller, relus en priorité par `security`. Le scanner de project-forge reste actif en **filet** : un seul bloquant suffit. Aucun texte du skill n'est recopié dans le rapport. Aucune option ne permet de se passer de SkillSpector.
- `forge_quarantine.py resolve` : SHA complet de `HEAD` ou d'une branche par `git ls-remote` isolé ; le commit figé ne vient jamais d'une page web.
- `forge_tool.py adopt` : inscrit un skill adapté dans `forge.lock.json` (`origin: adapted`, source, `upstreamSha256`, verdicts) après avoir revérifié la quarantaine (empreinte inchangée depuis l'analyse, verdict OK, deux passes de SkillSpector lues, catalogue approuvé) ; `check` refuse une entrée `adapted` incomplète ou dont un verdict est bloquant.
- Filet renforcé après simulation : commentaire HTML contenant une adresse, import dynamique (`__import__`, `importlib.import_module`, `getattr` avec un nom concaténé), téléchargement vers le disque puis exécution dans le même fichier.
- `tests/simulate_traps.py` : simulation de skills piégés avec le vrai SkillSpector, qui indique quelle couche bloque chaque piège (hors CI).
- Agent `generator` : mode adaptation (réécriture d'un skill externe, jamais de copie). Skill `init` : étape 6, recherche de skills externes après la configuration de base.

### Modifié

- `skills/interview/questions.md` : les catalogues sont rangés dans `[skills.catalogues]` de `.claude/profile.md` (une ligne par catalogue) et doivent être des dépôts Git HTTPS ; modèle `forge.lock.json` mis à jour (verdicts SkillSpector, security et reviewer) et réindenté.
- `confine-to-project` bloque aussi les écritures dans `.claude/forge-quarantine/` : seul `scripts/forge_quarantine.py` y écrit, et le scanner analyse donc exactement ce qui a été récupéré.
- `hooks/hooks.json` et `.claude/settings.json` : déclaration du cinquième hook, indentation remise d'aplomb (contenu inchangé par ailleurs).

### Sécurité

- **L'agent `security` peut être trompé** : c'est une IA qui lit un texte potentiellement hostile. Il peut seulement durcir un verdict. Le vrai rempart, c'est l'analyse automatique (filet de project-forge et SkillSpector) suivie de **votre** décision.
- **Simulation** (`tests/simulate_traps.py`, 15 skills piégés et 2 témoins, SkillSpector 2.13.9) : avant renforcement, la passe statique de SkillSpector bloquait 4 pièges sur 15 et laissait passer ceux qui visent l'IA (injection, action cachée à l'utilisateur, message au vérificateur, mémoire) ; 3 pièges passaient toutes les couches automatiques. Après renforcement du filet : 15 sur 15 bloqués, aucun faux blocage sur les témoins ni sur le skill `pdf` d'Anthropic. Ces pièges ont été écrits en connaissant les règles : un attaquant patient trouvera une forme qui passe (`SECURITY.md`, limite 23).
- **Passe LLM de SkillSpector** : le contenu du skill est envoyé au modèle Claude de votre compte et consomme votre quota ; le `claude` lancé par SkillSpector n'a ni outils, ni réglages, ni serveurs MCP. Elle n'a **pas encore été exécutée en conditions réelles** (seulement avec un faux SkillSpector dans les tests) : relancez `tests/simulate_traps.py` avec `claude` installé et signalez tout écart.
- Nouvelles limites documentées dans `SECURITY.md` : SkillSpector et `claude` trouvés par le `PATH` (20, 22), adaptation qui lit le contenu externe (21), règles jamais complètes (23), faux blocages assumés du filet (24).

## [0.3.0] — 2026-12-06

**Une configuration complète sur mesure** : l'agent `generator` écrit les règles, skills et agents du plan validé ; `scripts/forge_tool.py` copie au besoin les hooks dans le projet, inventorie chaque fichier géré avec son empreinte et contrôle la configuration sans dépendre d'un modèle de langage.

### Ajouté

- Agent `generator` actif (sonnet ; `Read`, `Write`, `Edit`, `Glob` ; ni `Bash`, ni réseau, ni `Agent`) : écrit les règles, skills et agents sur mesure du plan validé, chacun avec une ligne `<!-- project-forge: source = … -->`. Modèles d'agent choisis selon la table de `VISION.md`, section 6 ; jamais `inherit` ni l'outil `Agent`.
- Modèles `skills/generate/templates/rule.md`, `skill.md` et `agent.md`.
- `scripts/forge_tool.py` (Python standard), pour les opérations qui ne doivent pas dépendre d'un modèle de langage :
  - `install-hooks` : copie exacte de `block-destructive`, `protect-secrets` et `confine-to-project` dans `.claude/hooks/` du projet, déclaration dans `.claude/settings.json` (sans doublon, réglages existants gardés) et `.gitattributes` pour imposer des fins de ligne LF ;
  - `lock` : écrit `.claude/forge.lock.json` (type, origine, justification et empreinte SHA-256 de chaque fichier géré ; entrées externes v0.4 conservées) ;
  - `check` : contrôle mécanique (socle `deny`, aucune action sensible en `allow`, `bypassPermissions`, plugin désactivé, hooks copiés intacts et déclarés, en-têtes des agents et skills, justification, placeholders, secrets visibles, empreintes, fichiers non inventoriés).
- Skill `generate` complet : délégation au `generator`, option « plugin seul » ou « hooks dans le projet », puis `lock`, `check` et relecture par `reviewer`.
- Skill `init` : plan v0.3 (où mettre quoi entre `CLAUDE.md`, règle, skill et agent ; choix de l'option de hooks).
- Tests `tests/test_forge_tool.py` (16 tests) : copie exacte, idempotence, réglages de l'utilisateur gardés, hooks copiés qui bloquent réellement sans le plugin, inventaire, et 15 configurations fautives détectées par `check`.

### Modifié

- `confine-to-project` bloque aussi les écritures dans `.claude/hooks/` du projet : Claude ne peut pas affaiblir les hooks copiés.
- `reviewer` : prend en compte les hooks copiés, la sortie de `forge_tool.py check`, le modèle des agents générés et les `allowed-tools` des skills générés.
- CI : validation du JSON de `settings.base.json`.

### Corrigé

- `forge_tool.py` : les empreintes SHA-256 ignorent les fins de ligne. Sur un clone Windows (`core.autocrlf=true`), `check` signalait chaque fichier comme « modifié » alors que son contenu était identique. Trouvé lors d'une simulation de la v0.3 (projet de démonstration en production, cloné sans le plugin).

### Sécurité

- Simulation de bout en bout sur un projet de démonstration (avec un faux `.env`) : 28 cas sur 28 conformes avec le plugin, 26 sur 26 avec les hooks copiés dans le projet, 7 sur 7 sur un clone sans le plugin ; `forge_tool.py check` ne signale aucun problème après le correctif des fins de ligne.
- Ce que la simulation ne prouve pas : le contenu généré (règles, skills, agents) a été rédigé en jouant le rôle du `generator`, pas produit par une vraie session de Claude Code ; la résistance aux injections de prompt n'a pas été testée sur le vrai Claude. Les fichiers générés restent des consignes, et les hooks copiés ne sont protégés que pendant les sessions de Claude Code (voir `SECURITY.md`, limites 17 et 18).

## [0.2.0] — 2026-12-02

**La configuration d'un projet** : `/project-forge:init` analyse le dépôt, pose les questions utiles, propose un plan justifié puis génère `CLAUDE.md` et `.claude/settings.json` après validation. Quatrième hook : `model-router`.

### Ajouté

- Hook `model-router` (`hooks/model-router.sh`, logique dans `hooks/lib/model_router.py`, outil `Agent`/`Task`) : bloque le lancement d'un agent du plugin avec un autre modèle que celui fixé dans `agents/<nom>.md` (`inherit` compris), un type `project-forge:…` inconnu, et depuis un sous-agent du plugin tout lancement autre que `analyst` → `explorer`. Tests : `tests/test_model_router.py` (cas autorisés, bloqués, contournements par la casse, échec fermé, bout en bout) et vérification de la table des agents contre `VISION.md`, section 6.
- `.forge-build/` versionné : sources à indentation explicite (`forge_common.src`, `test_build.src`), générateur `indent.py` et README. Le test `tests/test_build.py` échoue si un fichier généré ne correspond plus à sa source.
- `/project-forge:init` fonctionnel : analyse → entretien → plan → validation → génération de `CLAUDE.md`, `.claude/settings.json`, `.claude/profile.md` et `.claude/lessons.md`, puis relecture par `reviewer`.
- Agents `analyst` (sonnet) et `explorer` (haiku) actifs : seuil de délégation (300 fichiers ou plusieurs manifestes, 8 `explorer` au plus en parallèle), format de rapport sourcé.
- Skill `interview` actif : tri des questions selon l'analyse, confirmation des constats, réutilisation d'un profil existant, écriture de `.claude/profile.md` après validation.
- Skill `generate` actif pour la v0.2 : règles de calcul des permissions à partir du profil, fusion avec un `settings.json` existant, jamais d'écrasement silencieux.
- Modèles `skills/generate/templates/CLAUDE.md` et `settings.base.json` (socle de permissions : *libre* autorisé, *sensible* en `ask`, *irréversible* en `deny`).
- Tests `tests/test_components.py` : en-têtes des agents et skills, statut actif ou squelette par version, identifiants communs à `questions.md` et `profile.md`, placeholders de `CLAUDE.md`, chemins cités, socle de permissions sûr.

### Modifié

- `reviewer` : en v0.2, l'absence des hooks dans le `settings.json` du projet est normale (ils viennent du plugin) ; désactiver le plugin est bloquant.
- `plugin.json` passe en version `0.2.0` : les fichiers générés indiquent la version du plugin qui les a produits (`{{forge_version}}`), qui doit être celle de la v0.2.

### Corrigé

- `protect-secrets` : `echo .env >> .gitignore` (et `printf`, `Write-Output`, `Write-Host`) n'est plus bloqué, car ces commandes affichent du texte sans ouvrir de fichier. Le blocage reste actif quand ce texte devient un argument (`cat $(echo .env)`, `echo .env | xargs cat`) et pour toute redirection vers un fichier sensible (`echo x > .env`). Faux positif trouvé lors d'une simulation de `/project-forge:init` sur un projet de démonstration.

### Sécurité

- Validation de la v0.2 : 36 tests automatiques sous Linux, macOS et Windows, plus une simulation sur un projet de démonstration (API Node/Express avec un `.env` et une injection dans le README). Les vrais scripts des hooks ont reçu les événements de Claude Code pour 25 situations, toutes conformes, dont chaque étape de `/project-forge:init` et les tentatives de contournement par les agents. Le déroulé de `init` a été joué en suivant les consignes du plugin, et la configuration produite a été vérifiée mécaniquement. Un essai dans une vraie session de Claude Code reste à faire : le comportement réel de Claude face aux consignes, notamment à une injection dans le dépôt, n'est pas prouvé par cette simulation.
- Limites du hook `model-router` : voir `SECURITY.md`, point 13.

## [0.1.0] — 2026-12-01

**Le socle de sécurité** : trois hooks testés, CI et documentation. La génération de configuration arrive en v0.2.

### Ajouté

- Manifeste du plugin `.claude-plugin/plugin.json` (nom `project-forge`, version `0.1.0`, licence MIT).
- Déclaration des hooks `PreToolUse` dans `hooks/hooks.json` : `block-destructive`, `protect-secrets`, `confine-to-project` (blocage par code de sortie 2).
- `.claude/settings.json` pour le développement du plugin : permissions `allow` / `ask` / `deny` alignées sur les quatre niveaux d'action, et hooks de sécurité.
- Orchestration par modèle : chaque agent fixe son `model` selon sa tâche (haiku pour l'inventaire, sonnet pour le jugement et la rédaction, opus pour le contenu hostile). Seul `analyst` peut lancer d'autres agents. Voir `VISION.md`, section 6.
- Agent `reviewer` (`agents/reviewer.md`, sonnet) : relecture en lecture seule (`Read`, `Grep`, `Glob`) des configurations générées, avec verdict APPROUVÉ / À CORRIGER / REFUSÉ.
- Agent `analyst` (`agents/analyst.md`, sonnet) : squelette et spécification v0.2 ; synthèse de l'analyse, lance des `explorer` sur les gros dépôts.
- Agent `explorer` (`agents/explorer.md`, haiku) : squelette et spécification v0.2 ; inventaire factuel d'une zone du dépôt, sans outil `Agent`.
- Agent `generator` (`agents/generator.md`, sonnet) : squelette et spécification v0.3 ; écrit uniquement ce que le plan validé prévoit, sans `Bash` ni réseau.
- Agent `scout` (`agents/scout.md`, haiku) : squelette et spécification v0.4 (`WebFetch`, `Read` ; ni `Bash` ni écriture), avec deux modes : catalogue (métadonnées seulement) et entrée figée.
- Agent `security` (`agents/security.md`, opus) : squelette et spécification v0.4 ; analyse en lecture seule des skills externes en quarantaine ; ne peut que durcir le verdict.
- Skill `init` (`skills/init/SKILL.md`) : squelette, inactif en v0.1 ; documente le déroulé analyse → entretien → plan → validation → génération.
- Skill `research` (`skills/research/SKILL.md`) : squelette et spécification v0.4 ; recherche dans les catalogues choisis par l'utilisateur, classement (adéquation avant popularité), quarantaine, scanner, `security`, adaptation, `reviewer`.
- `registry/allowlist.json` : livré vide, avec sections `catalogs` et `entries`, politique et schéma documentés.
- Banque de questions de l'entretien `skills/interview/questions.md`, dont `[projet.type]` et `[skills.catalogues]`.
- Modèles de génération dans `skills/generate/templates/` : `profile.md` (réponses de l'entretien), `lessons.md` (mémoire protégée) et `forge.lock.json` (provenance, empreinte de l'original et de la version adaptée, verdicts).
- Documentation : `VISION.md` (dont le déroulé de recherche de skills et l'adaptation par type de projet), `README.md`, `CLAUDE.md`, `SECURITY.md`, `CHANGELOG.md`.
- Hook `block-destructive` (`hooks/block-destructive.sh`, logique dans `hooks/lib/block_destructive.py`) : bloque l'élévation de privilèges (`sudo`, `doas`, `su`…), les suppressions récursives de la racine du disque, du dossier personnel, de la racine du projet, de ses parents, de `.git` ou d'une cible indéterminable (`rm -r`, `Remove-Item -Recurse`, `rd /s`, `find -delete` sans filtre), les `chmod`/`chown -R` hors d'un sous-dossier du projet, les opérations git irréversibles (push forcé ou vers `main`/`master`, suppression distante, `reset --hard`, `clean -f`, `branch -D`, `checkout`/`restore` de fichiers, `stash clear`/`drop`, réécriture d'historique), le formatage et l'écriture brute sur un disque, l'arrêt de la machine, `curl … | sh` et la bombe fork.
- Hook `protect-secrets` (`hooks/protect-secrets.sh`, logique dans `hooks/lib/protect_secrets.py`) : bloque l'accès aux `.env*` (sauf modèles `.env.example`, `.env.sample`, `.env.template`, `.env.dist`), aux clés et certificats privés, aux clés SSH privées, aux fichiers d'identifiants et aux dossiers `.ssh`, `.gnupg`, `.aws` — via `Read`, `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, `Grep` et les commandes shell (jokers développés, liens symboliques résolus).
- Hook `confine-to-project` (`hooks/confine-to-project.sh`, logique dans `hooks/lib/confine_to_project.py`) : bloque les écritures, suppressions et déplacements hors du projet (dossiers temporaires tolérés), les écritures directes dans `.git/`, les installations globales (`npm -g`, `pip --user`), `git config --global` en écriture et toute cible indéterminable.
- Lanceur commun `hooks/lib/launcher.sh` : trouve Python 3.8+ et convertit tout échec en code 2 (échec fermé).
- Tests `tests/test_hooks.py` (lancés par `bash tests/run.sh`) : cas bloqués, cas autorisés et contournements pour chaque hook, échec fermé sur entrée illisible, tests de bout en bout des scripts `.sh` et cohérence de `hooks/hooks.json` / `.claude/settings.json`.
- CI `.github/workflows/tests.yml` : JSON, syntaxe Bash et ShellCheck, puis tests sous Linux (Python 3.8 et 3.13), macOS et Windows (Git Bash).
- Squelettes des skills `interview` (v0.2), `generate` (v0.2/v0.3) et `audit` (v0.5) : inactifs en v0.1, ils documentent le comportement prévu.
- `LICENSE` (MIT) et `.gitignore`.

### Modifié

- Les hooks surveillent aussi l'outil `PowerShell` de Claude Code (`hooks/hooks.json` et `.claude/settings.json`), que leur logique savait déjà analyser.
- `SECURITY.md` décrit précisément ce que bloque chaque hook et ses limites (interpréteurs, recherches récursives, variables d'environnement, écritures faites par un programme, modèles `.env.*`).
- CI : `actions/checkout` et `actions/setup-python` passent en v7 (fin de Node 20).

### Sécurité

- Les trois scripts de hooks existent désormais : les hooks déclarés bloquent réellement (code 2). Python 3.8+ est requis ; s'il est absent, toute action contrôlée est bloquée.
- Validation : tests automatiques sous Linux, macOS et Windows, scripts `.sh` compris. Un essai en session réelle de Claude Code reste à faire ; signalez tout écart comme une vulnérabilité (voir `SECURITY.md`).
- Limites connues des hooks (heuristiques) : le code exécuté par un interpréteur (`python -c`, `node -e`, scripts) n'est pas analysé ; les alias git et les fonctions shell ne sont pas résolus ; un `grep -r` ou un `Grep` sur un dossier entier peut lire un `.env` sans le nommer ; l'affichage des variables d'environnement (`env`, `printenv`) n'est pas bloqué.
- Limite connue : jusqu'au hook `model-router` (v0.2), le modèle fixé dans chaque agent peut être remplacé par l'orchestrateur, et un sous-agent qui a l'outil `Agent` peut lancer n'importe quel type d'agent.

## Feuille de route

- **0.6.0** — équipe du projet : recherche de domaine (agent `researcher`, dossier de domaine), profils d'équipe par domaine (logiciel, jeu, vidéo, rétro-ingénierie…), rôles spécialisés et leurs skills préchargés, skill `chef-de-projet` et commande `/mission`, critère de « fini » par domaine, niveaux d'autonomie, catalogue ECC proposé par défaut pour le logiciel et kit de base (voir `VISION.md`, sections 5 et 7).
- **0.7.0** — serveurs MCP (`kind: mcp-server` : version figée, auteur vérifié, analyse, accord), attribution par rôle, zone de contenu hostile du domaine et hooks associés.

[Non publié]: https://github.com/ElAmine01/ICP/compare/v0.6.0...HEAD
[0.6.0]: https://github.com/ElAmine01/ICP/releases/tag/v0.6.0
[0.5.0]: https://github.com/ElAmine01/ICP/releases/tag/v0.5.0
[0.4.0]: https://github.com/ElAmine01/ICP/releases/tag/v0.4.0
[0.3.0]: https://github.com/ElAmine01/ICP/releases/tag/v0.3.0
[0.2.0]: https://github.com/ElAmine01/ICP/releases/tag/v0.2.0
[0.1.0]: https://github.com/ElAmine01/ICP/releases/tag/v0.1.0
