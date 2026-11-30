# Banc de test sans clé

Ce dossier permet de vérifier la tuyauterie des workflows **sans compte Notion ni clé Claude** : un petit serveur local imite l'API Notion (bases, relations à double sens, formules de score) et l'API Claude (réponses par mots-clés).

Il ne teste pas la qualité de l'analyse de Claude : pour ça, il y a la recette avec le vrai Claude (`docs/cas-de-test.md`). Il vérifie que les workflows lisent, contrôlent, écrivent et classent correctement.

Ce banc de test et le script `outils/gen_workflows.py` ont été écrits avec l'aide de l'IA ; le produit lui-même tourne sans eux.

## Lancer les tests

Prérequis : Python 3 avec `fastapi` et `uvicorn`, et n8n en ligne de commande (`npx n8n`).

```
cd tests
python3 -m uvicorn mock_apis:app --port 8765          # le faux Notion + faux Claude
python3 ../outils/gen_workflows.py /tmp/zenpm-test --test http://localhost:8765
npx n8n import:credentials --input=creds-test.json
npx n8n import:workflow --input=/tmp/zenpm-test/1-analyser-les-requetes.json
npx n8n execute --id=zenpmAnalyse
curl http://localhost:8765/test/state                 # état des bases simulées
```

`creds-test.json` contient de fausses clés qui pointent vers le serveur local.

## Ce qui a été vérifié

1. **Première analyse** des 27 requêtes de démo : 9 bugs et 14 idées ; doublons regroupés (Gantt mobile × 3, jalons × 2, Slack × 2) ; bug SSO en P0, rang 1 du kanban ; 11 idées rattachées à une initiative, 3 laissées au choix du PM ; toutes les requêtes passent en « Analysé » et sont reliées à leur bug ou idée.
2. **Deuxième analyse** après des actions du PM (glisser-déposer de deux idées vers une autre initiative, verrouillage d'une idée avec un effort modifié) et 6 nouvelles demandes : les rattachements du PM sont conservés, l'idée verrouillée n'est pas réévaluée mais recule au classement (▼ 8), le remerciement est ignoré, les évolutions ▲ ▼ s'affichent.
3. **Troisième analyse sans nouvelle demande** : le workflow s'arrête tout de suite, sans aucun appel à Claude ni écriture.
4. **Formulaire** : une soumission crée une requête « Nouveau » au canal « Formulaire ».
5. **Messagerie d'équipe** (workflows 2 et 3 publiés, `n8n start`) : la page s'ouvre sur `/webhook/zenpm` ; un message posté dans # remontées-produit crée une requête « Nouveau » au canal « Messagerie », avec le bon demandeur et la bonne origine, et la page affiche sa réf ; une question en message privé obtient la réponse de l'agent. Testé dans Chrome, page servie par n8n et ouverte comme fichier, en largeur ordinateur et téléphone.

Pour simuler une action du PM : `PATCH /test/page/idee/<titre>` avec `{"initiative": "<nom>"}` ou `{"Verrouillé PO": {"checkbox": true}}` ; pour ajouter une demande : `POST /test/add_request` avec `{"titre": "...", "message": "..."}`.
6. **Email** : le code de préparation reçoit un email avec historique cité et signature, un email en HTML seul, un email vide, un formulaire et un message SLAQ ; il produit 4 requêtes (canaux Email, Email, Formulaire, Messagerie), garde le message du client sans l'historique ni la signature, retire « RE: » et « TR: » de l'objet, et ignore l'email vide. Le workflow 2 se publie avec le nœud email désactivé.
