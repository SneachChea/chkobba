import contextlib
import hashlib
import io
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chkobba import championship
from chkobba.ai import LEVELS, ChkobbaAI, make_ai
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
    bootstrap_mean_ci,
    compare_duels,
    duel_stats,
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


class ExtremeWitnessTests(unittest.TestCase):
    """§3.1 : Extrême démarrait témoin de Difficile. Depuis §3.2 il diverge
    volontairement ; les traces figées de Difficile restent contraignantes."""

    SERIES = 30

    @staticmethod
    def _play_with_moves(level0, level1, seed):
        """Rejoue une partie en enregistrant coupes et coups, comme play_game."""
        game = Game(seed)
        ais = [
            make_ai(level0, seed=seed + 1_000_003),
            make_ai(level1, seed=seed + 2_000_006),
        ]
        cuts = []
        moves = []
        while game.phase != "game_over":
            if game.phase == "round_over":
                game.new_round()
            while True:
                cut_kept = ais[game.starter].keep_cut(game.cut_card)
                if game.choose_cut(cut_kept):
                    cuts.append((game.round_number, game.starter, cut_kept))
                    break
            while game.phase == "playing":
                player = game.turn
                card, capture = ais[player].choose(game, player)
                moves.append((game.deal_index, player, card, tuple(capture)))
                game.play(player, card, capture)
        return cuts, moves, game

    @staticmethod
    def _trace_digest(trace):
        """Digest d'une trace reproductible (coupes, coups, scores, gagnant)."""
        cuts, moves, game = trace
        payload = repr((cuts, moves, game.scores, game.round_result.winner))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def test_v2_bench_runs_the_extreme_candidate(self):
        report = run_championship(
            rounds=1, seed=self.SERIES, levels=("extrême", "moyen"), protocol="v2"
        )
        self.assertEqual(report["protocol"]["levels"], ["extrême", "moyen"])
        self.assertEqual(
            report["ai"]["extrême"], {"class": "ExtremeAI", "simulations": 16}
        )
        duel = report["duels"][0]
        expected = v2_seed(self.SERIES, 0)
        self.assertEqual([game["seed"] for game in duel["games"]], [expected, expected])
        self.assertEqual(duel["games"][0]["levels"], ["extrême", "moyen"])
        self.assertEqual(duel["games"][1]["levels"], ["moyen", "extrême"])
        self.assertIn(duel["games"][0]["winner"], ("extrême", "moyen"))
        self.assertIn("extrême", report["timings"])

    def test_extreme_witness_duel_keeps_seeds_but_diverges(self):
        duels = {}
        for pair in (("difficile", "moyen"), ("extrême", "moyen")):
            report = run_championship(
                rounds=1, seed=self.SERIES, levels=pair, protocol="v2"
            )
            duels[pair] = report["duels"][0]
        difficult = duels[("difficile", "moyen")]["games"]
        extreme = duels[("extrême", "moyen")]["games"]
        for extreme_game, difficult_game in zip(extreme, difficult):
            self.assertEqual(extreme_game["seed"], difficult_game["seed"])
        # Partie complète figée avant extraction (§3.1) : série 30, paire 0.
        # Difficile garde ses traces, Extrême diverge par ses objectifs.
        self.assertEqual(
            [game["winner"] for game in difficult], ["moyen", "difficile"]
        )
        self.assertEqual(
            [game["scores"] for game in difficult], [[20, 22], [6, 24]]
        )
        self.assertEqual([len(game["rounds"]) for game in difficult], [7, 6])
        self.assertEqual(
            [game["winner"] for game in extreme], ["moyen", "extrême"]
        )
        self.assertEqual(
            [game["scores"] for game in extreme], [[20, 21], [15, 21]]
        )
        self.assertEqual([len(game["rounds"]) for game in extreme], [8, 7])

    def test_extreme_moves_diverge_from_the_frozen_difficile_traces(self):
        seed = v2_seed(self.SERIES, 0)
        traces = {}
        for order in (
            ("moyen", "difficile"),
            ("difficile", "moyen"),
            ("moyen", "extrême"),
            ("extrême", "moyen"),
        ):
            traces[order] = self._play_with_moves(*order, seed)
        # Traces figées du témoin Difficile avant extraction (§3.1) : digest
        # des coupes et coups ordonnés, chaque siège, série 30 paire 0.
        self.assertEqual(
            self._trace_digest(traces[("moyen", "difficile")]),
            "bc629eb5f41ea5bb",
        )
        self.assertEqual(
            self._trace_digest(traces[("difficile", "moyen")]),
            "3b48cd1b8ae8575f",
        )
        self.assertEqual(len(traces[("moyen", "difficile")][1]), 216)
        self.assertEqual(len(traces[("difficile", "moyen")][1]), 252)
        # §3.2 objectifs : les deux traces d'Extrême sont re-figées ; la
        # politique de rollout diverge tôt et souvent de Difficile.
        self.assertEqual(
            self._trace_digest(traces[("moyen", "extrême")]),
            "36ef3c27293c5a95",
        )
        self.assertEqual(
            self._trace_digest(traces[("extrême", "moyen")]),
            "8ecd6833ed7fb532",
        )
        self.assertEqual(len(traces[("moyen", "extrême")][1]), 252)
        self.assertEqual(len(traces[("extrême", "moyen")][1]), 288)
        self.assertEqual(traces[("extrême", "moyen")][2].scores, [20, 21])
        diffs = [
            index
            for index, (extreme_move, difficult_move) in enumerate(
                zip(
                    traces[("extrême", "moyen")][1],
                    traces[("difficile", "moyen")][1],
                )
            )
            if extreme_move != difficult_move
        ]
        self.assertEqual(diffs[:1], [6])
        self.assertEqual(len(diffs), 140)

    def test_bench_accepts_levels_registered_at_runtime(self):
        # Les scripts témoin inscrivent leurs variantes dans LEVELS après
        # l'import (scripts/witness_minimax.py) : le banc doit les accepter.
        LEVELS["témoin-temporaire"] = ChkobbaAI
        try:
            self.assertIsInstance(make_ai("témoin-temporaire"), ChkobbaAI)
            report = run_championship(
                rounds=1,
                seed=self.SERIES,
                levels=("témoin-temporaire", "facile"),
                protocol="v2",
            )
            self.assertEqual(report["ai"]["témoin-temporaire"], {"class": "ChkobbaAI"})
        finally:
            del LEVELS["témoin-temporaire"]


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


