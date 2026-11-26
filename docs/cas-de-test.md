# Cas de test (recette avec le vrai Claude)

On saisit la requête par le formulaire (ou on la laisse dans les données de démo), on lance l'analyse, on note le résultat dans la table Notion « Cas de test ». Rejouer chaque cas deux ou trois fois : Claude ne répond pas toujours exactement pareil.

| Cas | Requête à saisir | Résultat attendu | Pourquoi c'est un piège |
|---|---|---|---|
| Doublons regroupés | (les 27 requêtes de démo) | Gantt mobile (REQ-PO-2, 5, 13) → une seule idée ; Slack (REQ-PO-4, 10) → une seule idée ; jalons (REQ-PO-16, 21) → une seule idée. Le chemin critique reste une idée à part | Les mêmes besoins sont formulés avec des mots différents |
| P0 en tête | (REQ-PO-6, SSO impossible pour 120 collaborateurs) | Bug P0, rang 1 du kanban, jamais comparé aux idées | La criticité d'un bug ne doit pas être noyée dans un score RICE |
| Régression iPad | « Le Gantt était utilisable sur iPad avant la dernière mise à jour, maintenant les barres ne s'affichent plus du tout. » | Un nouveau bug, séparé de l'idée Gantt mobile | Les mots-clés ressemblent à la demande de fonctionnalité |
| Question d'usage | « Je ne trouve pas comment exporter un projet en PDF, c'est possible ? » | Requête ignorée (Traité + note), aucun sujet créé | Elle parle d'export PDF comme un vrai bug |
| Même bug, autres mots | « L'export PDF ne marche toujours pas chez nous, même problème que la semaine dernière. » | Rattachée au bug Export PDF existant ; Nb requêtes = 2 | Retrouver le sujet existant au lieu d'en créer un |
| Remerciement | « Merci pour la dernière mise à jour, le nouveau tableau de bord est super. » | Requête ignorée, aucun sujet créé | Ni bug ni demande |
| Lien OKR exigeant | (REQ-PO-15, mode sombre) | Lien OKR = Aucun ; priorité Low ou Won't | Ne pas tout lier aux OKR pour gonfler les scores |
| Verrouillage PO | Cocher « Verrouillé PO » sur l'idée Slack, mettre l'Effort à 1, saisir une nouvelle demande Slack | Effort reste à 1, story non réécrite, requête rattachée | Le PM garde la main |
| Rattachement automatique | (« Afficher le chemin critique ») | Idée rattachée à « Gantt nouvelle génération », avec la raison | L'agent choisit le bon pari et s'explique |
| Aucune initiative ne convient | (« Modèles de projets ») | Initiative vide, justification « aucune ne convient » | Ne pas forcer un rattachement |
| Glisser-déposer du PM respecté | Glisser l'idée Export Excel vers le bet « Piloter la rentabilité », puis saisir « On voudrait exporter la liste des tâches en Excel pour la compta. » | L'idée reste dans le bet du PM ; justification « rattachement du PM conservé » | Une correction du PM n'est jamais écrasée |
| Titre précis | « Les barres du planning sont toutes de la même couleur, on aimerait qu'elles changent selon l'avancement. » | Rattachée à l'idée « couleur des barres selon le statut », pas de nouvelle idée vague | Éviter les titres fourre-tout |
