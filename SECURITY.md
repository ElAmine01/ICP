# Politique de sécurité — project-forge

> **Statut : v0.4.0 — publiée.**
> Ce document dit clairement ce qui est protégé **et ce qui ne l'est pas**. Aucun système n'empêche totalement l'injection de prompt.

## 1. Modèle de menace

project-forge part du principe que Claude peut, à tout moment, recevoir une instruction malveillante ou se tromper, par exemple :

- du texte piégé dans un fichier du dépôt, une issue, une dépendance, une page web ou un skill externe (**injection de prompt**) ;
- une erreur de raisonnement qui le pousse à lancer une commande destructrice ;
- une demande ambiguë interprétée trop largement.

La défense ne repose donc **pas** sur la bonne volonté du modèle, mais sur des contrôles **déterministes** exécutés par Claude Code avant chaque action.

## 2. Les quatre niveaux d'action

| Niveau | Exemples | Traitement |
|---|---|---|
| **libre** | lire, chercher, lancer les tests | autorisé |
| **réversible** | modifier des fichiers, commit local, créer une branche | autorisé ou `ask` selon `.claude/profile.md` |
| **sensible** | installer une dépendance, accéder au réseau, ajouter un skill externe | `ask` (ou `deny`) — jamais autorisé d'office |
| **irréversible** | `push --force`, suppression hors git, déploiement, base de production, paiements | `deny` **et** bloqué par un hook |

## 3. Ce qui est protégé (v0.1)

Trois hooks `PreToolUse` déclarés dans `hooks/hooks.json`. Chaque script `hooks/*.sh` lance un module Python (`hooks/lib/*.py`, Python 3.8+, bibliothèque standard uniquement) qui lit l'événement JSON sur stdin et **bloque avec le code de sortie 2** (raison sur stderr). Échec fermé : entrée illisible, Python introuvable, module manquant ou erreur imprévue → blocage.

Les commandes sont découpées avant d'être jugées : enchaînements (`;`, `&&`, `||`, `|`), sous-shells, substitutions `$(…)`, `bash -c`, `eval`, `powershell -Command`, `cmd /c`, préfixes (`sudo`, `env`, `VAR=…`, `command`…), `xargs`, `find -exec`, suivi des `cd`. Les chemins sont résolus (variables connues, `~`, `..`, liens symboliques, chemins Git Bash).

