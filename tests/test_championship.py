import contextlib
import io
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chkobba import championship
from chkobba.championship import (
    fit_elo,
    format_report,
    main,
    play_game,
    round_point_components,
    run_championship,
    schedule,
    schedule_v2,
    v2_seed,
    _ai_parameters,
)
from chkobba.engine import TARGET_SCORE, Game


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


class V2ScheduleTests(unittest.TestCase):
    def test_v2_seeds_ignore_the_level_list(self):
        two = schedule_v2(("facile", "moyen"), rounds=2, start=0, seed=5)
        three = schedule_v2(("facile", "moyen", "difficile"), rounds=2, start=0, seed=5)
        duel = [
            game for game in three if set(game[:2]) == {"facile", "moyen"}
        ]
        self.assertEqual(two, duel)

    def test_v2_a_later_batch_extends_the_series(self):
        head = schedule_v2(("facile", "moyen"), rounds=4, start=0, seed=5)
        tail = schedule_v2(("facile", "moyen"), rounds=2, start=2, seed=5)
        self.assertEqual(head[-4:], tail)

    def test_v2_completes_each_pair_before_the_next_index(self):
        games = schedule_v2(("facile", "moyen"), rounds=2, start=0, seed=9)
        for first, second in (games[0:2], games[2:4]):
            self.assertEqual(first[2], second[2])
            self.assertEqual(first[:2], tuple(reversed(second[:2])))

    def test_v2_level_permutation_keeps_indices_stable(self):
        straight = schedule_v2(("facile", "moyen"), rounds=1, start=0, seed=3)
        swapped = schedule_v2(("moyen", "facile"), rounds=1, start=0, seed=3)
        self.assertEqual(
            [game[2] for game in straight], [game[2] for game in swapped]
        )

    def test_v2_seed_is_injective_per_series(self):
        self.assertNotEqual(v2_seed(0, 5), v2_seed(1, 5))
        with self.assertRaises(ValueError):
            v2_seed(0, 999_999_999)


class V2ProtocolTests(unittest.TestCase):
    LEVELS = ("facile", "moyen")

    def test_v2_report_pairs_seats_on_shared_seeds(self):
        report = run_championship(
            rounds=2, seed=11, levels=self.LEVELS, protocol="v2"
        )
        self.assertEqual(report["protocol"]["version"], 2)
        self.assertEqual(report["protocol"]["start"], 0)
        self.assertEqual(len(report["duels"]), 1)
        games = report["duels"][0]["games"]
        self.assertEqual(len(games), 4)
        self.assertEqual(games[0]["seed"], games[1]["seed"])
        self.assertNotEqual(games[0]["seed"], games[2]["seed"])

    def test_v2_seeds_do_not_depend_on_participating_levels(self):
        report = run_championship(
            rounds=2, seed=11, levels=self.LEVELS, protocol="v2"
        )
        full = run_championship(
            rounds=2, seed=11, levels=("facile", "moyen", "difficile"), protocol="v2"
        )
        duel = next(
            d for d in full["duels"] if set(d["levels"]) == set(self.LEVELS)
        )
        self.assertEqual(
            [game["seed"] for game in duel["games"]],
            [game["seed"] for game in report["duels"][0]["games"]],
        )

    def test_v2_batch_split_reproduces_the_whole_run(self):
        whole = run_championship(
            rounds=2, seed=11, levels=self.LEVELS, protocol="v2"
        )
        first = run_championship(
            rounds=1, seed=11, levels=self.LEVELS, protocol="v2", start=0
        )
        second = run_championship(
            rounds=1, seed=11, levels=self.LEVELS, protocol="v2", start=1
        )
        self.assertEqual(
            whole["duels"][0]["games"],
            first["duels"][0]["games"] + second["duels"][0]["games"],
        )

    def test_start_requires_protocol_v2(self):
        with self.assertRaises(ValueError):
            run_championship(rounds=1, levels=self.LEVELS, start=3)

    def test_unknown_protocol_is_rejected(self):
        with self.assertRaises(ValueError):
            run_championship(rounds=1, levels=self.LEVELS, protocol="v3")

    def test_unknown_level_is_rejected(self):
        with self.assertRaises(ValueError):
            run_championship(rounds=1, levels=("moyen", "inconnu"))


