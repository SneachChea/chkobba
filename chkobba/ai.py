"""IA de Chkobba à trois niveaux, sans accès aux cartes cachées."""
from __future__ import annotations

import copy
import math
import random

from .engine import RANKS, SUITS, Card, Game

ALL_CARDS = tuple(Card(rank, suit) for suit in SUITS for rank in RANKS)


def _sweeping_ranks(game: Game, table: list[Card]) -> set[int]:
    """Rangs capables de vider `table` en une seule prise légale."""
    whole = tuple(table)
    return {
        rank
        for rank in RANKS
        if any(
            capture == whole
            for capture in game.legal_captures(Card(rank, "♠"), table)
        )
    }


def _sweep_risk(
    game: Game,
    player: int,
    card: Card,
    capture: tuple[Card, ...],
    unseen: list[Card],
) -> float:
    """Probabilité que l'adversaire vide la table laissée et marque une chkobba."""
    opponent = 1 - player
    leftover = [other for other in game.table if other not in capture]
    if not capture:
        leftover.append(card)
    replies = len(game.hands[opponent])
    if not leftover or replies == 0:
        return 0.0
    # La dernière prise de la manche ne rapporte pas de chkobba.
    if not game.deck and len(game.hands[player]) == 1 and replies == 1:
        return 0.0
    ranks = _sweeping_ranks(game, leftover)
    if not ranks:
        return 0.0
    hidden = sum(1 for other in unseen if other.rank in ranks)
    if not hidden:
        return 0.0
    # Hypergéométrique : au moins une carte capable de vider la table.
    return 1.0 - math.comb(len(unseen) - hidden, replies) / math.comb(
        len(unseen), replies
    )


def _card_value(card: Card) -> float:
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


def _legal_moves(
    game: Game, player: int
) -> list[tuple[Card, tuple[Card, ...]]]:
    """Tous les coups légaux : chaque prise possible ou une défausse."""
    moves: list[tuple[Card, tuple[Card, ...]]] = []
    for card in game.hands[player]:
        captures = game.legal_captures(card)
        if captures:
            moves.extend((card, capture) for capture in captures)
        else:
            moves.append((card, ()))
    return moves


class ChkobbaAI:
    """Niveau moyen : note chaque coup avec la valeur des cartes visibles."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def keep_cut(self, card: Card) -> bool:
        """Garde les 7 et figures, pose les cartes plus basses."""
        return card.rank >= 7

    def choose(
        self, game: Game, player: int = 1
    ) -> tuple[Card, tuple[Card, ...]]:
        if not game.hands[player]:
            raise ValueError("main vide")
        moves: list[tuple[float, tuple[Card, tuple[Card, ...]]]] = []
        for card, capture in _legal_moves(game, player):
            if capture:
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

    def _capture_score(
        self,
        game: Game,
        player: int,
        card: Card,
        capture: tuple[Card, ...],
    ) -> float:
        remaining = [other for other in game.table if other not in capture]
        final = self._is_final_play(game, player)
        score = 2.0 + _card_value(card)
        score += sum(_card_value(taken) for taken in capture)
        if not remaining and not final:
            score += 8.0
        if final:
            score += 3.0
        return score + self.rng.random() * 0.05

    def _discard_score(self, game: Game, card: Card) -> float:
        return -_card_value(card) + self.rng.random() * 0.05


class EasyAI:
    """Niveau facile : prend souvent, mais ignore la valeur des cartes."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def keep_cut(self, card: Card) -> bool:
        return self.rng.random() < 0.5

    def choose(
        self, game: Game, player: int = 1
    ) -> tuple[Card, tuple[Card, ...]]:
        if not game.hands[player]:
            raise ValueError("main vide")
        moves = _legal_moves(game, player)
        captures = [move for move in moves if move[1]]
        if captures and self.rng.random() < 0.5:
            most = max(len(capture) for _, capture in captures)
            return self.rng.choice(
                [move for move in captures if len(move[1]) == most]
            )
        return self.rng.choice(moves)


def _simulation_game(
    game: Game,
    player: int,
    opponent_hand: list[Card],
    deck: list[Card],
) -> Game:
    """État de simulation construit uniquement à partir d'informations publiques."""
    sim = Game(seed=0)
    sim.scores = list(game.scores)
    sim.round_number = game.round_number
    sim.dealer = game.dealer
    sim.starter = game.starter
    sim.turn = game.turn
    sim.phase = game.phase
    sim.round_result = None
    sim.cut_card = None
    sim.table = list(game.table)
    sim.hands = [[], []]
    sim.hands[player] = list(game.hands[player])
    sim.hands[1 - player] = list(opponent_hand)
    sim.captured = [list(game.captured[0]), list(game.captured[1])]
    sim.chkobbas = list(game.chkobbas)
    sim.chkobba_cards = [
        list(game.chkobba_cards[0]),
        list(game.chkobba_cards[1]),
    ]
    sim.last_capture = game.last_capture
    sim.last_play = game.last_play
    sim.deal_index = game.deal_index
    sim.deck = list(deck)
    return sim


