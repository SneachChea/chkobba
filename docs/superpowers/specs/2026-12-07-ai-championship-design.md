# Championnat Elo des IA

## Objectif

Mesurer la force relative de Facile, Moyen et Difficile sur des parties complètes
de Chkobba. Le championnat tourne localement en ligne de commande, indépendamment
de l’interface et sans dépendance supplémentaire.

## Approches

- **Benchmark en ligne de commande**, retenu : une commande permet de rejouer le
  même calendrier et d’exporter les résultats pour comparer deux versions.
- **Mode spectateur** : utile pour observer les coups, mais l’interface ne rend
  pas la mesure plus fiable et ajoute du travail sans servir l’objectif retenu.

## Protocole

- Faire jouer chaque paire de niveaux sur les règles du moteur, coupe et
  recoupes comprises, jusqu’au vainqueur de la partie à 21 points.
- Jouer un aller et un retour par graine de mélange, en inversant les places
  des deux IA. Le mélange et les décisions des IA ont des flux aléatoires
  séparés. Une recoupe peut faire diverger les deux parties.
- Configurer la graine du championnat et le nombre d’allers-retours par duel.
  Par défaut, jouer 10 allers-retours par duel, soit 60 parties. Mesurer la durée
  de ce premier lot pour permettre de choisir un volume plus élevé.

## Classement et rapport

- Estimer les Elo ensemble à partir des victoires et défaites, avec une cote
  moyenne de 1500 et la relation Elo standard entre écart et probabilité de
  victoire. Appliquer une faible pénalité quadratique vers 1500 pour obtenir
  des cotes finies même si une IA gagne ou perd toutes ses parties. Documenter
  la pénalité utilisée : les écarts sont alors des estimations relatives et
  dépendent de cette convention, surtout quand un duel est à sens unique.
- Afficher le classement et les bilans par duel. Permettre l’export JSON du
  protocole et des résultats bruts : places, graines et score final de chaque
  partie. Garder la durée hors de cet export pour que deux exécutions du même
  code et du même environnement produisent le même fichier.
- Vérifier l’équilibre des places, la reproductibilité, l’indépendance du
  calcul Elo vis-à-vis de l’ordre des résultats et le cas d’un duel sans défaite.
