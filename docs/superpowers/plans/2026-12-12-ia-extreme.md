# Chkobba — benchmark et IA Extrême · Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Créer un quatrième niveau qui bat régulièrement Difficile en parties de 21 points, sans information privilégiée, et expliquer d'où vient le gain.

**Architecture:** Trois livrables à revoir séparément : instrument de mesure, référence des trois niveaux, puis IA hybride. Réutiliser le moteur comme arbitre, le championnat comme banc d'essai et le minimax de Difficile comme solveur de fin de manche.

**Tech Stack:** Python 3.10+, bibliothèque standard, unittest, interface Tkinter existante.

**Spec:** [Règles et jeu existant](../specs/2026-12-06-chkobba-design.md) et [README](../../../README.md). Extension proposée ici pour revue, non exécutée.

## Global Constraints

- Conserver Facile, Moyen et Difficile du commit `b3caffd` comme témoins, y compris leur coupe et leurs départages. Moyen reste le niveau par défaut.
- Autoriser uniquement la main propre, les informations publiques et les nombres de cartes cachées. Jamais la graine du mélange, le contenu de la pioche, la main réelle adverse ou l'identité de son IA dans une décision.
- Budget de recherche en nombre de simulations reproductible. Objectif proposé : 95 % des décisions non forcées en moins de 500 ms sur la machine de référence, hors animation. Mesurer puis revoir ce seuil avant publication.
- Chaque lot logiciel commence par les tests indiqués, vérifiés en échec avant modification ; terminer par `python3 -m unittest discover -v`, vérifier les résultats attendus et faire un commit distinct après revue. Aucun entraînement sur le lot final.

## Review Focus

1. Ajouter Extrême ne doit pas changer les graines des duels historiques du nouveau protocole (§1.1).
2. Une coupe différente ou annulée peut faire diverger les cartes malgré une graine commune (§1.2).
3. Deux parties aller-retour ne sont pas deux observations indépendantes (§1.3).
4. Une nouvelle donne doit invalider les suppositions sur la main précédente (§3.4).
5. Une égalité à 21 prolonge la partie ; une dernière prise ne rapporte pas de chkobba (§3.2).

---

## 1. Un benchmark qui permet de décider

### 1.1 Calendrier stable et duels ciblés

**Fichiers :** `chkobba/championship.py`, `tests/test_championship.py`, `README.md`.

- [ ] Tester que le même duel conserve ses graines quand on permute la liste, ajoute un niveau ou passe de 10 à 100 paires. Vérifier les deux sièges et la séparation des flux mélange/sièges.
- [ ] Garder le protocole actuel pour rejouer les anciens résultats. Ajouter `--protocol v2`, `--levels` et `--start` ; en v2, `--rounds N` signifie N paires par duel à partir de l'indice de départ. Conserver `--seed` comme identifiant de série.
- [ ] En v2, dériver les graines uniquement de la série et de l'indice, par exemple en encodant cette paire d'entiers non négatifs de façon injective. Mêmes graines pour tous les duels et toutes les variantes. Achever chaque aller-retour avant d'enregistrer la paire.
- [ ] Vérifier qu'un lot en deux tranches redonne les résultats sportifs du lot entier. Documenter les options et versionner le JSON.

### 1.2 Mesurer chaque manche

**Fichiers :** `chkobba/championship.py`, `tests/test_championship.py`.

- [ ] Sur une partie connue, vérifier que les points des catégories gagnées plus les chkobbas reconstituent exactement les scores. Tester égalité de catégorie, coupe refusée par le moteur et dernière manche.
- [ ] Après chaque manche, avant `new_round()`, enregistrer `RoundResult.final_points`, `chkobba_counts`, `points`, `totals`, le premier joueur et les décisions de coupe. Distinguer égalité et défaite. Ne pas recalculer les règles.
- [ ] Mesurer séparément la durée du duel et les temps de décision par niveau et par donne (médiane, p95, maximum ; isoler les coups forcés). Garder le chronométrage hors des données comparées pour la reproductibilité.
- [ ] Exporter version du protocole, révision du jeu, paramètres des IA, environnement, graines, sièges et résultats bruts. Une graine commune apparie le hasard initial, sans garantir les mêmes mains après des coupes différentes. Vérifier la reproduction d'une partie à partir de son identifiant.

