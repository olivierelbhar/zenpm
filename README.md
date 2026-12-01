# ZenPM 🧘

**Un agent IA qui trie les retours clients d'un SaaS B2B et aide le PM à prioriser.**
Use case « Product Builder » Thiga, par Olivier Elbhar.

> **Essayer sans rien installer**
> 1. Ouvrez la messagerie **SLAQ** : https://n8n-production-de554ac5.up.railway.app/webhook/zenpm
> 2. Postez une demande dans #remontées-produit (un bug, une idée), puis cliquez sur « Analyser maintenant ».
> 3. Une à trois minutes plus tard, voyez-la triée, évaluée et classée dans le [backlog Notion](https://mellow-equinox-1c7.notion.site/ZenPM-Use-case-Thiga-42475cfc944d81ebb78afbd99b9966a2) : le bug dans le kanban, l'idée dans le board de discovery.
> 4. En message direct, demandez à ZenPM ce qui a changé.
>
> L'installation chez vous (environ 30 minutes) est décrite plus bas.

### La démo en 1 min 30

[![Aperçu de la démo animée de ZenPM](docs/demo/apercu.jpg)](docs/demo/zenpm-demo.mp4)

Cliquez sur l'image pour lancer la vidéo (MP4, 1 min 28) : un bug et une idée postés dans SLAQ, triés et évalués par Claude, rangés dans le backlog Notion, puis la question du PM à ZenPM.

Musique : Vil Drmz, « Yzakaia ».

Les demandes arrivent de partout (emails, tickets, commentaires, formulaire). ZenPM :

1. **trie** chaque demande : bug, idée de fonctionnalité, ou hors sujet (question, remerciement) ;
2. **regroupe les doublons**, même formulés différemment, et les rattache aux sujets déjà connus ;
3. **évalue** : criticité pour un bug (gravité × portée), score RICE et lien avec les OKR pour une idée ;
4. **rédige** le ticket du bug ou la user story de l'idée, avec critères d'acceptation, estimation et contrôle INVEST ;
5. **rattache** chaque idée à une initiative ou un bet ; le PM corrige par glisser-déposer, et sa correction n'est jamais écrasée ;
6. **reclasse** : deux classements séparés (bugs par criticité, idées par RICE), avec l'évolution ▲ ▼ 🆕.

Le PM l'interroge ensuite dans un chat : « pourquoi cette idée passe devant ? », « et si l'effort passait à 2 semaines ? ».

Un bug qui ressemble à une panne en cours (plusieurs clients bloqués, sans contournement, depuis peu) porte un **signal d'incident** : ZenPM ne le déclare pas, il prévient. Les incidents se gèrent hors backlog, dans l'outil d'incident.

Le tout se pilote depuis une **messagerie d'équipe** (une page servie par n8n) : le customer care ou les ops postent un retour dans le canal # remontées-produit, et le PM discute avec ZenPM en message privé.

> **Claude estime, Notion calcule, le PM décide.** Claude fournit des éléments d'entrée justifiés ; des formules Notion visibles et modifiables en tirent le score et la priorité. Le PM valide tout.

## Comment c'est construit

| Brique | Rôle |
|---|---|
| **Notion** | Les données et les règles : requêtes, kanban des bugs, idées (façon Jira Product Discovery), initiatives et bets, OKR, formules de score |
| **n8n** | L'orchestration, en 3 workflows visuels : analyser les requêtes, recevoir une demande (formulaire ou messagerie), discuter avec l'agent ; n8n sert aussi la page de la messagerie |
| **Claude** (API Anthropic) | La compréhension et la rédaction : tri, estimations justifiées, tickets, stories, réponses du chat |

Choix assumé : des outils qu'un PM non développeur peut expliquer, modifier et faire vivre seul.

## Contenu du dépôt

```
workflows/                      Les 3 workflows à importer dans n8n
  1-analyser-les-requetes.json  Tri, regroupement, évaluation, rattachement, classements
  2-formulaire-de-demande.json  Dépôt d'une demande : formulaire public ou messagerie
  3-discuter-avec-l-agent.json  Chat avec l'agent (lecture seule) et page de la messagerie
interface/zenpm.html            La messagerie d'équipe (canal # remontées-produit + message privé ZenPM)
contexte_produit.md             Le contexte envoyé à Claude (produit fictif « Cadence »)
donnees/requetes_demo.csv       Les 27 requêtes de démo
docs/PRD.md                     Le PRD du projet
docs/regles-de-priorisation.md  Les formules et les deux classements
docs/cas-de-test.md             La recette : 12 cas pièges et leur résultat attendu
tests/                          Banc de test sans clé : faux Notion et faux Claude
outils/gen_workflows.py         Le script qui génère les fichiers de workflows
```

## Installation (environ 30 minutes)

### Ce qu'il vous faut
- Un compte Notion (gratuit) ;
- une clé API Claude (console.anthropic.com, quelques euros de crédit suffisent) ;
- Docker Desktop, pour lancer n8n gratuitement sur votre machine.

### 1. Dupliquer l'espace Notion
1. Ouvrez le [modèle ZenPM](https://mellow-equinox-1c7.notion.site/ZenPM-Use-case-Thiga-42475cfc944d81ebb78afbd99b9966a2) et cliquez sur **Dupliquer** (en haut à droite) pour le copier dans votre espace. Il contient les requêtes de démo, déjà analysées.
2. Sur notion.so/profile/integrations, créez une intégration interne et copiez son jeton.
3. Sur la page « ZenPM — Use case Thiga » dupliquée : menu ••• → **Connexions** → ajoutez votre intégration. Sans cette étape, n8n reçoit « object not found ».
4. Notez l'identifiant de chaque base. Ouvrez la base en pleine page et copiez son lien : l'identifiant est la suite de 32 caractères avant le `?`. Il vous en faut cinq : Requêtes entrantes, Bugs (kanban), Idées (Product Discovery), Initiatives et bets, OKR.

### 2. Lancer n8n avec Docker
```
docker volume create n8n_data
docker run -it --rm --name n8n -p 5678:5678 -e GENERIC_TIMEZONE="Europe/Paris" -e TZ="Europe/Paris" -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
```
Ouvrez http://localhost:5678 et créez votre compte administrateur local.

### 3. Créer les deux identifiants dans n8n
Menu **Credentials** → **Add credential** :
- type « Notion API », avec le jeton de l'intégration, nommé exactement **Notion · ZenPM** ;
- type « Anthropic », avec la clé Claude, nommé exactement **Claude · ZenPM**.

### 4. Importer les workflows
**Workflows** → **Import from File**, pour chacun des trois fichiers du dossier `workflows/`. Ouvrez-les et, dans **chaque** nœud Notion ou Claude, **choisissez** l'identifiant dans la liste, même si son nom est déjà affiché : à l'import, n8n affiche le nom mais ne relie pas l'identifiant (erreur « Credentials not found » sinon). Workflow 1 : 13 nœuds Notion et 3 nœuds Claude ; workflow 2 : 1 nœud ; workflow 3 : le nœud Claude et les 5 outils.

Autre piège de l'import par l'interface : n8n peut remplacer le chemin des webhooks par un code aléatoire. Vérifiez le champ **Path** de ces nœuds et retapez-le si besoin : `zenpm-analyser` (workflow 1, « 💬 SLAQ · Analyser maintenant »), `zenpm-requete` (workflow 2, « 💬 Messagerie · nouvelle demande »), `zenpm-dialogue` et `zenpm` (workflow 3, « 💬 SLAQ · question à ZenPM » et « 🖥 Messagerie · ouvrir la page »).

### 5. Brancher vos bases Notion
- **Workflow 1** : nœud **⚙️ Paramètres**, remplacez `db_requetes`, `db_bugs`, `db_idees`, `db_initiatives` et `db_okr` par vos identifiants.
- **Workflow 2** : nœud **⚙️ Paramètres**, remplacez `db_requetes`.
- **Workflow 3** : dans les 5 outils « Lire les … », choisissez la base correspondante.

Si le modèle Claude indiqué dans ⚙️ Paramètres (workflow 1) et dans le nœud « Claude » (workflow 3) est refusé, choisissez un modèle Sonnet dans la liste.

### 6. Lancer
- **Publiez les trois workflows** (bouton **Publish**). C'est tout : l'analyse tourne seule toutes les 2 minutes et traite les requêtes « Nouveau ». Au premier passage, le kanban des bugs et les idées se remplissent en quelques minutes, et la vue « Par initiative » range les idées par pari. Pour une analyse immédiate : bouton « Analyser maintenant » de la messagerie, ou **Execute workflow** dans le workflow 1.
- **Messagerie d'équipe** : publiez (bouton **Publish**) les workflows 2 et 3, puis ouvrez **http://localhost:5678/webhook/zenpm**. Dans le canal # remontées-produit, choisissez au nom de qui vous publiez (customer care, ops ou un client en canal partagé) et postez un retour : il arrive dans Requêtes au statut « Nouveau ». En message privé, posez vos questions à ZenPM. La page fonctionne aussi en ouvrant directement `interface/zenpm.html` dans le navigateur.
- **Formulaire et chat seuls** : l'URL du nœud 📝 Formulaire (workflow 2) et celle du nœud 💬 Chat (workflow 3) restent disponibles.

Pour rejouer la démo à zéro : supprimez les pages des bases Bugs et Idées, puis repassez les requêtes au statut « Nouveau ».

## Tester

- **Avec le vrai Claude** : la table Notion « Cas de test » (et `docs/cas-de-test.md`) liste 12 cas pièges avec le résultat attendu. On saisit la requête par le formulaire, on lance l'analyse, on note le résultat.
- **Sans clé, en local** : le dossier `tests/` contient un faux Notion et un faux Claude qui permettent de vérifier toute la tuyauterie des workflows. Voir `tests/README.md`.

## Garde-fous
- Le format de réponse de Claude est imposé, et un nœud de contrôle refuse toute réponse qui oublie une requête, invente un sujet, un OKR, une initiative ou une zone produit, avant toute écriture dans Notion.
- Chaque estimation porte une justification qui cite les requêtes, un niveau de confiance et des questions ouvertes.
- « Verrouillé PO » fige les valeurs d'un bug ou d'une idée ; un rattachement d'initiative fait par le PM n'est jamais modifié.
- L'agent du chat ne fait que lire.
- Verrou anti-doublons : chaque analyse marque les requêtes qu'elle prend en charge (colonne « Prise en charge ») ; une analyse lancée en parallèle les ignore. Une prise en charge de plus de 15 minutes est libérée (analyse interrompue).
- Le signal d'incident est une alerte, jamais une déclaration : c'est l'astreinte qui décide.

## Limites connues
- Notion renvoie au plus 100 lignes par lecture : suffisant pour la démo, à paginer en production.
- Une requête qui mêle un bug et une idée est rattachée à un seul sujet.
- Le reach est estimé à partir du contexte produit, sans données d'usage réelles.
- Notion simule Jira et Jira Product Discovery ; en production, on écrirait directement dans Jira.

## Sécurité
Aucune clé n'est stockée dans ce dépôt : les workflows ne contiennent que le **nom** des identifiants à créer dans n8n.
