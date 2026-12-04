# PRD · ZenPM

> **En une phrase :** ZenPM est un agent IA qui trie les demandes multicanales d'un SaaS B2B, regroupe les doublons, priorise bugs et idées avec des règles visibles, rédige tickets et user stories, et rattache les idées aux initiatives. Le PM garde la décision.

| | |
|---|---|
| Statut | Prototype fonctionnel, premier lancement réel à faire |
| Auteur | Olivier Elbhar, Senior PM |
| Contexte | Projet personnel de product builder |
| Produit simulé | Cadence, SaaS B2B de gestion de projet (180 comptes, environ 4 000 utilisateurs actifs, 2 squads de 4 devs) |

## 1. Le problème

Les demandes arrivent de partout : emails clients, tickets du customer care, remontées des ops, commentaires, formulaires. Le PM passe un temps important à les lire, à reconnaître les doublons formulés différemment, à décider si c'est un bug ou une idée, puis à les estimer et les classer.

Ce que j'observe chez Believe, où j'ai mis en place la collecte (formulaire Slack des ops vers un kanban bugs Jira, board customer care vers Jira Product Discovery) : **la collecte est outillée, la priorisation ne l'est pas.** Résultat :

- des doublons qui gonflent le backlog sans que leur poids réel soit visible ;
- des priorités décidées à l'intuition, difficiles à expliquer aux équipes qui ont fait la demande ;
- des idées qui s'accumulent sans être rangées par initiative ou par pari ;
- un délai long entre l'arrivée d'une demande et une réponse claire.

## 2. Pour qui

| Persona | Ce qu'il veut | Ce que ZenPM lui apporte |
|---|---|---|
| PM / PO | Savoir quoi faire ensuite et pouvoir le justifier | Bugs et idées triés, estimés, classés, avec la justification et les questions ouvertes |
| Customer care | Que les demandes des clients soient entendues | Un formulaire unique, une demande rattachée et visible dans le classement |
| Ops | Faire corriger vite ce qui bloque | Un bug évalué en criticité, P0 en tête du kanban |
| Équipe de dev | Des tickets et des stories prêts à estimer | Étapes de reproduction, critères Gherkin, estimation en points, contrôle INVEST |
| Client | Une réponse à sa demande | Indirect : délai de traitement plus court |

## 3. Objectifs et indicateurs

Cibles proposées, à confirmer après quelques semaines d'usage avec un vrai PM.

| Objectif | Indicateur | Cible proposée |
|---|---|---|
| Réduire le délai de traitement | Temps entre l'arrivée d'une demande et son classement | Moins de 10 minutes (contre plusieurs jours en tri manuel) |
| Des propositions fiables | Part des évaluations validées par le PM sans correction | 70 % ou plus |
| Un bon rangement | Part des idées que le PM déplace vers une autre initiative | Moins de 20 % |
| Un backlog sans doublons | Part des nouvelles demandes rattachées à un sujet existant | Suivie, pas de cible : elle mesure le poids réel des besoins |
| Libérer du temps PM | Temps hebdo passé au tri et à l'estimation | Divisé par deux |

## 4. Hors périmètre

- L'agent ne décide jamais : il n'écrit que des propositions et ne change pas un statut au-delà de « À trier » ou « Nouvelle ».
- Pas de création d'initiative ni de bet par l'agent.
- Pas de réponse automatique aux clients.
- Pas de connexion directe à Jira dans le prototype : Notion simule le kanban Jira et Jira Product Discovery.
- Pas d'analyse de données d'usage réelles : le reach est estimé à partir du contexte produit.
- Pas de gestion d'incident : l'agent signale un bug qui ressemble à une panne en cours, mais la déclaration, la sévérité et la communication restent dans l'outil d'incident (incident.io, par exemple), entre les mains de l'astreinte.

## 5. La solution

### Le parcours d'une demande

1. Une demande arrive dans « Requêtes entrantes » (formulaire public ou saisie), au statut « Nouveau ».
2. L'agent la classe : bug ou idée, zone produit, titre précis. Il regroupe les doublons et repère les sujets déjà connus.
3. Un bug va dans le kanban des bugs ; une idée va dans la product discovery.
4. L'agent évalue : criticité pour un bug, RICE et lien OKR pour une idée. Il rédige le ticket ou la user story et propose l'initiative ou le bet de l'idée.
5. Notion calcule les scores et les priorités avec des formules fixées par le PM ; n8n recalcule les deux classements et affiche l'évolution (▲ ▼ 🆕).
6. Le PM valide, corrige une valeur, verrouille un sujet ou déplace une idée vers une autre initiative.
7. Le PM interroge l'agent dans un chat : pourquoi, et si, combien de capacité pour les bugs.

### Les entités

| Base Notion | Équivalent chez Believe | Contenu |
|---|---|---|
| Requêtes entrantes | Formulaire Slack, board customer care | Verbatim, demandeur, origine, canal, statut, lien vers le bug ou l'idée |
| Bugs (kanban) | Kanban bugs Jira | Gravité, portée, contournement, score, P0 à P3, ticket |
| Idées (Product Discovery) | Jira Product Discovery | RICE, lien OKR, priorité, MoSCoW, user story, initiative |
| Initiatives et bets | Initiatives et bets JPD | Périmètre, OKR, idées rattachées, score cumulé |
| OKR | Roadmap | Objectifs et key results, actifs ou non |