### 1.3 Comparaison et incertitude

**Fichiers :** `chkobba/championship.py`, `tests/test_championship.py`, `README.md`.

- [ ] Tester une paire partagée (50 %), une paire balayée (100 %), une paire incomplète (refus), deux variantes identiques (écart nul) et des résultats inversés (signe opposé).
- [ ] Par duel, publier victoires/parties, taux de victoire, résultats par siège et écart moyen de points par manche. Décomposer cet écart en `carta`, `dinari`, `barmila`, `saba` et chkobbas marquées moins concédées. Garder l'Elo comme résumé du même tournoi uniquement.
- [ ] Calculer l'intervalle à 95 % par rééchantillonnage de **paires entières** (10 000 tirages de lots, graine d'analyse fixe). Pour comparer deux variantes contre le même adversaire, tirer les mêmes indices et calculer la différence à chaque tirage. Signaler les petits lots ou une distribution dégénérée plutôt que d'afficher une précision trompeuse.
- [ ] Vérifier que le rapport se régénère depuis le JSON seul. Refuser les comparaisons appariées si les séries, sièges ou indices diffèrent.

**Passage à la suite :** résultats sportifs reproductibles, décomposition exacte des scores et comparaison directe de deux versions sans refaire tout le championnat.

## 2. Première évaluation — avant toute modification des IA

**Livrable futur :** `docs/benchmarks/reference-b3caffd.md`, avec liens vers les JSON archivés, leurs paramètres et la révision du benchmark. Les volumes suivants sont des propositions, pas des résultats.

| Série v2 | Objet | Paires par duel | Parties |
|---|---|---:|---:|
| 10 | Pilote des trois duels | 10 | 60 |
| 20 | Facile–Moyen, Facile–Difficile, Moyen–Difficile | 250 | 1 500 |
| 20 | Difficile sans minimax–Moyen, mêmes indices | 250 | 500 |
| 30 | Développement, par comparaison ciblée | 100 | 200 |
| 40 | Validation réservée, Extrême–Difficile | 500 | 1 000 |

- [ ] Pilote : contrôler intégrité et durée, estimer le coût du lot complet. Figer les volumes avant d'examiner les taux de victoire de référence. Si trop coûteux, prioriser Moyen–Difficile et le témoin sans minimax.
- [ ] Mesurer les trois niveaux actuels. Pour chaque duel : qui gagne, avec quelle incertitude, grâce à quelles catégories et à quel coût ? Repérer notamment les chkobbas concédées et l'effet du siège.
- [ ] Isoler le minimax : rejouer le duel contre Moyen avec la version de `chkobba/ai.py` du parent de `b3caffd`, après vérification du diff, même moteur et même benchmark v2. Comparer les taux contre Moyen par différence appariée. Ne pas introduire ce témoin dans le menu.
- [ ] Diagnostic complémentaire : conserver les positions publiques d'entrée en dernière donne du duel actuel. Sur celles où Difficile a plusieurs choix, comparer les deux décisions sur la même position ; mesurer fréquence de désaccord et perte selon le solveur exact. Distinguer ce diagnostic contre jeu optimal du résultat réel contre Moyen.
- [ ] Publier les écarts et intervalles, même défavorables. Si l'intervalle de différence inclut zéro, conclure « gain non établi ». Choisir le premier levier tactique à partir des pertes observées. Revue avant de lancer Extrême.

## 3. Construire Extrême par améliorations mesurables