class CliTests(unittest.TestCase):
    def test_main_v2_writes_json_with_protocol_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "resultats.json"
            with contextlib.redirect_stdout(io.StringIO()) as out:
                main(
                    [
                        "--protocol",
                        "v2",
                        "--levels",
                        "facile,moyen",
                        "--rounds",
                        "1",
                        "--seed",
                        "3",
                        "--json",
                        str(path),
                    ]
                )
            report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(report["protocol"]["version"], 2)
        self.assertEqual(report["protocol"]["levels"], ["facile", "moyen"])
        self.assertEqual(len(report["duels"][0]["games"]), 2)
        self.assertIn("Moyen", out.getvalue())

    def test_main_rejects_unknown_level_with_parser_error(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stdout(io.StringIO()):
                main(["--levels", "facile,mystere", "--rounds", "1"])


class RoundRecordTests(unittest.TestCase):
    def test_round_records_recompose_the_round_points(self):
        record = play_game("facile", "moyen", seed=4)
        previous = [0, 0]
        for entry in record["rounds"]:
            parts = round_point_components(entry)
            self.assertEqual(
                entry["points"][0] - entry["points"][1], sum(parts.values())
            )
            self.assertEqual(
                entry["totals"], [p + q for p, q in zip(previous, entry["points"])]
            )
            self.assertIn(entry["starter"], (0, 1))
            self.assertIsInstance(entry["cut_kept"], bool)
            previous = entry["totals"]
        self.assertEqual(record["scores"], previous)
        self.assertGreaterEqual(len(record["rounds"]), 1)

    def test_tied_categories_score_zero(self):
        entry = {
            "starter": 0,
            "cut_kept": True,
            "final_points": {"carta": None, "dinari": 0, "barmila": None, "saba": 1},
            "chkobbas": [0, 1],
            "points": [1, 2],
            "totals": [1, 2],
        }
        parts = round_point_components(entry)
        self.assertEqual(parts["carta"], 0)
        self.assertEqual(parts["barmila"], 0)
        self.assertEqual(parts["dinari"], 1)
        self.assertEqual(parts["saba"], -1)
        self.assertEqual(parts["chkobba"], -1)
        self.assertEqual(sum(parts.values()), -1)

    def test_cut_refusal_still_completes_and_records(self):
        seed = None
        for candidate in range(500):
            game = Game(candidate)
            keep = game.cut_card.rank >= 7  # politique de coupe de ChkobbaAI
            if not game.choose_cut(keep):
                seed = candidate
                break
        self.assertIsNotNone(seed, "aucune coupe refusée trouvée")
        record = play_game("moyen", "facile", seed)
        self.assertIn(record["winner"], ("moyen", "facile"))
        first = record["rounds"][0]
        self.assertEqual(first["starter"], 0)
        self.assertIsInstance(first["cut_kept"], bool)


class TimingTests(unittest.TestCase):
    def test_timings_summarize_decisions_per_level(self):
        report = run_championship(
            rounds=1, seed=13, levels=("facile", "moyen"), protocol="v2"
        )
        timings = report["timings"]
        self.assertEqual(set(timings), {"facile", "moyen"})
        for level in ("facile", "moyen"):
            summary = timings[level]
            self.assertGreater(summary["moves"], 0)
            self.assertGreaterEqual(summary["p95_ms"], summary["median_ms"])
            self.assertGreaterEqual(summary["max_ms"], summary["p95_ms"])
            self.assertLessEqual(summary["forced_moves"], summary["moves"])
            for deal, per_deal in summary["by_deal"].items():
                self.assertGreater(per_deal["moves"], 0)
                self.assertGreaterEqual(per_deal["max_ms"], per_deal["median_ms"])
        # Le chronométrage vit à part : les parties restent reproductibles.
        self.assertNotIn("timings", report["duels"][0]["games"][0])

    def test_ai_parameters_list_the_simulation_budget(self):
        parameters = _ai_parameters(("facile", "moyen", "difficile"))
        self.assertEqual(parameters["facile"]["class"], "EasyAI")
        self.assertEqual(parameters["moyen"]["class"], "ChkobbaAI")
        self.assertEqual(parameters["difficile"]["simulations"], 16)
        self.assertNotIn("simulations", parameters["facile"])

    def test_v2_report_carries_environment_and_regenerates_from_json(self):
        report = run_championship(
            rounds=1, seed=13, levels=("facile", "moyen"), protocol="v2"
        )
        environment = report["environment"]
        self.assertIn("revision", environment)
        self.assertIn("python", environment)
        self.assertIn("platform", environment)
        self.assertEqual(report["ai"]["facile"]["class"], "EasyAI")
        reloaded = json.loads(json.dumps(report))
        self.assertEqual(format_report(reloaded), format_report(report))


if __name__ == "__main__":
    unittest.main()
