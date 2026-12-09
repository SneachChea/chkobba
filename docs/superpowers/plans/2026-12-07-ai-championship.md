# Championnat Elo des IA — plan d’implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Offrir une commande reproductible qui fait s’affronter les trois niveaux d’IA sur des parties complètes et publie un classement Elo.

**Architecture:** Un module `chkobba/championship.py` sans interface graphique. Il pilote le moteur existant avec `make_ai`, construit un calendrier équilibré, estime les cotes Elo en une passe et expose une commande `chkobba-bench` avec export JSON.

**Tech Stack:** Python 3.10+, bibliothèque standard, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-07-ai-championship-design.md`

## Global Constraints

- Aucune dépendance nouvelle.
- Messages et documentation en français, API en anglais.
- Tests avec `unittest`, lancés par `uv run python -m unittest discover -s tests -v`.
- Aucune modification de `engine.py`, `ai.py` ou `gui.py`.
- Graine et protocole identiques ⇒ résultats identiques ; la durée ne figure jamais dans l’export JSON.
- Elo : moyenne 1500, relation standard (400 points par facteur 10), prior gaussien centré sur 1500 avec σ = 400 points pour garantir des cotes finies.

## Review Focus

- Une partie doit toujours se terminer sur un gagnant ayant atteint 21 points ; testé par `test_game_is_reproducible`.
- Même graine + même protocole ⇒ mêmes résultats et même JSON ; testé par `test_championship_is_reproducible`.
- Chaque graine de mélange est jouée dans les deux sens, places inversées ; testé par `test_schedule_plays_each_seed_from_both_seats`.
- Le classement ne dépend pas de l’ordre des parties et reste fini face à une IA invaincue ; testé par `test_ratings_do_not_depend_on_game_order` et `test_undefeated_player_gets_a_finite_rating`.
- Un nombre de tours nul doit échouer clairement au lieu de produire un classement vide ; testé par `test_negative_rounds_are_rejected`.

---

### Task 1: Parties complètes et calendrier

**Files:**
- Create: `chkobba/championship.py`
- Test: `tests/test_championship.py`
- Modify: `docs/superpowers/specs/2026-12-07-ai-championship-design.md` (déjà créée, à committer avec cette tâche)

**Interfaces:**
- Consumes: `chkobba.engine.Game`, `chkobba.engine.TARGET_SCORE`, `chkobba.ai.make_ai`.
- Produces:
  - `play_game(level0: str, level1: str, seed: int) -> dict` avec les clés `"seed"` (int), `"levels"` (liste `[level0, level1]`), `"scores"` (liste de deux int), `"winner"` (nom du niveau gagnant).
  - `schedule(levels: Sequence[str], rounds: int, seed: int) -> list[tuple[str, str, int]]`.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
import unittest

from chkobba.championship import play_game, schedule
from chkobba.engine import TARGET_SCORE


class PlayGameTests(unittest.TestCase):
    def test_game_is_reproducible(self):
        first = play_game("facile", "moyen", seed=3)
        second = play_game("facile", "moyen", seed=3)
        self.assertEqual(first, second)
        self.assertGreaterEqual(max(first["scores"]), TARGET_SCORE)
        self.assertIn(first["winner"], ("facile", "moyen"))
        self.assertEqual(first["levels"], ["facile", "moyen"])
        self.assertEqual(first["seed"], 3)


class ScheduleTests(unittest.TestCase):
    def test_schedule_plays_each_seed_from_both_seats(self):
        games = schedule(("facile", "moyen"), rounds=2, seed=10)
        self.assertEqual(len(games), 4)
        self.assertEqual([game[2] for game in games], [10, 10, 11, 11])
        self.assertEqual(games[0][:2], ("facile", "moyen"))
        self.assertEqual(games[1][:2], ("moyen", "facile"))

    def test_schedule_covers_every_pair(self):
        games = schedule(("facile", "moyen", "difficile"), rounds=1, seed=0)
        pairs = {frozenset(game[:2]) for game in games}
        self.assertEqual(len(games), 6)
        self.assertEqual(len(pairs), 3)
```

- [ ] **Step 2: Lancer les tests pour vérifier l’échec**

Run: `uv run python -m unittest tests.test_championship.PlayGameTests -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'chkobba.championship'`.

- [ ] **Step 3: Implémenter `play_game` et `schedule`**

Dans `chkobba/championship.py`, créer les deux fonctions.

`play_game` : instancier `Game(seed)` et `[make_ai(level0, seed=seed * 2), make_ai(level1, seed=seed * 2 + 1)]`. Tant que `game.phase != "game_over"` : appeler `new_round()` après une manche terminée, boucler `game.choose_cut(ais[game.starter].keep_cut(game.cut_card))` jusqu’à `True` (recoupe comprise), puis jouer chaque tour avec l’IA du joueur et `game.play`. Le gagnant est `game.round_result.winner` ; retourner le dictionnaire décrit dans les Interfaces.

