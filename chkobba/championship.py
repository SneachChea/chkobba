"""Championnat reproductible des IA de Chkobba."""
from __future__ import annotations

from collections.abc import Sequence

from .ai import make_ai
from .engine import Game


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