def _endgame_values(
    game: Game,
    player: int,
    opponent_hand: list[Card],
    moves: list[tuple[Card, tuple[Card, ...]]],
) -> dict[tuple[Card, tuple[Card, ...]], tuple[int, int]]:
    """Valeur exacte (issue, écart de manche) de chaque coup en fin de manche."""
    opponent = 1 - player

    def clone(state: Game) -> Game:
        """Copie seulement les listes que Game.play modifie."""
        result = copy.copy(state)
        result.hands = [list(hand) for hand in state.hands]
        result.table = list(state.table)
        result.captured = [list(cards) for cards in state.captured]
        result.chkobbas = list(state.chkobbas)
        result.chkobba_cards = [list(cards) for cards in state.chkobba_cards]
        result.scores = list(state.scores)
        return result

    def evaluate(state: Game) -> tuple[int, int]:
        result = state.round_result
        if result is not None:
            # Gagner la partie passe avant le plus gros écart de manche.
            outcome = int(result.winner == player) - int(result.winner == opponent)
            return outcome, result.points[player] - result.points[opponent]
        choose = max if state.turn == player else min
        return choose(
            score_after(state, move) for move in _legal_moves(state, state.turn)
        )

    def score_after(
        state: Game, move: tuple[Card, tuple[Card, ...]]
    ) -> tuple[int, int]:
        child = clone(state)
        child.play(child.turn, *move)
        return evaluate(child)

    root = _simulation_game(game, player, opponent_hand, [])
    return {move: score_after(root, move) for move in moves}


def _solve_endgame(
    game: Game,
    player: int,
    opponent_hand: list[Card],
    moves: list[tuple[Card, tuple[Card, ...]]],
) -> tuple[Card, tuple[Card, ...]]:
    """Minimax exact : la main adverse est entièrement déductible."""
    values = _endgame_values(game, player, opponent_hand, moves)
    return max(moves, key=values.__getitem__)


class HardAI:
    """Niveau difficile : simule la manche à partir des cartes non vues."""

    SIMULATIONS = 16

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def keep_cut(self, card: Card) -> bool:
        """Garde les 7 et figures, pose les cartes plus basses."""
        return card.rank >= 7

    def choose(
        self, game: Game, player: int = 1
    ) -> tuple[Card, tuple[Card, ...]]:
        if not game.hands[player]:
            raise ValueError("main vide")
        moves = _legal_moves(game, player)
        if len(moves) == 1:
            return moves[0]

        opponent = 1 - player
        opponent_count = len(game.hands[opponent])
        deck_count = len(game.deck)
        unseen = self._unseen_cards(game, player)
        if len(unseen) != opponent_count + deck_count:
            return ChkobbaAI(self.rng.randrange(2**32)).choose(game, player)
        if deck_count == 0:
            return _solve_endgame(game, player, unseen, moves)

        samples = []
        for _ in range(self.SIMULATIONS):
            hidden = list(unseen)
            self.rng.shuffle(hidden)
            samples.append(
                (
                    hidden[:opponent_count],
                    hidden[opponent_count:],
                    self.rng.randrange(2**32),
                )
            )

        totals = []
        for card, capture in moves:
            total = self._move_bonus(game, player, card, capture, unseen)
            for opponent_hand, deck, policy_seed in samples:
                sim = _simulation_game(game, player, opponent_hand, deck)
                sim.play(player, card, capture)
                policy = ChkobbaAI(seed=policy_seed)
                while sim.phase == "playing":
                    turn = sim.turn
                    next_card, next_capture = policy.choose(sim, turn)
                    sim.play(turn, next_card, next_capture)
                total += (
                    sim.round_result.points[player]
                    - sim.round_result.points[opponent]
                )
            totals.append(total)

        best = max(totals)
        top = [move for move, score in zip(moves, totals) if score == best]
        return self.rng.choice(top)

    @staticmethod
    def _unseen_cards(game: Game, player: int) -> list[Card]:
        visible = set(game.hands[player])
        visible.update(game.table)
        visible.update(game.captured[0])
        visible.update(game.captured[1])
        return [card for card in ALL_CARDS if card not in visible]

    def _move_bonus(
        self,
        game: Game,
        player: int,
        card: Card,
        capture: tuple[Card, ...],
        unseen: list[Card],
    ) -> float:
        """Terme additif propre à chaque niveau ; Difficile n'en ajoute aucun."""
        return 0.0


class ExtremeAI(HardAI):
    """Niveau extrême (banc d'essai) : candidat au-dessus de Difficile.

    Témoin de la §3.1 : les améliorations mesurées divergent à partir d'ici,
    sans jamais dupliquer la boucle de simulation de Difficile.
    """

    def _move_bonus(
        self,
        game: Game,
        player: int,
        card: Card,
        capture: tuple[Card, ...],
        unseen: list[Card],
    ) -> float:
        """§3.2 défense : pénalité du risque de chkobba laissée sur la table.

        Le risque hypergéométrique s'ajoute aux simulations : elles voient
        déjà la menace, mais avec un bruit d'échantillonnage que ce terme
        réduit. shortcut: la pénalité double-partiellement le danger échantillonné, un
        surpoids assumé sur le levier chkobba, à réviser sur la série 30.
        """
        return -_sweep_risk(game, player, card, capture, unseen)


LEVELS = {"facile": EasyAI, "moyen": ChkobbaAI, "difficile": HardAI}


class _BenchLevels(dict):
    """Banc d'essai : candidats non publiés, plus tout niveau de LEVELS.

    La repli sur LEVELS vit à la consultation, pas à la construction : les
    scripts témoin inscrivent leurs variantes dans LEVELS après l'import
    (scripts/witness_minimax.py) et restent ainsi jouables au championnat.
    LEVELS, lui, ne publie jamais les candidats.
    """

    def __contains__(self, key):
        return dict.__contains__(self, key) or key in LEVELS

    def __missing__(self, key):
        return LEVELS[key]


BENCH_LEVELS = _BenchLevels(extrême=ExtremeAI)


def make_ai(
    level: str = "moyen", seed: int | None = None
) -> ChkobbaAI | EasyAI | HardAI:
    try:
        return BENCH_LEVELS[level.lower()](seed=seed)
    except KeyError:
        raise ValueError(f"niveau inconnu : {level}") from None