`schedule` : une paire par combinaison de niveaux dans l’ordre reçu ; pour chaque paire, `rounds` graines consécutives, chacune jouée deux fois avec les places inversées. Attribuer à chaque paire un bloc de graines disjoint : `seed + pair_index * rounds + index`.

- [ ] **Step 4: Lancer les tests pour vérifier le succès**

Run: `uv run python -m unittest tests.test_championship -v`
Expected: 3 tests PASS.

- [ ] **Step 5: Committer**

```bash
git add chkobba/championship.py tests/test_championship.py docs/superpowers/specs/2026-12-07-ai-championship-design.md
git commit -m "feat: ajouter le calendrier du championnat des IA"
```

---

### Task 2: Classement Elo

**Files:**
- Modify: `chkobba/championship.py`
- Modify: `tests/test_championship.py`

**Interfaces:**
- Consumes: rien de nouveau.
- Produces: `fit_elo(levels: Sequence[str], results: Sequence[tuple[str, str, str]], center: float = 1500.0, prior_sigma: float = 400.0) -> dict[str, float]`. Chaque résultat est `(niveau_siège_0, niveau_siège_1, niveau_gagnant)`.

- [ ] **Step 1: Ajouter les tests qui échouent**

Ajouter en tête de `tests/test_championship.py` : `import random` et `from chkobba.championship import fit_elo`. Puis :

```python
class EloTests(unittest.TestCase):
    def test_equal_results_leave_everyone_at_1500(self):
        results = [("a", "b", "a")] * 5 + [("a", "b", "b")] * 5
        ratings = fit_elo(("a", "b"), results)
        self.assertAlmostEqual(ratings["a"], 1500, places=6)
        self.assertAlmostEqual(ratings["b"], 1500, places=6)

    def test_ratings_do_not_depend_on_game_order(self):
        levels = ("facile", "moyen", "difficile")
        results = [
            ("facile", "moyen", "moyen"),
            ("moyen", "facile", "facile"),
            ("moyen", "difficile", "difficile"),
            ("difficile", "facile", "facile"),
            ("facile", "difficile", "difficile"),
        ]
        expected = fit_elo(levels, results)
        shuffled = list(results)
        random.Random(0).shuffle(shuffled)
        actual = fit_elo(levels, shuffled)
        for level in levels:
            self.assertAlmostEqual(expected[level], actual[level], places=6)

    def test_undefeated_player_gets_a_finite_rating(self):
        ratings = fit_elo(("a", "b"), [("a", "b", "a")] * 40)
        self.assertGreater(ratings["a"], 1500)
        self.assertLess(ratings["a"], 3000)
        self.assertLess(ratings["b"], 1500)
        self.assertGreater(ratings["b"], 0)

    def test_ratings_are_centered_near_1500(self):
        levels = ("facile", "moyen", "difficile")
        results = [
            ("facile", "moyen", "moyen"),
            ("moyen", "difficile", "difficile"),
            ("facile", "difficile", "difficile"),
        ]
        ratings = fit_elo(levels, results)
        self.assertAlmostEqual(sum(ratings.values()) / len(levels), 1500, places=3)
```

- [ ] **Step 2: Lancer les tests pour vérifier l’échec**

Run: `uv run python -m unittest tests.test_championship.EloTests -v`
Expected: FAIL, `ImportError: cannot import name 'fit_elo'`.

- [ ] **Step 3: Implémenter `fit_elo` par montée de coordonnées**

Initialiser toutes les cotes à `center`. Pour chaque niveau, calculer le gradient et la courbure de la log-vraisemblance :

- probabilité que le siège 0 gagne : `p = 1 / (1 + 10 ** ((ratings[seat1] - ratings[seat0]) / 400))` ;
- gradient : `sign * ln(10) / 400 * (gagné - p)`, avec `sign = 1` pour le siège 0 et `-1` pour le siège 1 ;
- courbure : `-(ln(10) / 400) ** 2 * p * (1 - p)`.

Ajouter le prior : gradient `(rating - center) / prior_sigma ** 2` en moins, courbure `-1 / prior_sigma ** 2`. Appliquer `rating += gradient / -courbure`. Répéter les balayages (500 maximum) jusqu’à ce que la plus grande correction d’un balayage soit inférieure à `1e-9`, puis retourner le dictionnaire.

- [ ] **Step 4: Lancer les tests pour vérifier le succès**

Run: `uv run python -m unittest tests.test_championship -v`
Expected: 7 tests PASS.

- [ ] **Step 5: Committer**

```bash
git add chkobba/championship.py tests/test_championship.py
git commit -m "feat: estimer les cotes Elo du championnat"
```

---

### Task 3: Championnat, rapport et commande

**Files:**
- Modify: `chkobba/championship.py`
- Modify: `tests/test_championship.py`
- Modify: `pyproject.toml:9-10`
- Modify: `README.md` (section « Benchmark des IA » et arborescence)