| Hook | Outils surveillés | Ce qu'il bloque |
|---|---|---|
| `block-destructive.sh` | `Bash`, `PowerShell` | Élévation de privilèges (`sudo`, `doas`, `su`, `runas`…). Suppressions récursives (`rm -r`, `Remove-Item -Recurse`, `rd /s`, `find -delete` sans filtre) de la racine du disque, du dossier personnel, de la racine du projet, d'un parent du projet, de `.git`, d'un chemin hors du projet ou d'une cible indéterminable ; `chmod`/`chown -R` équivalents. Git irréversible : push forcé (`--force`, `-f`, `--force-with-lease`, `+branche`), push vers `main`/`master`, `--mirror`/`--all`, suppression distante, `reset --hard`, `clean` sans `-n`, `branch -D`, `checkout`/`restore` de fichiers, `stash clear`/`drop`, `filter-branch`, `reflog expire`, `gc --prune=now`. Disques et machine : formatage, partitionnement, `shred`, écriture brute sur un périphérique, arrêt ou redémarrage. Code exécuté depuis un tube (`curl … \| sh`) et bombe fork. Le message indique ce qui aurait été touché. |
| `protect-secrets.sh` | `Read`, `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, `Grep`, `Bash`, `PowerShell` | Tout accès (lecture, écriture, copie, envoi, `git add`…) à `.env*` (sauf les modèles `.env.example`, `.env.sample`, `.env.template`, `.env.dist`), `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.jks`, `*.keystore`, `*.ppk`, `*.kdbx`, clés SSH privées `id_*` (les `.pub` restent lisibles), `credentials.json`, `client_secret*.json`, `.netrc`, `.pgpass`, `.git-credentials`, `.pypirc`, `.npmrc`, `.htpasswd`, `.vault-token`, et aux dossiers `.ssh/`, `.gnupg/`, `.aws/`, `.docker/config.json`, `.kube/config`. Les jokers sont développés et les liens symboliques résolus. |
| `model-router.sh` (v0.2) | `Agent` (`Task`) | Lancement d'un agent du plugin (`project-forge:…`) avec un autre modèle que celui fixé dans son fichier `agents/<nom>.md` (`inherit` compris) ; type `project-forge:…` inconnu ; depuis un sous-agent du plugin, tout lancement autre que `analyst` → `explorer`. Le hook bloque au lieu de corriger ; Claude relance sans préciser de modèle. Les agents de l'utilisateur lancés depuis la conversation principale ne sont pas concernés. |
| `fetch-allowlist.sh` (v0.4) | `WebFetch`, `WebSearch` | Depuis l'agent `scout` : toute recherche web, et toute lecture d'une URL qui n'est pas en HTTPS sous un catalogue approuvé (`catalogs` de `registry/allowlist.json`, ou lignes `[skills.catalogues]` de `.claude/profile.md`). Comparaison stricte : même hôte sans sous-domaine, chemin égal ou en dessous segment par segment ; refus des identifiants dans l'URL, des ports, des `..` (même encodés), des barres obliques encodées et des caractères non ASCII (homoglyphes) ; un catalogue réduit à un hôte n'est pas retenu. Pour un dépôt `github.com/<o>/<r>`, `raw.githubusercontent.com/<o>/<r>` et `api.github.com/repos/<o>/<r>` sont admis. Depuis les autres agents du plugin : tout accès réseau. La conversation principale et les agents de l'utilisateur ne sont pas concernés (permissions habituelles). |
| `confine-to-project.sh` | `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, `Bash`, `PowerShell` | Toute écriture, suppression ou déplacement dont le chemin résolu sort du dossier du projet (`$CLAUDE_PROJECT_DIR`), y compris via `..`, `cd` ou liens symboliques ; les dossiers temporaires du système restent autorisés. Écritures directes dans `.git/`, dans `.claude/hooks/` (hooks de sécurité copiés dans le projet, v0.3 : seul `forge_tool.py install-hooks` les écrit) et dans `.claude/forge-quarantine/` (skills externes en quarantaine, v0.4 : seul `scripts/forge_quarantine.py` y écrit). Installations globales (`npm -g`, `pip --user`), `git config --global` en écriture. Toute cible indéterminable (variable inconnue, `cd` vers un dossier inconnu, `xargs`). |

Ces hooks sont couverts par des tests automatiques (`tests/test_hooks.py`, lancés par `bash tests/run.sh`) : cas bloqués, cas autorisés et tentatives de contournement (guillemets, variables, chemins relatifs, `sudo`, commandes enchaînées par `;`, `&&`, `||`, `|`, `bash -c`, `eval`, substitutions), échec fermé sur entrée illisible, et tests de bout en bout des scripts `.sh`. Les tests tournent dans GitHub Actions à chaque push, sous Linux (Python 3.8 et récent), macOS et Windows (Git Bash).

En complément, les règles `deny` de `.claude/settings.json` doublent une partie de ces protections au niveau des permissions. Une décision de blocage d'un hook `PreToolUse` s'applique **quel que soit le mode de permission**, y compris `bypassPermissions`.

**Principes appliqués aux composants des versions suivantes :**

