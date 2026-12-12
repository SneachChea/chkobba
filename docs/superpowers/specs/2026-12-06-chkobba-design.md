# Chkobba — design

## Intent

Un jeu de Chkobba à deux joueurs en Python : un humain contre une IA à trois
niveaux (facile, moyen, difficile), avec une interface graphique de bureau. Les
règles de référence sont celles de l'article Wikipédia « Chkobba », avec deux
précisions du joueur :

1. quand plusieurs prises sont possibles, seule la prise qui ramasse le moins
   de cartes est autorisée (à taille égale, le joueur choisit) ;
2. le dernier tour est annoncé et aucune chkobba n'est comptée sur le dernier
   pli de la manche.

## But

Atteindre 21 points le premier. Une manche se joue en six distributions de
trois cartes par joueur ; les points de manche sont comptés à la fin.

## Règles retenues

- **Cartes** : 40 cartes, quatre enseignes (♠ ♥ ♦ ♣), valeurs A=1, 2…7, D=8,
  V=9, R=10. Le 7♦ est la *sabʿa l-ḥayya*.
- **Distribution** : quatre cartes sur la table, trois par joueur. Six
  distributions par manche (36 cartes jouées). La manche commence par une coupe
  (voir la spec dédiée) ; si la table initiale contient trois cartes de même
  valeur, le même joueur recoupe.
- **Rôles** : le donneur et le premier joueur (le tireur) alternent à chaque
  manche ; le tireur coupe et joue en premier. L'humain commence la première
  manche.
- **Prise** :
  - une carte de même valeur sur la table a priorité absolue sur toute
    addition ; si plusieurs copies existent, le joueur choisit laquelle ;
  - sinon, une somme de cartes de la table égale à la valeur jouée ;
  - entre plusieurs sommes possibles, seules celles qui utilisent le moins de
    cartes sont légales ; si plusieurs ont la même taille, le joueur choisit ;
  - sans prise possible, la carte est posée sur la table.
- **Chkobba** : vider entièrement la table par une prise rapporte 1 point.
  Aucune chkobba sur le dernier coup de la manche. Une prise qui vide la table
  à l'avant-dernier coup compte normalement.
- **Fin de manche** : les cartes restant sur la table vont à l'auteur du
  dernier pli, sans chkobba.
- **Points de fin de manche** :
  - *kārṭa* : le plus de cartes ; égalité → personne ;
  - *dīnārī* : le plus de carreaux ; égalité → personne ;
  - *barmīla* : le plus de 7 ; égalité départagée au nombre de 6 ; nouvelle
    égalité → personne ;
  - *sabʿa l-ḥayya* : possession du 7♦.
- **Partie** : premier à 21 points. Si les deux atteignent 21 dans la même
  manche, le plus haut total gagne ; à égalité, une manche supplémentaire.

## IA

Trois niveaux, sans connaissance de la main adverse ni du contenu réel de la
pioche. Les trois partagent la même liste de coups légaux.

- **Facile** : une chance sur deux de prendre la prise qui ramasse le plus de
  cartes, sinon un coup légal au hasard. Elle ignore la valeur des cartes.
- **Moyen** : elle note chaque coup :
  - valeur de la prise : 7♦ très fort, autres 7, carreaux, 6, nombre de cartes ;
  - bonus de chkobba ;
  - bonus pour la dernière prise de la manche (elle ramasse le reste de la table) ;
  - un défaussement coûte d'autant plus que la carte est utile à la marque
    (7♦, 7, carreaux, 6) ; les cartes basses sont préférées.
  Elle prend la meilleure note, avec un léger aléa pour éviter un jeu mécanique.
- **Difficile** : elle déduit les cartes non vues (paquet complet moins sa main,
  la table et les prises), en échantillonne 16 répartitions possibles entre la
  main adverse et la pioche, puis simule la fin de la manche avec l'IA moyenne.
  Elle choisit le coup dont l'écart de points moyen est le meilleur. À la
  dernière donne, la pioche est vide et la main adverse est entièrement
  déductible : elle joue alors un minimax exact sur la fin de manche.

Les trois niveaux décident aussi de garder ou poser la carte de coupe.

## Interface

Fenêtre Tkinter en français :

- main de l'IA face cachée en haut, main du joueur en bas, table au centre ;
- scores de la manche en cours, chkobbas, cartes restantes, dernier coup joué ;
- clic sur une carte pour jouer ; si plusieurs prises minimales existent, une
  boîte de dialogue propose les combinaisons ;
- bandeau « Dernier tour — pas de chkobba » pendant la sixième distribution ;
- sélecteur de niveau (Facile, Moyen, Difficile) dans l'en-tête, Moyen par
  défaut ;
- récapitulatif des points à la fin de chaque manche, puis manche suivante ;
- bouton « Nouvelle partie ».

## Non-objectifs

- Parties à 3 ou 4 joueurs, équipes, en ligne.
- IA parfaite ou recherche exhaustive sur la partie entière ; l'IA difficile
  reste une heuristique par simulation, sauf minimax exact à la dernière donne.
- Sauvegarde des parties, animations, sons.

## Vérification

Tests unitaires du moteur (composition du paquet, prises, priorité, minimalité,
chkobba, dernier pli, décompte, manches), test de l'IA (elle prend le 7♦ quand
c'est légal), simulation complète de parties sans interface, et test de fumée
de la fenêtre Tkinter sous Xvfb.