**Boucle commune :** une seule modification stratégique à la fois. Sur la série 30, comparer chaque candidat au dernier retenu contre Difficile puis Moyen, mêmes indices, avec coût et intervalle de différence. Garder la version la plus simple en cas de résultat indécis à coût supérieur. Ces essais servent à choisir, pas à prouver la force finale.

### 3.1 Point de départ : un témoin identique à Difficile

**Fichiers :** `chkobba/ai.py`, `chkobba/championship.py`, `tests/test_ai.py`, `tests/test_championship.py`.

- [ ] Figer des traces de Difficile avant extraction : coupe, coup forcé, plusieurs captures légales, dernière donne et partie complète. Vérifier les deux sièges.
- [ ] Créer `ExtremeAI` avec les mêmes entrées `keep_cut(card)` et `choose(game, player)` et un constructeur à graine. Réutiliser `_legal_moves`, `_simulation_game`, `_unseen_cards` et `_solve_endgame`. Démarrer avec le comportement de `HardAI`, sans dupliquer sa boucle de simulation.
- [ ] Rendre le candidat accessible au banc d'essai avant publication dans `LEVELS`. Exécuter un duel témoin contre Moyen : mêmes coups et résultats que Difficile à graines identiques. Tester la permutation des cartes cachées et interdire leur lecture, y compris en simulation. Vérifier que la décision ne modifie pas le jeu.

### 3.2 Politique tactique pour les simulations

**Fichiers :** `chkobba/ai.py`, `tests/test_ai.py`. Tester les deux leviers séparément, dans l'ordre choisi en §2.

- [ ] **Défense :** comparer deux tables laissant un 5, avec zéro ou plusieurs 5 encore inconnus. Tester une égalité de valeur qui interdit une somme, une dernière prise sans chkobba et une prise à l'avant-dernier coup qui en rapporte une.
- [ ] Pour chaque coup, calculer quels rangs adverses peuvent réellement vider la table avec `legal_captures`, puis la probabilité d'en avoir au moins un selon les cartes non vues et la taille de main. Évaluer aussi les reprises possibles avec les cartes conservées. Utiliser ce risque pour classer les coups simulés, sans interdire un sacrifice rentable.
- [ ] **Objectifs :** tester 6 carreaux acquis, 21 cartes acquises, 3 sept acquis, 2 sept partout départagés par les six et le cumul des effets du 7♦. Réduire uniquement la valeur du point déjà décidé.
- [ ] Remplacer dans les simulations du côté Extrême les bonus fixes par la variation estimée des chances de gagner chaque catégorie. Première approximation : répartir uniformément les cartes de la catégorie restant à capturer entre les deux camps, en comptant les égalités ; évaluer les six seulement si les sept finissent à égalité. Comparer à la politique moyenne à budget identique.
- [ ] Pour les résultats simulés, tester une victoire à 21, une défaite et une égalité à 21. Comparer l'écart de manche actuel à une estimation de victoire de partie : résultat certain si terminée, sinon fréquence lissée observée par scores et prochain donneur sur la référence, avec repli vers l'écart si peu d'exemples. Ne jamais compter deux fois les bonus tactiques dans le score final.

### 3.3 Mieux dépenser les simulations

**Fichiers :** `chkobba/ai.py`, `tests/test_ai.py`, `docs/benchmarks/extreme.md`.

- [ ] Tester que chaque coup concurrent reçoit les mêmes mondes simulés et les mêmes graines de départage, que les cartes simulées sont uniques et que la dernière donne réelle utilise toujours le minimax exact.
- [ ] Comparer 16, 32 et 64 simulations par coup avec politique fixe. Mesurer aussi la stabilité du choix sur des positions où les deux meilleurs coups sont proches.
- [ ] Comparer au budget fixe une première passe de 16 puis des blocs de 16 jusqu'à 64 si les deux premiers restent proches (écart inférieur à deux erreurs standards des différences appariées, égalité comprise). Ce seuil règle le calcul, pas la validation statistique.
- [ ] Essayer séparément le solveur exact en fin de simulation sur les scénarios les plus disputés. Mesurer le surcoût avant de le retenir. Ne jamais laisser une politique simulée consulter les cartes hypothétiques de l'autre joueur avant qu'elles soient déductibles.

