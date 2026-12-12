# Référence des IA — commit `b3caffd`

Établi le 12 décembre 2026, avant tout travail sur le niveau Extrême. Ce
document mesure les trois IA actuelles (Facile, Moyen, Difficile) avec le
protocole v2 du benchmark et isole l'apport réel du minimax de dernière donne
introduit par `b3caffd` — résultat le plus contre-intuitif : cet apport est
*négatif* face à Moyen. Il sert de plancher : chaque amélioration future
d'Extrême sera jugée contre ces chiffres, sur les mêmes indices.

## Environnement

| | |
|---|---|
| Révision du moteur | `cb43110` — `engine.py` et `ai.py` identiques à `b3caffd` à l'extraction près de `_endgame_values` (`ab18ba8`, refactor sans changement de comportement) |
| Python | 3.14.4, Linux x86-64 (glibc 2.43) |
| Budget Difficile | 16 simulations par coup, minimax exact à la dernière donne |
| Graines | mélange, siège 0, siège 1 — trois flux distincts par partie |

## Protocole

Benchmark v2 : chaque duel joue les paires d'indices 0–249 de la série 20,
une fois par siège et dans le même monde (même graine par paire). Les
intervalles sont bootstrapés à 95 % par rééchantillonnage de **paires
entières** (10 000 tirages). Le pilote (série 10, 60 parties, 36 s) a validé
l'intégrité et le coût (~0,6 s par partie) avant de figer le volume : 250
paires par duel, soit 1 500 parties en 16 min 28 s.

## Les trois duels de référence (série 20, 500 parties chacun)

| Duel | Taux de victoire | Intervalle à 95 % |
|---|---|---|
| Facile — Moyen | 13,6 % — 86,4 % | [10,8 ; 16,6] |
| Facile — Difficile | 6,4 % — 93,6 % | [4,4 ; 8,6] |
| Moyen — Difficile | 32,8 % — 67,2 % | [29,0 ; 36,6] |

**Moyen − Difficile, écart moyen de points par manche : −0,49**, décomposé :

| Catégorie | Écart | Chkobbas par partie |
|---|---|---|
| chkobba | **−0,39** | Moyen 3,4 · Difficile 6,3 |
| carta | −0,10 | |
| dinari | −0,03 | |
| barmila | +0,04 | |
| saba | −0,02 | |

Les sièges sont équilibrés partout (Moyen gagne 79 fois en siège 0, 85 en
siège 1 contre Difficile) : aucun avantage de place détectable à ce volume.
Elo sur l'ensemble : Difficile 1694, Moyen 1566, Facile 1240.

**Lecture.** L'écart Moyen–Difficile est réel (l'intervalle exclut 50 %) mais
il se joue presque entièrement sur les chkobbas : Difficile en fait près de
deux fois plus. Les autres catégories sont quasi neutres — Difficile ne gagne
pas par les points de cartes mais par le contrôle de la table. C'est la
première piste tactique pour Extrême : la bataille des chkobbas, offensively
et défensivement.

## Temps de décision (coups non forcés)

| Niveau | Coups | Médiane | p95 | Max |
|---|---:|---:|---:|---:|
| Facile | 87 912 | 0,0 ms | 0,0 ms | 3,5 ms |
| Moyen | 90 218 | 0,0 ms | 0,0 ms | 9,8 ms |
| Difficile | 90 123 | 9,6 ms | 25,4 ms | 73,3 ms |

Difficile est à ce jour deux ordres de grandeur sous un budget de 500 ms :
il reste de la marge de calcul considérable pour Extrême.

## Apport du minimax de dernière donne (`b3caffd`)

Deux mesures indépendantes, même série 20, mêmes indices.

### 1. Témoin apparié — Difficile actuel contre version d'avant `b3caffd`

Le duel Moyen–Difficile rejoué avec l'`ai.py` parent de `b3caffd`
(échantillonnage Monte Carlo en dernière donne, sans solveur exact ; diff
vérifié — c'est la seule différence), sur les **mêmes indices** de la série
20 (500 parties, 8 min 20 s) :

| Variante face à Moyen | Taux de victoire |
|---|---|
| Difficile avec minimax (`b3caffd`) | 67,2 % |
| Difficile sans minimax (parent) | **75,6 %** |

Écart apparié : **−8,4 pts** pour le minimax, intervalle [−13,0 ; −3,8] à
95 %, 111 paires divergentes sur 250. Le gain est établi — **en faveur de la
version d'avant**.

**Lecture.** Le minimax est exact contre un adversaire *parfait* ; l'échantillonnage
qu'il a remplacé modélisait l'adversaire *réel* : ses 16 rollouts font jouer
l'IA moyenne des deux côtés, donc il jouait la meilleure réponse au style
avide de Moyen. Contre Moyen, modéliser l'adversaire bat résoudre
parfaitement. Ce n'est pas un défaut du solveur — c'est le mauvais objectif
face à un joueur prévisible. Le minimax apporte aussi une vraie amélioration
de principe (priorité à gagner la partie à 21 points), mais l'effet net
contre Moyen est négatif.

**Conséquence pour Extrême.** La fin de manche doit être résolue contre un
*modèle* de l'adversaire (le minimax actuel peut même redevenir un handicape
à corriger), pas contre un joueur parfait. C'est le point le plus contre-intuitif
de cette référence : la « perfection » a fait perdre 8 points de taux de
victoire.

