# Chkobba

Le **chkobba**, jeu de cartes tunisien par excellence, se joue ici contre une
IA à trois niveaux (facile, moyen, difficile), dans une fenêtre Tkinter. Aucune
dépendance à installer : un Python récent suffit, tout le reste est déjà dans
le repo.

## Démarrer en deux commandes

La voie rapide passe par [uv](https://docs.astral.sh/uv/), le gestionnaire
Python d'Astral — il télécharge au besoin un Python 3.10+ compatible et lance
le jeu dans sa foulée.

**macOS / Linux :**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv run chkobba
```

**Windows :**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv run chkobba
```

Pas de Tkinter ? Deux cas :

- `No module named '_tkinter'` — uv a réutilisé le Python du système, qui
  n'embarque pas Tk (Homebrew sur macOS, Debian/Ubuntu sans `python3-tk`).
  Installez un Python géré par uv et recréez l'environnement dessus :

  ```bash
  uv python install 3.13
  rm -rf .venv
  ```

- `Cannot find a usable init.tcl` — la distribution Python gérée date
  d'avant la réparation de Tcl/Tk ; réinstallez-la :

  ```bash
  uv python install --reinstall
  ```

## Sans uv

Python 3.10 ou plus récent (testé avec 3.13), avec Tkinter :

- macOS (Homebrew) : `brew install python-tk` (Tk n'est pas inclus) ;
- Debian/Ubuntu : `sudo apt install python3-tk`.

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
  manche avec l'IA moyenne pour choisir le coup le plus rentable. À la dernière
  donne, la main adverse est déductible : le coup est choisi par minimax exact.

Les trois niveaux choisissent aussi de garder ou poser la carte de coupe.

## Benchmark des IA

Un championnat reproductible fait s’affronter les trois niveaux sur des parties
complètes et publie un classement Elo (moyenne 1500, prior gaussien de 400
points pour garder des cotes finies). Deux protocoles coexistent :

- **v1 (défaut)** : le calendrier historique, pour rejouer les anciens
  résultats. 10 allers-retours par duel, soit 60 parties, graine 0.
- **v2** : chaque duel joue les mêmes paires d’indices d’une série
  (`--seed`). Les graines ne dépendent que de (série, indice) : ajouter un
  niveau, changer le volume ou découper en tranches (`--start`) ne change
  aucune partie. Le rapport décompose l’écart de points par catégorie
  (kārṭa, dīnārī, barmīla, sabʿa l-ḥayya, chkobbas), donne des intervalles
  à 95 % par rééchantillonnage de paires entières et mesure le temps de
  réflexion par niveau.

```bash
uv run chkobba-bench                              # protocole v1, rapport et durée
uv run chkobba-bench --protocol v2 --rounds 100 --seed 20
uv run chkobba-bench --protocol v2 --levels moyen,difficile --rounds 50 --start 100
uv run chkobba-bench --json resultats.json
uv run chkobba-bench --compare courant.json temoin.json   # comparaison appariée
```

Sans uv : `python3 -m chkobba.championship --protocol v2 --seed 20`.

## Les règles

Référence : [Chkobba sur Wikipédia](https://fr.wikipedia.org/wiki/Chkobba).

**Le jeu.** 40 cartes : A=1, 2 à 7, D=8, V=9, R=10. Le 7♦ est la
*sabʿa l-ḥayya*. Quatre cartes sur la table, trois par joueur, six
distributions par manche.

**La coupe.** Le joueur qui ne distribue pas regarde la carte de coupe.
S'il la garde, il reçoit deux cartes de plus ; s'il la pose sur la table,
elle compte parmi les quatre cartes de départ. Le joueur qui coupe commence,
puis les rôles s'inversent à la manche suivante. Vous coupez en premier.
Si trois cartes de même valeur se retrouvent sur la table à la première
distribution, le même joueur coupe à nouveau après un mélange.

**Prise par valeur égale prioritaire.** Si la carte jouée a la même valeur
qu'une carte de la table, elle doit être prise ; les additions sont alors
interdites pour ce coup. S'il y a plusieurs copies, le joueur choisit.

**Additions minimales.** Sans carte de même valeur, il faut prendre une somme
égale à la carte jouée. Si plusieurs sommes existent, seules celles qui
utilisent le moins de cartes sont autorisées. Exemple : avec un 8, `6 + 2`
est prioritaire sur `4 + 3 + 1`. À taille égale, le joueur choisit.

**Chkobba.** Vider entièrement la table par une prise rapporte 1 point.
Aucune chkobba sur le dernier pli de la manche ; le dernier tour est annoncé
dans l'interface. Une prise qui vide la table à l'avant-dernier coup compte.

**Fin de manche.** Les cartes restant sur la table vont à l'auteur du dernier
pli, sans chkobba.

**Points de manche :**

- *kārṭa* : le plus de cartes ; égalité → personne ;
- *dīnārī* : le plus de carreaux ; égalité → personne ;
- *barmīla* : le plus de 7, départagé au nombre de 6 en cas d'égalité ;
- *sabʿa l-ḥayya* : possession du 7♦ ;
- *chkobba* : un point par table vidée.

Premier à 21 points. Si les deux atteignent 21 dans la même manche, le plus
haut total gagne ; à égalité, une manche supplémentaire.

## L'interface

- Quand c'est à vous de couper, choisissez « Garder » ou « Poser sur la
  table ». Quand l'IA coupe, sa carte reste cachée tant qu'elle ne la pose pas.
- Main de l'IA face cachée en haut, table au centre, votre main en bas.
- Sélecteur de niveau dans l'en-tête (Facile, Moyen, Difficile), Moyen par défaut.
- La pioche et les plis reprennent le dos de carte de la main de l'IA. Les
  cartes qui ont fait chkobba restent visibles en travers du pli de leur joueur.
- Quand l'IA joue, sa carte glisse face visible jusqu'à la table. Les cartes
  qu'elle prend sont surlignées avant de rejoindre son pli.
- Clic sur une carte pour jouer. Si plusieurs prises minimales sont possibles,
  une boîte de dialogue les propose.
- Panneau de droite : scores, cartes, carreaux, 7, 7♦, chkobbas,
  dernier coup et journal de la manche.
- Bandeau **DERNIER TOUR — PAS DE CHKOBBA** pendant la sixième distribution.
- Récapitulatif des points à la fin de chaque manche, puis bouton
  « Manche suivante ».
- L'IA ne connaît que sa main, la table et les informations visibles.

## Tests

```bash
uv run python -m unittest discover -s tests -v
```

Les tests de la fenêtre nécessitent un affichage. Sans écran :

```bash
xvfb-run -a python3 -m unittest discover -s tests -v
```

## Structure

```text
chkobba/
├── chkobba/
│   ├── engine.py        # cartes, prises, manches, décompte
│   ├── ai.py            # IA à trois niveaux
│   ├── championship.py  # benchmark Elo des IA
│   ├── gui.py           # interface Tkinter
│   └── __main__.py      # python3 -m chkobba
├── tests/
└── docs/superpowers/  # spec et plans
```

## Limites volontaires

Pas de partie à 3 ou 4 joueurs, pas de jeu en ligne, pas de sauvegarde.
L'objectif de 21 points est fixe.
