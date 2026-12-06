"""IA heuristique de niveau moyen : elle ne voit que sa main et la table."""
from __future__ import annotations

import random

from .engine import Card, Game


class ChkobbaAI:
    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def keep_cut(self, card: Card) -> bool:
        return self._keep_value(card) >= 2

    def choose(
        self, game: Game, player: int = 1
    ) -> tuple[Card, tuple[Card, ...]]:
        if not game.hands[player]:
            raise ValueError("main vide")
        moves: list[tuple[float, tuple[Card, tuple[Card, ...]]]] = []
        for card in game.hands[player]:
            options = game.legal_captures(card)
            if options:
                for capture in options:
                    moves.append(
                        (
                            self._capture_score(game, player, card, capture),
                            (card, capture),
                        )
                    )
            else:
                moves.append((self._discard_score(game, card), (card, ())))
        best = max(score for score, _ in moves)
        top = [move for score, move in moves if score >= best - 1e-9]
        return self.rng.choice(top)

    def _is_final_play(self, game: Game, player: int) -> bool:
        return (
            not game.deck
            and len(game.hands[player]) == 1
            and len(game.hands[1 - player]) == 0
        )

    def _keep_value(self, card: Card) -> float:
        """Valeur stratégique d'une carte : la donner à l'adversaire coûte cher."""
        value = 0.4
        if card.is_seven_of_diamonds:
            value += 30
        elif card.rank == 7:
            value += 8
        if card.suit == "♦":
            value += 2
        if card.rank == 6:
            value += 2
        return value

    def _capture_score(
        self,
        game: Game,
        player: int,
        card: Card,
        capture: tuple[Card, ...],
    ) -> float:
        remaining = [other for other in game.table if other not in capture]
        final = self._is_final_play(game, player)
        score = 2.0 + self._keep_value(card)
        score += sum(self._keep_value(taken) for taken in capture)
        if not remaining and not final:
            score += 8.0
        if final:
            score += 3.0
        return score + self.rng.random() * 0.05

    def _discard_score(self, game: Game, card: Card) -> float:
        return -self._keep_value(card) + self.rng.random() * 0.05
