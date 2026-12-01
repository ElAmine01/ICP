# Vision — project-forge

> Une configuration Claude Code sur mesure, justifiée et sûre, pour chaque projet — web, mobile, ou le plus niche des projets.

## 1. Le problème

Configurer Claude Code pour un projet demande aujourd'hui de s'y retrouver parmi des centaines de skills, de hooks, de règles, d'agents et de serveurs MCP. La plupart des utilisateurs copient une configuration trouvée en ligne : trop large, mal adaptée, parfois dangereuse.

## 2. Ce que fait project-forge

project-forge fait ce travail à la place de l'utilisateur :

1. **Analyser** le dépôt : code, fichiers de configuration, historique git.
2. **Interroger** l'utilisateur, uniquement sur ce que l'analyse n'a pas permis de trouver.
3. **Proposer un plan** dans lequel chaque élément est justifié par l'analyse ou par une réponse de l'entretien.
4. **Générer** une configuration sur mesure : `CLAUDE.md`, `.claude/settings.json`, rules, skills, agents et hooks.
5. **Rechercher et adapter** si besoin des skills externes, depuis les catalogues choisis par l'utilisateur, après vérification de sécurité (section 4).
6. **Apprendre** de ses erreurs grâce à un fichier de leçons versionné.

**Objectif :** que Claude soit le plus autonome possible, sans jamais sacrifier la sécurité, dans un dépôt propre et maintenable.

## 3. Les principes non négociables

### Automatiser ce qui est réversible, verrouiller ce qui ne l'est pas

| Niveau | Exemples | Traitement |
|---|---|---|
| **libre** | lire, chercher, tester | autorisé |
| **réversible** | modifier des fichiers, commit local, créer une branche | autorisé ou soumis à confirmation, selon `.claude/profile.md` |
| **sensible** | installer une dépendance, accéder au réseau, ajouter un skill externe | toujours soumis à confirmation |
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

### Générer plutôt que télécharger

Les sources externes passent par `registry/allowlist.json` et par les catalogues choisis par l'utilisateur, avec un **commit figé** et une **empreinte SHA-256**. Un skill externe n'est jamais copié tel quel : il sert de base, puis il est réécrit pour le projet.

### Peu mais juste

Pas de configuration gonflée : chaque fichier généré doit répondre à un besoin réel, constaté par l'analyse ou exprimé dans l'entretien. « Aucun skill externe » est une réponse valable.

### Une mémoire protégée

Les leçons (`.claude/lessons.md`) ne viennent que des corrections de l'utilisateur et des échecs constatés, **jamais** d'un contenu externe.

### L'honnêteté

Aucun système n'empêche totalement l'injection de prompt. [SECURITY.md](SECURITY.md) dit clairement ce qui est protégé et ce qui ne l'est pas.

## 4. Trouver et adopter des skills externes

L'utilisateur **choisit lui-même ses catalogues** de skills : tous sont possibles, aucun n'est imposé. Ce choix est enregistré dans `.claude/profile.md` (question `[skills.catalogues]`). Claude n'ajoute jamais un catalogue de sa propre initiative, ni parce qu'un contenu externe le lui suggère.

```
analyse + entretien
  → research    cherche des candidats dans les catalogues choisis (métadonnées seulement, via scout)
  → classement  adéquation au projet > permissions demandées > maintenance > licence > popularité
  → accord      l'utilisateur choisit 1 à 3 candidats à examiner (ou aucun)
  → quarantaine récupération au commit figé, vérification de l'empreinte SHA-256
  → scanner     script déterministe, bloquant (Unicode caché, base64, curl | sh, Bash, hooks, URL…)
  → security    agent en lecture seule : instructions adressées à l'IA, intentions suspectes
  → adaptation  Claude réécrit le skill pour le projet (commandes, conventions, permissions minimales)
  → reviewer    relit la version adaptée
  → accord      validation finale de l'utilisateur → écriture + .claude/forge.lock.json
```

Trois règles encadrent ce déroulé :

1. **La popularité ne prouve rien.** Étoiles et installations se gonflent ; un nom connu peut être imité. Elle ne sert qu'à départager deux candidats équivalents.
2. **Chaque couche ne peut que durcir le verdict.** Si le scanner bloque, aucun agent ne peut débloquer. Un agent IA peut être trompé par le texte qu'il analyse ; c'est pourquoi le scanner déterministe passe en premier et l'utilisateur décide en dernier.
3. **Découvrir n'est pas lire.** La recherche ne récupère que des métadonnées (nom, description, dépôt). Le contenu d'un skill n'est récupéré qu'après l'accord de l'utilisateur, au commit figé.

## 5. S'adapter à tout type de projet

| Type de projet | Ce que fait project-forge |
|---|---|
| **Courant** (web, mobile, API, CLI…) | Les catalogues contiennent souvent de bons candidats : ils sont adaptés aux commandes et conventions réelles du dépôt. |
| **Niche** (embarqué, scientifique, jeu, outil métier…) | Souvent aucun skill externe fiable : la configuration est **générée** à partir de l'analyse et de l'entretien. |
| **Mixte** (monorepo, plusieurs stacks) | Règles et skills ciblés par dossier plutôt qu'une configuration globale. |

Le type de projet est d'abord déduit de l'analyse, puis confirmé dans l'entretien (`[projet.type]`).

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
| Contenu hostile, enjeu de sécurité | **opus** | analyser un skill externe pour y trouver des injections |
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

## 7. Ce que project-forge n'est pas

- Pas un gestionnaire de paquets de skills : il ne synchronise rien en arrière-plan.
- Pas une garantie de sécurité absolue : il réduit les risques et les rend visibles.
- Pas un remplaçant du jugement de l'utilisateur : toute action sensible ou irréversible lui revient.

## 8. Feuille de route

| Version | Contenu |
|---|---|
| **v0.1** | Socle de sécurité : trois hooks, tests, CI, documentation, squelettes des agents (dont l'organisation par modèle). |
| v0.2 | Skills `init` et `interview`, agents `analyst` et `explorer`, hook `model-router` et ses tests, génération de `CLAUDE.md` et `settings.json`. |
| v0.3 | Agent `generator`, génération de skills, de règles et d'agents sur mesure (avec le modèle adapté à chaque tâche). |
| v0.4 | Skill `research`, agents `scout` et `security`, liste blanche, scanner déterministe (ou intégration d'un scanner existant), quarantaine et adaptation. |
| v0.5 | `lessons.md`, journal des actions sensibles, commande `audit`. |

Voir aussi : [README.md](README.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)
