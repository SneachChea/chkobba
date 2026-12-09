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
    # Trois flux distincts : le mélange, puis chaque siège.
    ais = [
        make_ai(level0, seed=seed + 1_000_003),
        make_ai(level1, seed=seed + 2_000_006),
    ]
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
    block = len(pairs) * rounds
    for pair_index, (a, b) in enumerate(pairs):
        for index in range(rounds):
            game_seed = seed * block + pair_index * rounds + index
            games.append((a, b, game_seed))
            games.append((b, a, game_seed))
    return games


def _solve(matrix: Sequence[Sequence[float]], vector: Sequence[float]) -> list[float]:
    """Résout un petit système linéaire par élimination de Gauss."""
    size = len(vector)
    rows = [list(row) + [vector[index]] for index, row in enumerate(matrix)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(rows[row][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        value = rows[column][column]
        for row in range(column + 1, size):
            factor = rows[row][column] / value
            if factor:
                for index in range(column, size + 1):
                    rows[row][index] -= factor * rows[column][index]
    solution = [0.0] * size
    for row in range(size - 1, -1, -1):
        solution[row] = (
            rows[row][size]
            - sum(rows[row][col] * solution[col] for col in range(row + 1, size))
        ) / rows[row][row]
    return solution


def fit_elo(
    levels: Sequence[str],
    results: Sequence[tuple[str, str, str]],
    center: float = START_RATING,
    prior_sigma: float = PRIOR_SIGMA,
) -> dict[str, float]:
    """Cotes Elo par maximum a posteriori, indépendantes de l'ordre des parties."""
    levels = tuple(levels)
    if not levels:
        return {}
    index = {level: position for position, level in enumerate(levels)}
    size = len(levels)
    scale = 400.0
    coefficient = math.log(10) / scale
    values = [center] * size

    for _ in range(100):
        gradient = [-(value - center) / prior_sigma**2 for value in values]
        hessian = [[0.0] * size for _ in range(size)]
        for position in range(size):
            hessian[position][position] = -1.0 / prior_sigma**2
        for seat0, seat1, winner in results:
            first, second = index[seat0], index[seat1]
            p = 1.0 / (1.0 + 10 ** ((values[second] - values[first]) / scale))
            outcome = (1.0 if winner == seat0 else 0.0) - p
            gradient[first] += coefficient * outcome
            gradient[second] -= coefficient * outcome
            weight = coefficient**2 * p * (1.0 - p)
            hessian[first][first] -= weight
            hessian[second][second] -= weight
            hessian[first][second] += weight
            hessian[second][first] += weight

        step = _solve(hessian, [-value for value in gradient])
        values = [value + delta for value, delta in zip(values, step)]
        if max(abs(delta) for delta in step) < 1e-6:
            break
    else:
        raise RuntimeError("l'ajustement Elo n'a pas convergé")

    return {level: values[index[level]] for level in levels}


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
