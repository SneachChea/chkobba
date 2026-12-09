import json
import random
import unittest
from unittest import mock

from chkobba import championship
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

    def test_deal_and_seat_streams_use_distinct_seeds(self):
        with (
            mock.patch.object(championship, "Game", wraps=championship.Game) as game,
            mock.patch.object(championship, "make_ai", wraps=championship.make_ai) as ai,
        ):
            play_game("facile", "moyen", seed=0)
        game_seed = game.call_args.args[0]
        seat_seeds = [call.kwargs["seed"] for call in ai.call_args_list]
        self.assertEqual(len({game_seed, *seat_seeds}), 3)


class ScheduleTests(unittest.TestCase):
    def test_schedule_plays_each_seed_from_both_seats(self):
        games = schedule(("facile", "moyen"), rounds=2, seed=10)
        self.assertEqual(len(games), 4)
        self.assertEqual(games[0][2], games[1][2])
        self.assertEqual(games[2][2], games[3][2])
        self.assertNotEqual(games[1][2], games[2][2])
        self.assertEqual(games[0][:2], ("facile", "moyen"))
        self.assertEqual(games[1][:2], ("moyen", "facile"))

    def test_schedule_covers_every_pair(self):
        games = schedule(("facile", "moyen", "difficile"), rounds=1, seed=0)
        pairs = {frozenset(game[:2]) for game in games}
        self.assertEqual(len(games), 6)
        self.assertEqual(len(pairs), 3)

    def test_distinct_championship_seeds_do_not_share_games(self):
        first = {game[2] for game in schedule(("facile", "moyen"), rounds=3, seed=0)}
        second = {game[2] for game in schedule(("facile", "moyen"), rounds=3, seed=1)}
        self.assertFalse(first & second)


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

    def test_large_championship_ratings_converge_and_center(self):
        levels = ("a", "b", "c")
        results = (
            [("a", "b", "a")] * 108
            + [("a", "b", "b")] * 12
            + [("a", "c", "a")] * 60
            + [("a", "c", "c")] * 60
            + [("b", "c", "b")] * 108
            + [("b", "c", "c")] * 12
        )
        ratings = fit_elo(levels, results)
        self.assertAlmostEqual(sum(ratings.values()) / len(levels), 1500, places=2)
        self.assertAlmostEqual(ratings["b"], 1500, places=2)
        self.assertAlmostEqual(ratings["a"], 1599.79, places=2)
        self.assertAlmostEqual(ratings["c"], 1400.21, places=2)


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
