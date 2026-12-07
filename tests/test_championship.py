import json
import random
import unittest

from chkobba.championship import (
    fit_elo,
    format_report,
    play_game,
    run_championship,
    schedule,
)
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


if __name__ == "__main__":
    unittest.main()
