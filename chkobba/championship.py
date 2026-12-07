"""Championnat reproductible des IA de Chkobba."""
from __future__ import annotations

import math
from collections.abc import Sequence

from .ai import make_ai
from .engine import Game

START_RATING = 1500.0
PRIOR_SIGMA = 400.0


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