### 3.4 Déduire la main adverse sans tricher

**Fichiers :** `chkobba/engine.py`, `chkobba/ai.py`, `tests/test_engine.py`, `tests/test_ai.py`.

- [ ] Tester qu'une prise manquée du 7♦ réduit la plausibilité d'une main qui la permettait, sans la rendre impossible. Tester la neutralité d'un coup forcé, la fin de donne, la coupe annulée et le changement de manche.
- [ ] Conserver dans le moteur le minimum d'historique public de la donne : table initiale, coups `Play`, décision de coupe si publique. Ne jamais enregistrer une carte gardée secrète. Réinitialiser les hypothèses à la redistribution ; conserver le comptage des cartes visibles de la manche.
- [ ] Pour chaque main candidate, reconstituer les mains antérieures avec les cartes adverses jouées depuis la distribution. Pondérer selon la probabilité de ces choix sous une politique plausible avec une part de choix aléatoire. Une défausse seule ne prouve pas l'absence de prise avec une autre carte.
- [ ] Comparer échantillonnage uniforme et pondéré. Contrôler hors jeu la qualité des prédictions sur les cartes effectivement révélées et le taux de victoire contre plusieurs styles. Revenir aux poids uniformes si les observations n'apportent rien.

### 3.5 Coupe et robustesse

**Fichiers :** `chkobba/ai.py`, `tests/test_ai.py`, `docs/benchmarks/extreme.md`.

- [ ] Tester que seule la carte de coupe visible intervient dans `keep_cut`. Comparer la règle actuelle à une table de décisions par rang et statut carreau, estimée hors ligne en confrontant garder/poser sur les mêmes mélanges de développement, redistributions invalides comprises.
- [ ] Comparer séparément l'adversaire simulé Moyen à un mélange de styles opportuniste, défensif et imprévisible. Retenir la politique la plus robuste contre les témoins, sans lire le nom du niveau adverse.
- [ ] Retirer tour à tour chaque ajout retenu et mesurer la perte. Supprimer les mécanismes coûteux devenus inutiles. Si la force plafonne, envisager une recherche en arbre à information imparfaite (ISMCTS) dans un plan ultérieur.

### 3.6 Validation et publication

**Fichiers :** `chkobba/ai.py`, `chkobba/gui.py`, `tests/test_ai.py`, `tests/test_gui_smoke.py`, `tests/test_championship.py`, `README.md`, `docs/benchmarks/extreme.md`.

- [ ] Figer la configuration avant d'ouvrir la série 40. Critère principal proposé : **au moins 55 % de victoires contre Difficile et borne basse de l'intervalle à 95 % supérieure à 50 %**. Publier aussi les deux sièges, le coût et les catégories. Ce seuil est une cible, pas une prévision.
- [ ] Contrôle secondaire sur une série 41 indépendante : 250 paires contre Moyen, comparer à Difficile contre Moyen sur les mêmes indices. Investiguer toute régression nette. Si réglages supplémentaires, réserver de nouvelles séries de validation.
- [ ] Tester la fabrique `make_ai("extrême")`, les quatre niveaux dans le menu, le défaut Moyen et les six duels du championnat complet. Vérifier la réactivité pendant un calcul et lors d'une nouvelle partie. Si le calcul bloque l'interface, le sortir de la boucle graphique et ignorer tout résultat périmé.
- [ ] Ajouter `extrême` à `LEVELS`, documenter budget, limites, résultats et protocole. Faire jouer quelques parties humaines pour chercher des erreurs répétitives que les trois témoins n'exploitent pas.

**Décisions pour la revue :** volumes après pilote, objectif 55 %, budget p95 de 500 ms. Valider chaque phase séparément ; aucune campagne ni implémentation ne découle de la seule rédaction du plan.