### Les règles de priorisation

Principe : **Claude estime, Notion calcule, le PM décide.** Claude fournit des éléments d'entrée justifiés ; une formule visible et modifiable en tire le score. Deux analyses du même sujet donnent donc la même priorité pour les mêmes entrées. Détail dans [regles-de-priorisation.md](regles-de-priorisation.md).

| Sujet | Score | Priorité |
|---|---|---|
| Bug | Gravité (1 à 4) × portée (1 à 3), +1 sans contournement | P0 dès 10, P1 dès 7, P2 dès 4, sinon P3 |
| Idée | Reach × Impact × Confidence / Effort, × 1,5 si lien « Fort » avec un OKR actif | High dès 300, Medium dès 80, sinon Low ; Won't sous 15 |

Deux classements séparés : un bug se juge sur sa criticité, une idée sur sa valeur. On ne les compare jamais sur le même score ; la part de capacité donnée à chacun reste une décision du PM.

## 6. Fonctionnalités

### F1. Collecter les demandes
En tant que membre du customer care, je veux déposer une demande dans un formulaire unique afin qu'elle arrive chez l'équipe produit sans relance.
- Étant donné le formulaire public, quand j'envoie nom, profil et message, alors une requête « Nouveau » est créée avec le canal « Formulaire ».
- Étant donné un champ obligatoire vide, quand j'envoie, alors le formulaire refuse et indique le champ manquant.

### F2. Trier et regrouper
En tant que PM, je veux que chaque demande soit classée et rapprochée des demandes identiques afin de voir le poids réel de chaque besoin.
- Étant donné trois demandes formulées différemment sur le Gantt mobile, quand l'analyse tourne, alors elles donnent une seule idée avec trois requêtes rattachées.
- Étant donné une demande sur un bug déjà connu, quand l'analyse tourne, alors elle rejoint ce bug au lieu d'en créer un nouveau.
- Étant donné un remerciement ou une question d'usage, quand l'analyse tourne, alors la requête passe en « Traité » avec la raison, sans sujet créé. Les questions d'usage alimenteront à terme un référentiel (voir F8).
- Étant donné une réponse de Claude qui oublie une requête ou cite un sujet inexistant, quand elle est contrôlée, alors rien n'est écrit dans Notion et l'erreur est affichée.

### F3. Évaluer un bug et rédiger le ticket
En tant que PM, je veux une criticité argumentée et un ticket prêt afin de décider vite si le bug entre dans le sprint.
- Étant donné un bug, quand il est évalué, alors gravité, portée et contournement sont renseignés avec une justification qui cite les requêtes.
- Étant donné un bug bloquant pour un gros compte sans contournement, quand Notion calcule, alors il est P0 et en tête du kanban.

### F3 bis. Signaler un incident probable
En tant que PM, je veux être alerté quand des remontées ressemblent à une panne en cours afin que l'astreinte la déclare sans attendre le prochain tri du backlog.
- Étant donné plusieurs clients bloqués, sans contournement, avec un vocabulaire de rupture récente (« depuis ce matin », « depuis la mise à jour »), quand le bug est évalué, alors « Signal incident » est coché avec la raison.
- Étant donné un bug ancien, isolé ou contournable, quand il est évalué, alors aucun signal n'est levé.
- Étant donné un signal, quand le PM interroge ZenPM sur les priorités, alors le signal est cité en premier, avec le rappel que la déclaration est une décision humaine.

Pourquoi un signal et pas une déclaration : bugs, idées et incidents sont trois circuits. Le backlog, c'est ce qu'on choisit de faire ; l'incident, c'est ce qui nous choisit. Il se traite hors sprint, avec ses propres règles. Les remontées clients sont un capteur précieux pour les pannes que le monitoring ne voit pas (un export qui tourne dans le vide, des dates décalées), mais l'agent n'a ni la vitesse ni la légitimité pour déclarer.

### F4. Évaluer une idée et la rattacher à une initiative
En tant que PM, je veux que chaque idée soit estimée en RICE et rangée dans la bonne initiative afin de piloter par pari plutôt que par liste.
- Étant donné une nouvelle idée, quand elle est évaluée, alors reach, impact, confidence, effort, lien OKR, user story, critères et contrôle INVEST sont renseignés.
- Étant donné une idée sans initiative, quand elle est évaluée, alors l'agent propose l'initiative ou le bet qui la couvre et écrit pourquoi.
- Étant donné qu'aucune initiative ne convient, quand elle est évaluée, alors l'initiative reste vide et la justification le dit.
- Étant donné une idée que le PM a déplacée vers un autre bet, quand une nouvelle analyse tourne, alors son initiative ne change pas.