- **Moindre privilège** : `reviewer`, `explorer` (v0.2) et `security` (v0.4) n'ont que `Read`, `Grep`, `Glob`. `scout` (v0.4), seul agent autorisé à lire du contenu externe, n'a ni `Bash` ni outil d'écriture et ne fait que de la découverte (métadonnées d'un catalogue au commit figé) ; il ne récupère jamais un skill. `generator` (v0.3) peut écrire mais n'a ni `Bash` ni réseau.
- **Délégation contrôlée** (v0.2) : seul `analyst` reçoit l'outil `Agent`, pour lancer des `explorer`. Le hook `model-router` bloque tout lancement d'un type d'agent non prévu, depuis un appelant non prévu, ou avec un autre modèle que celui fixé pour cet agent (voir [VISION.md](VISION.md), section 6).
- **Catalogues choisis par l'utilisateur** : le skill `research` (v0.4) ne cherche que dans les catalogues que l'utilisateur a lui-même indiqués (`[skills.catalogues]` de `.claude/profile.md`). Claude n'en ajoute aucun de sa propre initiative.
- **Défense en couches pour les skills externes** (v0.4) : commit figé par `git ls-remote` → découverte limitée aux métadonnées → accord de l'utilisateur → quarantaine au commit figé avec empreinte SHA-256 → **analyse automatique** : scanner de project-forge (filet), puis SkillSpector (NVIDIA, principal et obligatoire) en analyse statique et en passe LLM par le `claude` de l'utilisateur → agent `security` → adaptation (réécriture) → `reviewer` → accord final → inscription par `forge_tool.py adopt`. Chaque couche peut seulement **durcir** le verdict ; un blocage de l'analyse automatique est définitif. Détails : [VISION.md](VISION.md), section 4.
- **Provenance** : les catalogues sont choisis par l'utilisateur (`[skills.catalogues]` de `.claude/profile.md`) ; un skill n'est récupéré qu'à un commit figé, et ce qui est installé est tracé dans `.claude/forge.lock.json` (dépôt, commit, empreinte de l'original et de la version adaptée, verdicts), écrit par script et contrôlé par `forge_tool.py check`.
- **Mémoire protégée** : `.claude/lessons.md` n'est alimenté que par les corrections de l'utilisateur et les échecs constatés, jamais par du contenu externe.

## 4. Ce qui n'est PAS protégé

Soyons clairs sur les limites :