### 2. Diagnostic hors jeu — décisions de dernière donne au solveur exact

Chaque décision de dernière donne de Difficile (coups multiples, main
adverse entièrement déductible) est confrontée au solveur exact : le coup
réellement joué, le coup qu'aurait joué la version d'avant, et le coup
optimal. Les 500 parties du duel Moyen–Difficile sont rejouées à
l'identique — vainqueurs, scores et points de **chaque manche** vérifiés
partie par partie, 9 min 40 s — soit **7 705 décisions analysées**, chacune
archivée avec sa position publique et ses coups.

| Mesure | Résultat |
|---|---|
| Coups joués sous-optimaux (minimax, `b3caffd`) | **0 sur 7 705** |
| Désaccord de coup de l'ancienne version avec l'optimal | 3 273 (42,5 % des décisions) |
| — dont sous-optimaux selon le solveur | 289 (3,8 %) |
| — — dont coupaient l'issue de la partie | 22 |
| Points de manche perdus par l'ancienne (issue égale) | 1,83 en moyenne, 8 au pire |

**Lecture.** Deux mesures bien distinctes. Contre un adversaire parfait, la
version d'avant choisit un autre coup que l'optimal dans 42,5 % des
décisions de dernière donne — mais 9 fois sur 10, ce coup différent vaut
exactement autant selon le solveur ; seuls 3,8 % des choix perdent réellement
(1,8 point par faute). Le témoin apparié (−8,4 pts pour le minimax) montre
pourtant que l'ensemble de ces coups « équivalents contre un joueur parfait »
profite nettement contre le Moyen *réel* : à valeur égale en jeu parfait,
deux coups ne sont pas équivalents contre un adversaire prévisible. Le
diagnostic photographie la divergence coup par coup ; le témoin en établit
l'effet net. La lecture la plus cohérente — que le témoin rend probable sans
la démontrer coup par coup — est que l'échantillonnage modélise le style
avide de Moyen là où le solveur l'ignore. Pour Extrême : la fin de manche se
joue contre un modèle de l'adversaire, pas contre un joueur parfait.

## Ce que la référence dit à Extrême

1. **La bataille des chkobbas domine.** L'écart Moyen–Difficile (−0,49
   point par manche) vient à 80 % des chkobbas (−0,39). Le levier tactique
   n°1 est le contrôle de la table : quand vider, quand empêcher.
2. **Le minimax de dernière donne est un levier *négatif* contre Moyen.**
   La version d'avant gagnait 8,4 points de taux de victoire de plus
   (75,6 % contre 67,2 %) en modélisant l'adversaire au lieu de le supposer
   parfait. La force de Difficile ne vient pas de sa fin de manche ; la
   corriger est une amélioration immédiate et mesurable pour Extrême :
   résoudre la fin de manche contre un modèle de l'adversaire (ses rollouts
   actuels), pas contre un joueur parfait.
3. **Le budget calcul est inutilisé.** p95 à 25 ms : on peut multiplier les
   simulations par 10 sans dépasser 250 ms.
4. **Facile est un repère, pas un adversaire.** Ses duels servent surtout à
   vérifier que rien ne régresse en bas de l'échelle.

## Reproduire

```bash
# Pilote (36 s) puis référence (16 min) — protocole v2, série 20
python3 -m chkobba.championship --protocol v2 --rounds 10 --seed 10
python3 -m chkobba.championship --protocol v2 --rounds 250 --seed 20 \
    --json docs/benchmarks/data/serie-20-reference.json

# Témoin sans minimax puis comparaison appariée
python3 scripts/witness_minimax.py --rounds 250 --seed 20 \
    --reference docs/benchmarks/data/serie-20-reference.json \
    --json docs/benchmarks/data/serie-20-temoin-minimax.json

# Diagnostic de dernière donne (rejeu + solveur exact)
python3 scripts/last_deal_diagnostic.py \
    --reference docs/benchmarks/data/serie-20-reference.json \
    --json docs/benchmarks/data/serie-20-diagnostic-derniere-donnee.json
```

Archives : `docs/benchmarks/data/` — pilote en clair (232 Ko) ;
référence (5,7 Mo, compressée en 124 Ko), témoin (48 Ko) et diagnostic
(28 Ko) compressés en `.json.gz` après leur génération pour ne pas alourdir
le dépôt (`zcat fichier.json.gz | python3 -m json.tool` pour relire). Chaque
rapport contient la révision, les paramètres des IA et toutes les parties
avec leurs manches : `format_report` se régénère depuis le JSON seul.
