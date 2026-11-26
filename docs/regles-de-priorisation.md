# Règles de priorisation

Les règles vivent dans des **formules Notion**, dans chaque base. Le PM les lit et les modifie sans toucher aux workflows : un seuil changé, et tout se recalcule.

Principe : **Claude estime, Notion calcule, le PM décide.** Claude fournit des éléments d'entrée justifiés (gravité, reach, effort…) ; la formule en tire le score. La priorité est donc reproductible et contestable.

## Les formules

| Base | Formule | Ce qu'elle calcule |
|---|---|---|
| Bugs | Score | Gravité (1 à 4) × portée (1 à 3), +1 sans contournement. Maximum 13 |
| Bugs | Priorité | P0 dès 10, P1 dès 7, P2 dès 4, sinon P3. « À évaluer » si une valeur manque |
| Bugs | Priorité Jira | La même priorité dans le vocabulaire Jira : P0 → Highest, P1 → High, P2 → Medium, P3 → Low |
| Idées | Bonus OKR | × 1,5 si le lien OKR est « Fort » et que l'OKR lié est actif, sinon × 1 |
| Idées | Score RICE | Reach × Impact × Confidence / Effort × Bonus OKR |
| Idées | Priorité | High dès 300, Medium dès 80, sinon Low. « À évaluer » si une valeur manque |
| Idées | MoSCoW | High → Must ; Medium → Should ; sous 15 → Won't ; le reste → Could |
| Initiatives | Nb idées, Score cumulé | Le poids de chaque initiative ou bet : nombre d'idées rattachées et somme de leurs scores RICE |

Échelles données à Claude :
- **Gravité** : 1 cosmétique, 2 mineur, 3 majeur, 4 bloquant (impossible de travailler ou perte de données).
- **Portée** : 1 quelques utilisateurs, 2 une partie des clients, 3 tous les utilisateurs ou un gros compte entier.
- **Impact** : 0,25 minime, 0,5 faible, 1 moyen, 2 fort, 3 massif. **Confidence** : 0,5, 0,8 ou 1. **Effort** : semaines-personne.

## Les deux classements

- **Bugs** : classés par score de criticité, donc un P0 est toujours en tête du kanban.
- **Idées** : classées par score RICE, bonus OKR compris.
- À score égal, le sujet le plus demandé passe devant. Les sujets « À évaluer » ferment la marche.
- On ne compare jamais un bug et une idée sur le même score : ce sont deux échelles.

## Arbitrer la capacité entre bugs et idées

Les idées alimentent la roadmap via les initiatives et les bets ; les bugs sont du « run ». On n'arbitre donc pas item par item, mais par part de capacité :

- **P0** : hors budget, il interrompt tout ;
- **P1** : dans le sprint en cours ou le suivant, sur une part de capacité réservée aux bugs (par exemple 20 %, à fixer par le PM) ;
- **P2 et P3** : traités quand cette part le permet ;
- le reste de la capacité va aux idées « Prête pour la delivery » des initiatives actives.

C'est la logique de répartition du Flow Framework (features, défauts, dette, risque).

## Exemple

Le Gantt mobile est demandé 3 fois. Reach 1 350 × Impact 2 × Confidence 0,8 / Effort 5 = 432, × 1,5 pour le lien fort avec l'OKR « Conquérir les équipes terrain » = **648, donc High (Must)**.