1. **L'injection de prompt n'est pas résolue.** Les hooks limitent les *conséquences* d'une instruction malveillante, pas son influence sur le raisonnement de Claude. Une action jugée *réversible* (modifier un fichier, committer localement) peut toujours être détournée.
2. **L'analyse des commandes est heuristique.** Les formes littérales de `bash -c`, `eval` et des substitutions sont analysées, mais une commande peut être obscurcie de façons qu'aucune analyse ne détecte complètement : chaîne construite dynamiquement, script écrit puis exécuté, code passé à un interpréteur (`python -c`, `node -e`, `perl -e` : son contenu n'est pas analysé), alias git, alias ou fonctions shell. Les tests couvrent les contournements connus, pas tous les contournements possibles.
3. **Les règles `deny` Bash ne sont pas une frontière de sécurité.** Pour un isolement réel (système de fichiers, réseau), utilisez en plus le **sandbox** de Claude Code ou un conteneur.
4. **Les serveurs MCP et outils tiers ne sont pas couverts** par les hooks de la v0.1 (matchers limités aux outils natifs listés ci-dessus).
5. **Les actions hors de Claude Code ne sont pas contrôlées** : vos propres commandes, vos scripts CI, vos hooks git.
6. **Un hook absent n'est pas un hook bloquant.** Une fois le script lancé, tout échec est converti en blocage (Python absent, module manquant, erreur). Mais si un script est supprimé ou si `bash` lui-même est introuvable (par exemple sous Windows sans Git Bash ni WSL), le code de sortie n'est pas 2 et **l'action passe**. Vérifiez que `bash` et Python 3.8+ sont disponibles.
7. **L'utilisateur garde la main.** Un utilisateur peut désactiver le plugin, modifier les hooks ou ajouter des règles `allow` dans `.claude/settings.local.json`. project-forge protège contre les erreurs de Claude, pas contre une décision volontaire de l'utilisateur.
8. **Les secrets déjà présents dans le contexte** (collés dans la conversation, affichés par une commande autorisée, présents dans un fichier au nom anodin) ne sont pas protégés par `protect-secrets.sh`, qui se fonde sur les noms et chemins de fichiers. En particulier : une recherche récursive sur un dossier entier (`grep -r`, outil `Grep` sans chemin ni filtre explicite) peut lire un `.env` sans le nommer ; l'affichage des variables d'environnement (`env`, `printenv`, `Get-ChildItem env:`) n'est pas bloqué ; un programme du projet (`npm run dev`, tests) peut lire ses propres secrets et les afficher.
9. **La liste blanche (v0.4) garantit la provenance, pas l'innocuité.** Un skill figé et vérifié peut contenir une erreur ou une instruction piégée ; il reste soumis aux vérifications et à l'accord de l'utilisateur.
10. **Le choix des catalogues revient à l'utilisateur.** project-forge n'évalue pas la fiabilité d'un catalogue. La popularité (étoiles, installations) peut être gonflée et un nom connu peut être imité : elle ne sert qu'à départager deux candidats.
11. **L'agent `security` peut être trompé.** C'est une IA qui lit un texte potentiellement hostile. Il complète l'analyse automatique, il ne la remplace pas, et il ne peut pas débloquer un verdict. « Rien de suspect détecté » ne prouve pas qu'un skill est sûr. Le vrai rempart reste l'analyse automatique suivie de **votre** décision.
12. **L'analyse automatique détecte des motifs connus**, pas toutes les formes d'attaque (instructions formulées de façon anodine, attaques en plusieurs étapes réparties dans plusieurs fichiers). C'est vrai pour SkillSpector comme pour le scanner de project-forge.
13. **Le contrôle des sous-agents dépend de ce que Claude Code transmet.** Le hook `model-router` (v0.2) contrôle le modèle demandé au lancement d'un agent du plugin et la délégation (seul `analyst` lance des agents, et seulement des `explorer`). Il **bloque** au lieu de corriger, car la réécriture de la demande par un hook n'est pas fiable pour l'outil `Agent`. Limites : (a) l'appelant est identifié par les champs `agent_id` / `agent_type` de l'événement ; si une version de Claude Code ne les transmet pas, seuls le type d'agent et le modèle demandés sont contrôlés ; (b) le hook juge le modèle **demandé**, pas celui sur lequel l'agent tourne réellement (Claude Code peut basculer de modèle en cours de route, par exemple en cas de surcharge) ; (c) les agents de l'utilisateur lancés depuis la conversation principale ne sont pas concernés ; (d) le modèle de référence est lu dans `agents/*.md` : modifier ces fichiers modifie la règle.
14. **Le modèle principal n'est pas contrôlé.** project-forge ne change pas le modèle choisi par l'utilisateur pour la conversation principale.
15. **Les écritures faites par un programme ne sont pas suivies.** `confine-to-project.sh` juge les cibles visibles dans la commande (redirections, arguments des commandes connues). Ce qu'un script, un interpréteur ou un outil de build écrit de lui-même échappe au contrôle. Les installations de paquets hors environnement virtuel (`pip install` sans `--user`) ne sont pas bloquées ; elles sont soumises à l'accord de l'utilisateur via les règles `ask` de `.claude/settings.json`.
16. **Les modèles `.env.example`, `.env.sample`, `.env.template` et `.env.dist` restent accessibles.** Ils sont censés ne contenir aucune valeur réelle ; n'y mettez jamais de secret.
17. **Les hooks copiés dans un projet (v0.3) ne sont protégés que pendant les sessions de Claude Code.** `confine-to-project` empêche Claude de les modifier, et `forge_tool.py check` détecte toute différence avec le plugin. Mais une personne, un autre outil ou un commit peut les changer : relisez les modifications de `.claude/hooks/` dans vos revues de code. Ils ne se mettent pas à jour seuls : après une mise à jour du plugin, relancez `forge_tool.py install-hooks`.
18. **Les règles, skills et agents générés (v0.3) sont des consignes.** `forge_tool.py check` vérifie mécaniquement leurs en-têtes (outils, modèle, justification, absence de secret visible), et `reviewer` relit leur contenu. Aucun des deux ne garantit que la consigne est juste ou que Claude la suivra : ce qui doit toujours s'appliquer passe par un hook.
19. **Le hook `fetch-allowlist` (v0.4) a les mêmes limites d'identification que `model-router`** : il reconnaît `scout` par les champs `agent_id` / `agent_type` de l'événement. Il se fie aussi à `.claude/profile.md`, que Claude peut modifier : une instruction piégée pourrait pousser Claude à y ajouter un catalogue. Relisez la ligne `[skills.catalogues]` de vos revues de code ; le contenu lu reste de toute façon soumis à la quarantaine, au scanner, à l'agent `security` et à votre accord. Enfin, `WebFetch` renvoie un texte reformulé par un modèle, pas le fichier exact : il sert à la découverte, jamais à la récupération, qui passe par `scripts/forge_quarantine.py` (commit figé, empreinte SHA-256).
20. **SkillSpector (v0.4) est un logiciel tiers que vous installez vous-même.** project-forge ne l'installe pas, n'en fige pas la version (elle est seulement notée dans `scan.json` et `forge.lock.json`) et le trouve par le `PATH` : un exécutable `skillspector` remplacé sur votre poste serait cru. Sa passe statique (`--no-llm`) n'envoie rien à un modèle, mais son contrôle des dépendances (SC4) peut interroger OSV.dev avec les noms et versions des paquets du skill, sauf si vous configurez des copies locales (`SKILLSPECTOR_OSV_DB_PATH`). Une couverture partielle non fatale ou « complète avec réserves » (fichier cité mais absent, expression trop complexe pour son analyseur) n'est **pas** bloquante : ces passages sont signalés « à surveiller » et relus par `security`, puis par vous. Sans SkillSpector, aucun skill externe ne peut être ajouté.
21. **L'adaptation lit le contenu externe.** L'agent `generator` réécrit le skill à partir des fichiers en quarantaine : une instruction piégée qui aurait échappé aux couches précédentes pourrait l'influencer. Il n'a ni `Bash` ni réseau, la version adaptée est relue par `reviewer`, contrôlée par `forge_tool.py check`, et vous la voyez avant l'inscription.
22. **La passe LLM de SkillSpector (v0.4) envoie le skill au modèle Claude de votre compte.** Elle passe par votre binaire `claude` (fournisseur `claude_cli`), que SkillSpector lance sans outils, sans réglages ni serveurs MCP, dans un dossier temporaire. Le contenu du skill part donc vers Anthropic, comme tout ce que lit Claude Code, et consomme votre quota (le modèle est le vôtre, ou `SKILLSPECTOR_MODEL`). Un skill piégé peut tromper ce modèle comme il peut tromper `security` : la passe LLM peut seulement **ajouter** des blocages, jamais en retirer, et elle n'est lancée que si rien n'a encore bloqué. Absente, dégradée ou incomplète, elle bloque. Le binaire `claude` est trouvé par le `PATH`, comme `skillspector`.
23. **Les règles fixes ne seront jamais complètes.** La simulation de la v0.4 (`tests/simulate_traps.py` : 15 skills piégés, 2 témoins) montre que les couches se complètent : la passe statique de SkillSpector ne bloquait que 4 pièges sur 15 (ceux qui visent l'IA lui échappaient) ; le filet de project-forge, renforcé, les bloque tous. Mais ces pièges ont été écrits en connaissant les règles : un attaquant patient trouvera une forme qui passe. Le vrai rempart reste l'ensemble des couches et **votre** décision. La passe LLM n'a pas encore été mesurée par cette simulation : relancez-la avec `claude` installé.
24. **Le filet bloque aussi des formes légitimes.** Un `` `curl …` `` en code Markdown est lu comme une substitution de commande ; un import dynamique (`importlib.import_module`), un commentaire HTML contenant une adresse, ou un fichier qui télécharge puis exécute un script sont bloqués même sans intention malveillante. C'est un choix : en cas de doute, project-forge refuse, et vous pouvez écrire vous-même un skill équivalent.

## 5. Signaler une vulnérabilité

- **Ne publiez pas** de détails exploitables dans une issue publique.
- Utilisez le **signalement privé de vulnérabilité de GitHub** (onglet *Security* → *Report a vulnerability*) du dépôt, dès sa publication.
- Indiquez : version, hook concerné, commande ou entrée qui contourne le contrôle, comportement attendu et observé.

Un contournement de hook est traité comme une vulnérabilité : il sera corrigé **avec un test de non-régression** dans `tests/`.

## 6. Versions prises en charge

| Version | Prise en charge |
|---|---|
| 0.4.x | ✅ correctifs de sécurité |
| 0.3.x | ❌ (passez en 0.4) |
| 0.2.x | ❌ (passez en 0.4) |
| 0.1.x | ❌ (passez en 0.4) |
| < 0.1 | ❌ |

Historique des changements : [CHANGELOG.md](CHANGELOG.md). Principes du projet : [VISION.md](VISION.md).
