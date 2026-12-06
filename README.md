# Chkobba

Jeu de Chkobba à deux joueurs : vous contre une IA à trois niveaux, avec une
interface graphique en Python/Tkinter. Aucune dépendance externe.

## Lancer

Python 3.10 ou plus récent (testé avec 3.13).

Sous Debian/Ubuntu, installer Tkinter une fois :

```bash
sudo apt install python3-tk
```

Puis, depuis ce dossier :

```bash
python3 -m chkobba
```

## Niveaux de l'IA

Le niveau se choisit dans l'en-tête ; **Moyen** est le niveau par défaut.

- **Facile** : prend souvent les cartes, mais choisit sans tenir compte de leur
  valeur et commet des gaffes.
- **Moyen** : note chaque coup avec la valeur des cartes visibles (7♦, 7,
  carreaux, 6) et les chkobbas.
- **Difficile** : échantillonne les cartes non vues et simule la fin de la
  manche avec l'IA moyenne pour choisir le coup le plus rentable.

## Règles implémentées

Référence : [Chkobba sur Wikipédia](https://fr.wikipedia.org/wiki/Chkobba).

- 40 cartes : A=1, 2 à 7, D=8, V=9, R=10. Le 7♦ est la *sabʿa l-ḥayya*.
- Quatre cartes sur la table, trois par joueur, six distributions par manche.
  Une table initiale avec trois cartes de même valeur est redistribuée.
- **Prise par valeur égale prioritaire.** Si la carte jouée a la même valeur
  qu'une carte de la table, elle doit être prise ; les additions sont alors
  interdites pour ce coup. S'il y a plusieurs copies, le joueur choisit.
- **Additions minimales.** Sans carte de même valeur, il faut prendre une somme
  égale à la carte jouée. Si plusieurs sommes existent, seules celles qui
  utilisent le moins de cartes sont autorisées. Exemple : avec un 8, `6 + 2`
  est prioritaire sur `4 + 3 + 1`. À taille égale, le joueur choisit.
- **Chkobba.** Vider entièrement la table par une prise rapporte 1 point.
  Aucune chkobba sur le dernier pli de la manche ; le dernier tour est annoncé
  dans l'interface. Une prise qui vide la table à l'avant-dernier coup compte.
- **Fin de manche.** Les cartes restant sur la table vont à l'auteur du dernier
  pli, sans chkobba.
- **Points de manche** :
  - *kārṭa* : le plus de cartes ; égalité → personne ;
  - *dīnārī* : le plus de carreaux ; égalité → personne ;
  - *barmīla* : le plus de 7, départagé au nombre de 6 en cas d'égalité ;
  - *sabʿa l-ḥayya* : possession du 7♦ ;
  - *chkobba* : un point par table vidée.
- Premier à 21 points. Si les deux atteignent 21 dans la même manche, le plus
  haut total gagne ; à égalité, une manche supplémentaire.

Simplification : le rituel de coupe est remplacé par une distribution
aléatoire équivalente. Le premier joueur et le donneur alternent à chaque
manche ; vous commencez la première.

## Interface

- Main de l'IA face cachée en haut, table au centre, votre main en bas.
- Sélecteur de niveau dans l'en-tête (Facile, Moyen, Difficile), Moyen par défaut.
- Clic sur une carte pour jouer. Si plusieurs prises minimales sont possibles,
  une boîte de dialogue les propose.
- Panneau de droite : scores, cartes, carreaux, 7, 7♦, chkobbas, pioche,
  dernier coup et journal de la manche.
- Bandeau **DERNIER TOUR — PAS DE CHKOBBA** pendant la sixième distribution.
- Récapitulatif des points à la fin de chaque manche, puis bouton
  « Manche suivante ».
- L'IA ne connaît que sa main, la table et les informations visibles.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Les tests de la fenêtre nécessitent un affichage. Sans écran :

```bash
xvfb-run -a python3 -m unittest discover -s tests -v
```

## Structure

```text
chkobba/
├── chkobba/
│   ├── engine.py    # cartes, prises, manches, décompte
│   ├── ai.py        # IA heuristique
│   ├── gui.py       # interface Tkinter
│   └── __main__.py  # python3 -m chkobba
├── tests/
└── docs/superpowers/  # spec et plan
```

## Limites volontaires

Pas de partie à 3 ou 4 joueurs, pas de jeu en ligne, pas de sauvegarde.
L'objectif de 21 points est fixe.
