"""Championnat reproductible des IA de Chkobba."""
from __future__ import annotations

import argparse
import json
import math
import time
from collections.abc import Sequence
from pathlib import Path

from .ai import LEVELS, make_ai
from .engine import Game

START_RATING = 1500.0
PRIOR_SIGMA = 400.0
DEFAULT_ROUNDS = 10
DEFAULT_SEED = 0
DEFAULT_LEVELS = tuple(LEVELS)


def play_game(level0: str, level1: str, seed: int) -> dict:
    """Joue une partie complète et retourne son résultat."""
    game = Game(seed)
    ais = [make_ai(level0, seed=seed * 2), make_ai(level1, seed=seed * 2 + 1)]
    while game.phase != "game_over":
        if game.phase == "round_over":
            game.new_round()
        while not game.choose_cut(ais[game.starter].keep_cut(game.cut_card)):
            pass
        while game.phase == "playing":
            player = game.turn
            card, capture = ais[player].choose(game, player)
            game.play(player, card, capture)
    return {
        "seed": seed,
        "levels": [level0, level1],
        "scores": list(game.scores),
        "winner": [level0, level1][game.round_result.winner],
    }


def schedule(
    levels: Sequence[str], rounds: int, seed: int
) -> list[tuple[str, str, int]]:
    """Calendrier : chaque paire joue chaque graine dans les deux places."""
    games: list[tuple[str, str, int]] = []
    pairs = [(a, b) for index, a in enumerate(levels) for b in levels[index + 1 :]]
    for pair_index, (a, b) in enumerate(pairs):
        for index in range(rounds):
            game_seed = seed + pair_index * rounds + index
            games.append((a, b, game_seed))
            games.append((b, a, game_seed))
    return games


def fit_elo(
    levels: Sequence[str],
    results: Sequence[tuple[str, str, str]],
    center: float = START_RATING,
    prior_sigma: float = PRIOR_SIGMA,
) -> dict[str, float]:
    """Cotes Elo par maximum a posteriori, indépendantes de l'ordre des parties."""
    ratings = dict.fromkeys(levels, center)
    ln10 = math.log(10)
    scale = 400.0

    def gradient_and_curvature(level: str) -> tuple[float, float]:
        gradient = 0.0
        curvature = 0.0
        for seat0, seat1, winner in results:
            if level not in (seat0, seat1):
                continue
            p = 1.0 / (1.0 + 10 ** ((ratings[seat1] - ratings[seat0]) / scale))
            sign = 1.0 if level == seat0 else -1.0
            gradient += sign * ln10 / scale * ((1.0 if winner == seat0 else 0.0) - p)
            curvature -= (ln10 / scale) ** 2 * p * (1.0 - p)
        gradient -= (ratings[level] - center) / prior_sigma**2
        curvature -= 1.0 / prior_sigma**2
        return gradient, curvature

    for _ in range(500):
        largest = 0.0
        for level in levels:
            gradient, curvature = gradient_and_curvature(level)
            step = gradient / -curvature
            ratings[level] += step
            largest = max(largest, abs(step))
        if largest < 1e-9:
            break
    return ratings


def run_championship(
    rounds: int = DEFAULT_ROUNDS,
    seed: int = DEFAULT_SEED,
    levels: Sequence[str] | None = None,
) -> dict:
    """Joue le calendrier complet et retourne protocole, parties et cotes."""
    if rounds < 1:
        raise ValueError("le nombre d'allers-retours doit être au moins 1")
    levels = tuple(levels or DEFAULT_LEVELS)
    games = [
        play_game(level0, level1, game_seed)
        for level0, level1, game_seed in schedule(levels, rounds, seed)
    ]
    results = [
        (game["levels"][0], game["levels"][1], game["winner"]) for game in games
    ]
    return {
        "protocol": {
            "levels": list(levels),
            "rounds": rounds,
            "seed": seed,
            "elo": {"center": START_RATING, "prior_sigma": PRIOR_SIGMA},
        },
        "games": games,
        "ratings": fit_elo(levels, results),
    }


def format_report(report: dict) -> str:
    """Rapport lisible : classement Elo et bilan de chaque duel."""
    games = report["games"]
    levels = report["protocol"]["levels"]
    ratings = report["ratings"]
    wins = dict.fromkeys(levels, 0)
    losses = dict.fromkeys(levels, 0)
    for game in games:
        winner = game["winner"]
        loser = game["levels"][1] if winner == game["levels"][0] else game["levels"][0]
        wins[winner] += 1
        losses[loser] += 1

    lines = [
        f"Championnat Chkobba — {len(levels)} niveaux, "
        f"graine {report['protocol']['seed']}, "
        f"{report['protocol']['rounds']} allers-retours par duel "
        f"({len(games)} parties)",
        "",
        "Classement Elo (moyenne 1500)",
    ]
    ranking = sorted(levels, key=lambda level: ratings[level], reverse=True)
    for position, level in enumerate(ranking, 1):
        lines.append(
            f"{position}. {level.capitalize():<10} {ratings[level]:5.0f}  "
            f"({wins[level]} V, {losses[level]} D)"
        )

    lines.extend(("", "Duels"))
    for index, first in enumerate(levels):
        for second in levels[index + 1 :]:
            pair = [game for game in games if set(game["levels"]) == {first, second}]
            first_wins = sum(1 for game in pair if game["winner"] == first)
            lines.append(
                f"{first.capitalize()} — {second.capitalize()} : "
                f"{first_wins}–{len(pair) - first_wins}"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    """Commande `chkobba-bench` : championnat, rapport et export JSON."""
    parser = argparse.ArgumentParser(
        description="Championnat reproductible des IA de Chkobba."
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=DEFAULT_ROUNDS,
        help=f"allers-retours par duel (défaut : {DEFAULT_ROUNDS})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"graine du championnat (défaut : {DEFAULT_SEED})",
    )
    parser.add_argument(
        "--json",
        type=Path,
        help="écrit le protocole et les résultats dans ce fichier JSON",
    )
    args = parser.parse_args(argv)

    started = time.perf_counter()
    report = run_championship(args.rounds, args.seed)
    elapsed = time.perf_counter() - started
    print(format_report(report))
    print(f"\nDurée : {elapsed:.1f} s")
    if args.json:
        args.json.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