### F5. Reprioriser
En tant que PM, je veux voir ce qui a bougé depuis la dernière analyse afin de réagir aux changements.
- Étant donné une analyse terminée, quand j'ouvre les classements, alors bugs et idées ont un rang et une évolution (▲, ▼, = ou 🆕).

### F6. Interroger l'agent
En tant que PM, je veux poser des questions en langage naturel afin de comprendre et de simuler sans ouvrir chaque fiche.
- Étant donné le chat, quand je demande « et si l'effort passait à 2 semaines ? », alors l'agent recalcule avec la formule, donne le nouveau rang et précise que rien n'a été modifié.
- Étant donné une demande de prioriser contre les données, quand je la formule, alors l'agent donne les faits qui pèsent contre, puis me laisse trancher.

### F7. Garder la main
En tant que PM, je veux que mes corrections soient respectées afin de faire confiance à l'outil.
- Étant donné un sujet « Verrouillé PO », quand une nouvelle analyse tourne, alors ses valeurs ne sont pas réécrites mais les nouvelles demandes y sont rattachées.
- Étant donné une formule modifiée par le PM, quand Notion recalcule, alors tous les scores suivent la nouvelle règle.

### F8. Référentiel d'usage (évolution prévue)
En tant que membre du customer care, je veux que les questions « comment faire ? » alimentent un référentiel afin que la prochaine personne trouve la réponse seule. En tant que PM, je veux voir quelles fonctions les utilisateurs ne trouvent pas afin de traiter la friction à la source.
- Étant donné une demande qui n'est ni un bug ni une idée mais une question d'usage, quand l'analyse tourne, alors elle rejoint une fiche du référentiel (question reformulée, zone produit, nombre de demandes) au lieu de finir en bruit.
- Étant donné une nouvelle fiche, quand elle est créée, alors ZenPM rédige un brouillon de réponse à partir du contexte produit, ou indique « à compléter » s'il ne sait pas ; le customer care valide avant toute publication.
- Étant donné une même question posée au-delà d'un seuil (par exemple 5 fois en un mois), quand l'analyse tourne, alors ZenPM propose une idée de découvrabilité (« rendre la duplication de projet visible depuis la liste »), qui entre dans le classement RICE comme les autres.

Pourquoi : une question qui revient n'est plus un sujet de documentation mais de dette UX. Le référentiel décharge le support ; le compteur révèle la friction au produit.

## 7. Exigences non fonctionnelles

- **Contrôle :** format de réponse imposé à Claude, validation avant toute écriture, aucune suppression par l'agent.
- **Transparence :** chaque estimation porte une justification, un niveau de confiance et des questions ouvertes.
- **Délai :** une analyse de 25 à 30 demandes tourne en quelques minutes.
- **Coût :** quelques centimes par demande analysée (un appel de tri groupé, un appel d'évaluation par sujet), à mesurer au premier lancement réel.
- **Sécurité :** clés Notion et Claude stockées dans les identifiants n8n, jamais dans les fichiers partagés ; le chat ne fait que lire.

## 8. Architecture

| Brique | Rôle |
|---|---|
| Notion | Les données et les règles, lisibles et modifiables par le PM |
| n8n | L'orchestration : 3 workflows visuels (analyser, recevoir une demande, discuter) |
| Claude | La compréhension et la rédaction : tri, estimations justifiées, tickets, stories, chat |

Choix assumé : des outils qu'un PM non développeur peut expliquer, modifier et faire vivre seul. En production, l'équipe industrialiserait (connexion Jira, pagination, tests automatisés).

## 9. Risques et parades

| Risque | Parade |
|---|---|
| Claude invente un sujet, un OKR ou une initiative | Le nœud de contrôle refuse la réponse avant toute écriture |
| Claude se trompe de type (régression lue comme une idée) | Cas de test dédié ; le PM corrige et peut verrouiller |
| Estimations instables d'une analyse à l'autre | Valeurs verrouillables ; règles dans des formules fixes ; chaque cas rejoué plusieurs fois |
| Le PM ne fait pas confiance aux scores | Formules visibles, justification écrite, simulations dans le chat |
| Tout lier aux OKR pour gonfler les scores | Consigne exigeante sur le lien « Fort » ; cas de test sur le mode sombre |
| Plus de 100 lignes dans une base | Limite connue du prototype : pagination à ajouter en production |

## 10. Hypothèses à valider

- Les PM acceptent un score calculé s'ils voient et maîtrisent la formule.
- Le regroupement des doublons par l'IA est assez fiable pour se passer d'une relecture systématique.
- Le rattachement automatique aux initiatives fait gagner du temps plutôt que d'en faire perdre en corrections.
- Une règle de capacité simple (P0 immédiat, P1 dans le sprint, environ 20 % pour les bugs) suffit à arbitrer entre bugs et idées.

## 11. Questions ouvertes

- Quelle part de capacité réserver aux bugs, et qui la fixe ?
- Faut-il prévenir le demandeur quand sa demande est classée ?
- Une requête qui contient un bug et une idée doit-elle être scindée ?
- Quels canaux brancher en premier en production : Zendesk, Gmail ou Slack ?