**Interfaces:**
- Consumes: `play_game`, `schedule`, `fit_elo`.
- Produces:
  - `run_championship(rounds: int = 10, seed: int = 0, levels: Sequence[str] | None = None) -> dict` avec les clés `"protocol"`, `"games"`, `"ratings"`. Par défaut, les niveaux sont `tuple(LEVELS)` (`facile`, `moyen`, `difficile`). Lever `ValueError` si `rounds < 1`.
  - `format_report(report: dict) -> str` : classement trié par cote décroissante, victoires/défaites par niveau, bilan de chaque duel.
  - `main(argv: list[str] | None = None) -> None` : options `--rounds`, `--seed`, `--json CHEMIN` ; imprime le rapport et la durée, écrit le JSON si demandé.
  - Entrée `chkobba-bench = "chkobba.championship:main"` dans `[project.scripts]`.

Le JSON contient `protocol` (`levels`, `rounds`, `seed`, `elo: {center, prior_sigma}`), `games` (les dictionnaires de `play_game`) et `ratings`. Ni date ni durée.

- [ ] **Step 1: Ajouter les tests qui échouent**

Ajouter en tête de `tests/test_championship.py` : `import json` et `from chkobba.championship import format_report, run_championship`. Puis :

```python
class ChampionshipTests(unittest.TestCase):
    def test_championship_is_reproducible(self):
        first = run_championship(rounds=2, seed=7, levels=("facile", "moyen"))
        second = run_championship(rounds=2, seed=7, levels=("facile", "moyen"))
        self.assertEqual(first, second)
        self.assertEqual(len(first["games"]), 4)
        self.assertEqual(first["protocol"]["rounds"], 2)
        self.assertEqual(set(first["ratings"]), {"facile", "moyen"})
        json.dumps(first)

    def test_negative_rounds_are_rejected(self):
        with self.assertRaises(ValueError):
            run_championship(rounds=0, levels=("facile", "moyen"))

    def test_report_lists_levels_and_duels(self):
        report = run_championship(rounds=1, seed=1, levels=("facile", "moyen"))
        text = format_report(report)
        self.assertIn("Facile", text)
        self.assertIn("Moyen", text)
        self.assertIn("Duels", text)
```

- [ ] **Step 2: Lancer les tests pour vérifier l’échec**

Run: `uv run python -m unittest tests.test_championship.ChampionshipTests -v`
Expected: FAIL, `ImportError: cannot import name 'run_championship'`.

- [ ] **Step 3: Implémenter le championnat, le rapport et la commande**

`run_championship` : valider `rounds`, appeler `schedule`, jouer chaque partie, construire `results = [(levels[0], levels[1], winner)]` et appeler `fit_elo`. Les cotes sont arrondies à l’affichage seulement, pas dans le JSON.

`format_report` : titre avec le nombre de parties, classement `1. Nom  cote  (V victoires, D défaites)`, puis une section `Duels` avec `"Nom A — Nom B : x–y"` dans l’ordre des paires. Utiliser `level.capitalize()` pour l’affichage.

`main` : `argparse` avec les trois options et des aides en français ; mesurer la durée avec `time.perf_counter()` autour de `run_championship` ; imprimer le rapport puis `Durée : N.N s` ; écrire le JSON avec `Path(...).write_text(json.dumps(..., ensure_ascii=False, indent=2) + "\n", encoding="utf-8")`.

Ajouter `chkobba-bench` dans `[project.scripts]` et un garde `if __name__ == "__main__": main()` pour `python3 -m chkobba.championship`.

README : section « Benchmark des IA » avec `uv run chkobba-bench`, `--rounds`, `--json` et l’équivalent `python3 -m chkobba.championship` ; ajouter `championship.py` à l’arborescence.

- [ ] **Step 4: Lancer tous les tests**

Run: `uv run python -m unittest discover -s tests -v`
Expected: tous les tests PASS.

- [ ] **Step 5: Vérifier la commande à la main**

Run: `uv run chkobba-bench --rounds 1 --seed 1 --json /tmp/chkobba-bench.json`
Expected: un classement à trois niveaux, une section `Duels`, la durée, et un fichier JSON valide contenant 6 parties.

- [ ] **Step 6: Committer**

```bash
git add chkobba/championship.py tests/test_championship.py pyproject.toml README.md
git commit -m "feat: ajouter la commande de benchmark des IA"
```

---

### Task 4: Mesurer le championnat par défaut

**Files:**
- Modify: aucune (vérification).

**Interfaces:**
- Consumes: la commande de la Task 3.

- [ ] **Step 1: Lancer le protocole par défaut**

Run: `uv run chkobba-bench --seed 0`
Expected: 60 parties, classement et durée affichés sans erreur.

- [ ] **Step 2: Consigner le résultat**

Rapporter à l’utilisateur le classement obtenu et la durée, pour choisir un volume supérieur si nécessaire. Si la durée reste raisonnable, ne rien modifier.

- [ ] **Step 3: Committer le plan**

```bash
git add docs/superpowers/plans/2026-12-07-ai-championship.md
git commit -m "docs: ajouter le plan du championnat des IA"
```
