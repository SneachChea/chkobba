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
PROTOCOLS = ("v1", "v2")

# shortcut: plafond d'indices par série v2, largement au-delà de tout benchmark
_V2_INDEX_SPAN = 1_000_000


def v2_seed(series: int, index: int) -> int:
    """Graine d'une paire (série, indice) : injective et sans lien avec les niveaux."""
    if not 0 <= index < _V2_INDEX_SPAN:
        raise ValueError("l'indice de paire dépasse la plage du protocole v2")
    return series * _V2_INDEX_SPAN + index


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


def _pairs(levels: Sequence[str]) -> list[tuple[str, str]]:
    return [
        (first, second)
        for index, first in enumerate(levels)
        for second in levels[index + 1 :]
    ]


def schedule_v2(
    levels: Sequence[str],
    rounds: int,
    start: int,
    seed: int,
) -> list[tuple[str, str, int]]:
    """Protocole v2 : chaque duel joue les indices start..start+rounds-1 de la série.

    Les graines ne dépendent que de (série, indice) : ajouter un niveau ou
    découper en tranches ne change aucune partie.
    """
    games: list[tuple[str, str, int]] = []
    for first, second in _pairs(levels):
        for index in range(start, start + rounds):
            game_seed = v2_seed(seed, index)
            games.append((first, second, game_seed))
            games.append((second, first, game_seed))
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
    protocol: str = "v1",
    start: int = 0,
) -> dict:
    """Joue le calendrier complet et retourne protocole, parties et cotes."""
    if rounds < 1:
        raise ValueError("le nombre d'allers-retours doit être au moins 1")
    if start < 0:
        raise ValueError("l'indice de départ doit être positif")
    if protocol not in PROTOCOLS:
        raise ValueError(f"protocole inconnu : {protocol}")
    if protocol == "v1" and start:
        raise ValueError("l'indice de départ n'existe qu'avec le protocole v2")
    levels = tuple(levels or DEFAULT_LEVELS)
    unknown = [level for level in levels if level.lower() not in LEVELS]
    if unknown:
        raise ValueError(f"niveaux inconnus : {', '.join(unknown)}")
    if protocol == "v1":
        games = [
            play_game(level0, level1, game_seed)
            for level0, level1, game_seed in schedule(levels, rounds, seed)
        ]
        results = [
            (game["levels"][0], game["levels"][1], game["winner"]) for game in games
        ]
        return {
            "protocol": {
                "version": 1,
                "levels": list(levels),
                "rounds": rounds,
                "seed": seed,
                "elo": {"center": START_RATING, "prior_sigma": PRIOR_SIGMA},
            },
            "games": games,
            "ratings": fit_elo(levels, results),
        }

    flat = schedule_v2(levels, rounds, start, seed)
    step = 2 * rounds
    duels = []
    for first, second in _pairs(levels):
        block, flat = flat[:step], flat[step:]
        games = [play_game(level0, level1, game_seed) for level0, level1, game_seed in block]
        duels.append(
            {
                "levels": [first, second],
                "series": seed,
                "start": start,
                "rounds": rounds,
                "games": games,
            }
        )
    results = [
        (game["levels"][0], game["levels"][1], game["winner"])
        for duel in duels
        for game in duel["games"]
    ]
    return {
        "protocol": {
            "version": 2,
            "levels": list(levels),
            "rounds": rounds,
            "seed": seed,
            "start": start,
            "elo": {"center": START_RATING, "prior_sigma": PRIOR_SIGMA},
        },
        "duels": duels,
        "ratings": fit_elo(levels, results),
    }


def format_report(report: dict) -> str:
    """Rapport lisible : classement Elo et bilan de chaque duel."""
    protocol = report["protocol"]
    if protocol.get("version", 1) == 2:
        return _format_v2_report(report)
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


def _format_v2_report(report: dict) -> str:
    """Rapport v2 : Elo résumé et bilan de chaque duel (stats détaillées en §1.3)."""
    protocol = report["protocol"]
    levels = tuple(protocol["levels"])
    ratings = report["ratings"]
    wins = dict.fromkeys(levels, 0)
    losses = dict.fromkeys(levels, 0)
    games_count = 0
    for duel in report["duels"]:
        for game in duel["games"]:
            winner = game["winner"]
            loser = (
                game["levels"][1] if winner == game["levels"][0] else game["levels"][0]
            )
            wins[winner] += 1
            losses[loser] += 1
            games_count += 1

    lines = [
        f"Benchmark Chkobba v2 — série {protocol['seed']}, "
        f"{protocol['rounds']} paires par duel à partir de l'indice "
        f"{protocol['start']} ({games_count} parties)",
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
    for duel in report["duels"]:
        first, second = duel["levels"]
        first_wins = sum(1 for game in duel["games"] if game["winner"] == first)
        lines.append(
            f"{first.capitalize()} — {second.capitalize()} : "
            f"{first_wins}–{len(duel['games']) - first_wins}"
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
        help=f"allers-retours par duel ; en v2, paires par duel (défaut : {DEFAULT_ROUNDS})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"graine (v1) ou numéro de série (v2) (défaut : {DEFAULT_SEED})",
    )
    parser.add_argument(
        "--protocol",
        choices=PROTOCOLS,
        default="v1",
        help="v1 : calendrier historique ; v2 : paires stables partagées (défaut : v1)",
    )
    parser.add_argument(
        "--levels",
        help="niveaux participants, séparés par des virgules (défaut : tous)",
    )
    parser.add_argument(
        "--start",
        type=int,
        default=0,
        help="indice de la première paire, protocole v2 uniquement (défaut : 0)",
    )
    parser.add_argument(
        "--json",
        type=Path,
        help="écrit le protocole et les résultats dans ce fichier JSON",
    )
    args = parser.parse_args(argv)
    levels = (
        [name.strip() for name in args.levels.split(",")] if args.levels else None
    )

    started = time.perf_counter()
    try:
        report = run_championship(
            args.rounds,
            args.seed,
            levels=levels,
            protocol=args.protocol,
            start=args.start,
        )
    except ValueError as error:
        parser.error(str(error))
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