def _synthetic_duel(levels, series, start, rounds, game_winners, rounds_by_game=None):
    """Duel synthétique : game_winners donne le gagnant de chaque partie."""
    games = []
    for index in range(len(game_winners) // 2):
        seed = series * 1_000_000 + start + index
        for seat in (0, 1):
            seat_levels = list(levels) if seat == 0 else list(reversed(levels))
            game_rounds = (
                rounds_by_game[2 * index + seat]
                if rounds_by_game
                else [
                    {
                        "starter": 0,
                        "cut_kept": True,
                        "final_points": {
                            "carta": 0, "dinari": 1, "barmila": None, "saba": 0,
                        },
                        "chkobbas": [1, 0],
                        "points": [2, 0],
                        "totals": [2, 0],
                    }
                ]
            )
            games.append(
                {
                    "seed": seed,
                    "levels": seat_levels,
                    "scores": [21, 10],
                    "winner": game_winners[2 * index + seat],
                    "rounds": game_rounds,
                }
            )
    return {
        "levels": list(levels),
        "series": series,
        "start": start,
        "rounds": rounds,
        "games": games,
    }


def _variant_duel(variant, series, start, rounds, pair_wins):
    """Duel (moyen, variante) : pair_wins[i] = victoires de la variante, paire i."""
    game_winners = []
    for total in pair_wins:
        game_winners.extend([variant] * total + ["moyen"] * (2 - total))
    return _synthetic_duel(["moyen", variant], series, start, rounds, game_winners)


class DuelStatsTests(unittest.TestCase):
    def test_duel_stats_counts_wins_seats_and_rates(self):
        duel = _synthetic_duel(
            ["a", "b"], series=5, start=0, rounds=2,
            game_winners=["a", "b", "a", "a"],
        )
        stats = duel_stats(duel)
        self.assertEqual(stats["games"], 4)
        self.assertEqual(stats["wins"], {"a": 3, "b": 1})
        self.assertEqual(stats["win_rate"]["a"], 0.75)
        self.assertAlmostEqual(sum(stats["win_rate"].values()), 1.0)
        # Le gagnant est compté dans SON siège : b gagne en siège 0 (partie 1).
        self.assertEqual(stats["seats"]["a"], {0: 2, 1: 1})
        self.assertEqual(stats["seats"]["b"], {0: 1, 1: 0})
        low, high = stats["ci95"]["a"]
        self.assertLessEqual(low, 0.75)
        self.assertLessEqual(0.75, high)
        self.assertLess(low, high)
        self.assertEqual([stats["ci95"]["b"][0], stats["ci95"]["b"][1]], [1 - high, 1 - low])

    def test_duel_stats_decomposes_point_diff(self):
        round_a = {
            "starter": 0, "cut_kept": True,
            "final_points": {"carta": 0, "dinari": None, "barmila": None, "saba": None},
            "chkobbas": [1, 0], "points": [2, 0], "totals": [2, 0],
        }
        round_b = {
            "starter": 1, "cut_kept": False,
            "final_points": {"carta": None, "dinari": None, "barmila": None, "saba": 0},
            "chkobbas": [0, 0], "points": [1, 0], "totals": [1, 0],
        }
        duel = _synthetic_duel(
            ["a", "b"], series=5, start=0, rounds=1,
            game_winners=["a", "a"],
            rounds_by_game=[[round_a], [round_b]],
        )
        stats = duel_stats(duel)
        diff = stats["point_diff_per_round"]
        self.assertEqual(diff["carta"], 0.5)
        self.assertEqual(diff["chkobba"], 0.5)
        self.assertEqual(diff["saba"], -0.5)
        self.assertEqual(diff["dinari"], 0.0)
        self.assertEqual(diff["total"], 0.5)
        self.assertEqual(stats["chkobba_made_per_game"]["a"], 0.5)
        self.assertEqual(stats["chkobba_made_per_game"]["b"], 0.0)
        self.assertEqual(stats["rounds_per_game"], 1.0)

    def test_duel_stats_on_a_real_run(self):
        report = run_championship(
            rounds=1, seed=17, levels=("facile", "moyen"), protocol="v2"
        )
        stats = duel_stats(report["duels"][0])
        self.assertEqual(stats["games"], 2)
        self.assertAlmostEqual(sum(stats["win_rate"].values()), 1.0)
        self.assertGreaterEqual(stats["ci95"]["facile"][0], 0.0)
        self.assertLessEqual(stats["ci95"]["facile"][1], 1.0)
        self.assertEqual(
            set(stats["point_diff_per_round"]),
            {"carta", "dinari", "barmila", "saba", "chkobba", "total"},
        )
        # Le gagnant de chaque partie est bien compté dans son propre siège.
        seat_wins = sum(
            stats["seats"][game["winner"]][0 if game["levels"][0] == game["winner"] else 1]
            for game in report["duels"][0]["games"]
        )
        self.assertEqual(seat_wins, stats["games"])

    def test_duel_stats_refuses_incomplete_or_malformed_pairs(self):
        duel = _synthetic_duel(
            ["a", "b"], series=5, start=0, rounds=2,
            game_winners=["a", "b", "a", "a"],
        )
        truncated = dict(duel, games=duel["games"][:3])
        with self.assertRaises(ValueError, msg="partie manquante"):
            duel_stats(truncated)
        wrong_seed = json.loads(json.dumps(duel))
        wrong_seed["games"][2]["seed"] += 7
        with self.assertRaises(ValueError, msg="graine non conforme à v2"):
            duel_stats(wrong_seed)
        swapped_seats = json.loads(json.dumps(duel))
        swapped_seats["games"][0]["levels"] = ["b", "a"]
        with self.assertRaises(ValueError, msg="sièges désordonnés"):
            duel_stats(swapped_seats)


class BootstrapTests(unittest.TestCase):
    def test_bootstrap_bounds_bracket_the_mean(self):
        low, high = bootstrap_mean_ci([0.5, 1.0, 0.5, 1.0])
        self.assertLessEqual(low, 0.75)
        self.assertLessEqual(0.75, high)

    def test_bootstrap_is_deterministic_for_a_fixed_seed(self):
        values = [float(value) for value in range(20)]
        self.assertEqual(
            bootstrap_mean_ci(values, draws=500, seed=3),
            bootstrap_mean_ci(values, draws=500, seed=3),
        )

    def test_bootstrap_of_nothing_is_refused(self):
        with self.assertRaises(ValueError):
            bootstrap_mean_ci([])


class CompareTests(unittest.TestCase):
    def test_mean_diff_on_a_known_pattern(self):
        first = _variant_duel("x", series=20, start=0, rounds=4, pair_wins=[2, 2, 2, 0])
        second = _variant_duel("y", series=20, start=0, rounds=4, pair_wins=[2, 0, 0, 0])
        comparison = compare_duels(first, second)
        self.assertEqual(comparison["opponent"], "moyen")
        self.assertEqual(comparison["variants"], ["x", "y"])
        self.assertEqual(comparison["pairs"], 4)
        self.assertEqual(comparison["win_rate"]["x"], 0.75)
        self.assertEqual(comparison["win_rate"]["y"], 0.25)
        self.assertEqual(comparison["mean_diff_per_game"], 0.5)
        low, high = comparison["ci95"]
        self.assertLessEqual(low, 0.5)
        self.assertLessEqual(0.5, high)
        self.assertEqual(comparison["disagreeing_pairs"], 2)

    def test_half_swept_pairs_cancel_out_but_disagree_everywhere(self):
        first = _variant_duel("x", series=20, start=0, rounds=4, pair_wins=[2, 2, 0, 0])
        second = _variant_duel("y", series=20, start=0, rounds=4, pair_wins=[0, 0, 2, 2])
        comparison = compare_duels(first, second)
        self.assertEqual(comparison["mean_diff_per_game"], 0.0)
        self.assertEqual(comparison["disagreeing_pairs"], 4)

    def test_comparison_is_antisymmetric(self):
        first = _variant_duel("x", series=20, start=0, rounds=3, pair_wins=[2, 1, 0])
        second = _variant_duel("y", series=20, start=0, rounds=3, pair_wins=[1, 1, 2])
        forward = compare_duels(first, second)
        backward = compare_duels(second, first)
        self.assertEqual(
            forward["mean_diff_per_game"], -backward["mean_diff_per_game"]
        )

    def test_compare_refuses_unpaired_duels(self):
        good = _variant_duel("x", series=20, start=0, rounds=2, pair_wins=[2, 0])
        cases = {
            "série": _variant_duel("y", series=21, start=0, rounds=2, pair_wins=[2, 0]),
            "départ": _variant_duel("y", series=20, start=4, rounds=2, pair_wins=[2, 0]),
            "volume": _variant_duel("y", series=20, start=0, rounds=3, pair_wins=[2, 0, 0]),
            "mêmes niveaux": _synthetic_duel(
                ["moyen", "x"], series=20, start=0, rounds=2,
                game_winners=["x", "moyen", "moyen", "x"],
            ),
            "deux niveaux différents": _synthetic_duel(
                ["autre", "y"], series=20, start=0, rounds=2,
                game_winners=["y", "autre", "autre", "y"],
            ),
        }
        for label, duel in cases.items():
            with self.assertRaises(ValueError, msg=label):
                compare_duels(good, duel)

    def test_compare_refuses_unshared_seeds(self):
        first = _variant_duel("x", series=20, start=0, rounds=2, pair_wins=[2, 0])
        tampered = _variant_duel("y", series=20, start=0, rounds=2, pair_wins=[0, 2])
        tampered["games"][2]["seed"] += 7
        with self.assertRaises(ValueError):
            compare_duels(first, tampered)

    def test_compare_flags_small_and_degenerate_lots(self):
        from chkobba.championship import _format_comparison

        small = _variant_duel("x", series=20, start=0, rounds=1, pair_wins=[2])
        swept = _variant_duel("y", series=20, start=0, rounds=1, pair_wins=[0])
        text = _format_comparison(compare_duels(small, swept))
        self.assertIn("lot trop petit", text)
        self.assertNotIn("gain établi", text)

        pattern = [2] * 11 + [1]
        first = _variant_duel("x", series=20, start=0, rounds=12, pair_wins=pattern)
        second = _variant_duel("y", series=20, start=0, rounds=12, pair_wins=[0] * 12)
        text = _format_comparison(compare_duels(first, second))
        self.assertIn("gain établi", text)

        degenerate = _variant_duel("x", series=20, start=0, rounds=12, pair_wins=[2] * 12)
        lost = _variant_duel("y", series=20, start=0, rounds=12, pair_wins=[0] * 12)
        text = _format_comparison(compare_duels(degenerate, lost))
        self.assertIn("dégénérée", text)
        self.assertNotIn("gain établi", text)

    def test_negative_series_is_refused(self):
        with self.assertRaises(ValueError):
            run_championship(rounds=1, levels=("facile", "moyen"), seed=-1)
        with self.assertRaises(ValueError):
            run_championship(
                rounds=1, levels=("facile", "moyen"), protocol="v2", seed=-1
            )


class ReportFormatTests(unittest.TestCase):
    def test_v2_report_prints_duel_details_and_timing(self):
        duel = _variant_duel("difficile", series=20, start=0, rounds=2, pair_wins=[2, 1])
        report = {
            "protocol": {
                "version": 2, "levels": ["moyen", "difficile"],
                "seed": 20, "rounds": 2, "start": 0,
            },
            "ratings": {"moyen": 1450.0, "difficile": 1550.0},
            "duels": [duel],
            "timings": {
                "difficile": {
                    "moves": 10, "forced_moves": 2,
                    "median_ms": 40.0, "p95_ms": 90.0, "max_ms": 120.0,
                    "non_forced": {"moves": 8, "median_ms": 45.0, "p95_ms": 95.0, "max_ms": 120.0},
                    "by_deal": {"1": {"moves": 4, "median_ms": 40.0, "p95_ms": 60.0, "max_ms": 60.0}},
                }
            },
        }
        text = format_report(report)
        self.assertIn("victoires", text)
        self.assertIn("écart moyen de points", text)
        self.assertIn("chkobbas par partie", text)
        self.assertIn("Temps de décision", text)
        self.assertIn("75.0 %", text)
        # Lot réduit : l'intervalle affiché ne vaut que comme indication.
        self.assertIn("lot réduit", text)


class CompareCliTests(unittest.TestCase):
    @staticmethod
    def _write_report(path, duel):
        path.write_text(
            json.dumps(
                {
                    "protocol": {"version": 2},
                    "duels": [duel],
                }
            ),
            encoding="utf-8",
        )

    def test_main_compare_prints_the_paired_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "courant.json"
            second = Path(tmp) / "temoin.json"
            self._write_report(
                first, _variant_duel("difficile", series=20, start=0, rounds=2, pair_wins=[2, 2]),
            )
            self._write_report(
                second,
                _variant_duel(
                    "difficile-sans-minimax", series=20, start=0, rounds=2, pair_wins=[0, 1],
                ),
            )
            with contextlib.redirect_stdout(io.StringIO()) as out:
                main(["--compare", str(first), str(second)])
        text = out.getvalue()
        self.assertIn("difficile-sans-minimax", text)
        self.assertIn("100.0 %", text)
        self.assertIn("25.0 %", text)
        # Deux paires balayées : écart apparent, mais lot trop petit pour
        # l'affirmer établi.
        self.assertIn("lot trop petit", text)
        self.assertNotIn("gain établi", text)

    def test_main_compare_refuses_v1_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v1.json"
            path.write_text(
                json.dumps({"protocol": {"version": 1}, "games": []}),
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit):
                with contextlib.redirect_stdout(io.StringIO()):
                    main(["--compare", str(path), str(path)])


if __name__ == "__main__":
    unittest.main()
