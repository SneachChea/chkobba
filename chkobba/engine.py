"""Moteur de Chkobba à deux joueurs, sans dépendance à l'interface."""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass

RANKS = tuple(range(1, 11))
SUITS = ("♠", "♥", "♦", "♣")
RANK_LABELS = {1: "A", 8: "D", 9: "V", 10: "R"}
TARGET_SCORE = 21
DEALS_PER_ROUND = 6
HAND_SIZE = 3
TABLE_SIZE = 4


@dataclass(frozen=True, order=True)
class Card:
    rank: int
    suit: str

    @property
    def value(self) -> int:
        return self.rank

    @property
    def label(self) -> str:
        return f"{RANK_LABELS.get(self.rank, self.rank)}{self.suit}"

    @property
    def is_seven_of_diamonds(self) -> bool:
        return self.rank == 7 and self.suit == "♦"

    def __str__(self) -> str:
        return self.label


@dataclass
class Play:
    player: int
    card: Card
    captured: tuple[Card, ...]
    chkobba: bool
    final: bool
    leftovers_to: int | None


@dataclass
class RoundResult:
    final_points: dict[str, int | None]
    chkobba_counts: list[int]
    points: list[int]
    totals: list[int]
    game_over: bool
    winner: int | None


class Game:
    """Partie à deux joueurs : joueur 0 = humain, joueur 1 = IA."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.scores = [0, 0]
        self.round_number = 0
        self.dealer = 0
        self.new_round()

    def new_round(self) -> None:
        self.round_number += 1
        self.dealer = 1 - self.dealer
        self.starter = 1 - self.dealer
        self.turn = self.starter
        self.table: list[Card] = []
        self.hands: list[list[Card]] = [[], []]
        self.captured: list[list[Card]] = [[], []]
        self.chkobbas = [0, 0]
        self.chkobba_cards: list[list[Card]] = [[], []]
        self.last_capture: int | None = None
        self.last_play = None
        self.round_result = None
        self.phase = "cut"
        self.deal_index = 0
        self._shuffle_for_cut()

    def _shuffle_for_cut(self) -> None:
        self.deck = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        self.rng.shuffle(self.deck)
        self.cut_card: Card | None = self.deck.pop()

    def choose_cut(self, keep: bool) -> bool:
        """Distribue la première donne ; False si le même joueur doit recouper."""
        card = self.cut_card
        if self.phase != "cut" or card is None:
            raise ValueError("aucune coupe en attente")

        deck = self.deck.copy()

        def draw(count: int) -> list[Card]:
            return [deck.pop() for _ in range(count)]

        if keep:
            starter_hand = [card, *draw(HAND_SIZE - 1)]
            dealer_hand = draw(HAND_SIZE)
            table = draw(TABLE_SIZE)
        else:
            table = [card, *draw(TABLE_SIZE - 1)]
            starter_hand = draw(HAND_SIZE)
            dealer_hand = draw(HAND_SIZE)

        if max(Counter(card.rank for card in table).values()) >= 3:
            self._shuffle_for_cut()
            return False

        self.table = table
        self.hands[self.starter] = starter_hand
        self.hands[self.dealer] = dealer_hand
        self.deck = deck
        self.cut_card = None
        self.deal_index = 1
        self.phase = "playing"
        return True

    def legal_captures(
        self, card: Card, table: list[Card] | None = None
    ) -> list[tuple[Card, ...]]:
        """Prises autorisées : priorité à la valeur égale, puis plus courte somme."""
        cards = self.table if table is None else list(table)
        same_value = [other for other in cards if other.rank == card.rank]
        if same_value:
            return [(other,) for other in same_value]

        best_size: int | None = None
        captures: list[tuple[Card, ...]] = []

        def search(start: int, remaining: int, chosen: list[Card]) -> None:
            nonlocal best_size, captures
            if remaining == 0:
                if best_size is None or len(chosen) < best_size:
                    best_size = len(chosen)
                    captures = [tuple(chosen)]
                elif len(chosen) == best_size:
                    captures.append(tuple(chosen))
                return
            if best_size is not None and len(chosen) >= best_size:
                return
            for index in range(start, len(cards)):
                value = cards[index].rank
                if value <= remaining:
                    chosen.append(cards[index])
                    search(index + 1, remaining - value, chosen)
                    chosen.pop()

        search(0, card.rank, [])
        return captures

    @property
    def is_last_deal(self) -> bool:
        return self.deal_index == DEALS_PER_ROUND

    def play(
        self, player: int, card: Card, capture: tuple[Card, ...] = ()
    ) -> Play:
        if self.phase != "playing":
            raise ValueError("la manche n'est pas en cours")
        if player != self.turn:
            raise ValueError("ce n'est pas le tour de ce joueur")
        if card not in self.hands[player]:
            raise ValueError("carte absente de la main")

        options = self.legal_captures(card)
        chosen = tuple(capture)
        if options:
            if not chosen:
                if len(options) > 1:
                    raise ValueError("plusieurs prises possibles, choix requis")
                chosen = options[0]
            elif chosen not in options:
                raise ValueError("prise illégale")
        elif chosen:
            raise ValueError("prise illégale")

        self.hands[player].remove(card)
        for taken in chosen:
            self.table.remove(taken)
        if chosen:
            self.captured[player].append(card)
            self.captured[player].extend(chosen)
            self.last_capture = player
        else:
            self.table.append(card)

        final = not self.deck and not self.hands[0] and not self.hands[1]
        chkobba = bool(chosen) and not self.table and not final
        if chkobba:
            self.chkobbas[player] += 1
            self.chkobba_cards[player].append(card)

        leftovers_to = None
        if final:
            if self.table and self.last_capture is not None:
                leftovers_to = self.last_capture
                self.captured[leftovers_to].extend(self.table)
            self.table.clear()
            self.finish_round()
        else:
            if not self.hands[0] and not self.hands[1] and self.deck:
                self.deal_index += 1
                self._deal_hands()
            self.turn = 1 - player

        play = Play(player, card, chosen, chkobba, final, leftovers_to)
        self.last_play = play
        return play

    def _deal_hands(self) -> None:
        for player in (0, 1):
            self.hands[player].extend(self.deck.pop() for _ in range(HAND_SIZE))

    def finish_round(self) -> RoundResult:
        def stats(player: int) -> tuple[int, int, int, int]:
            cards = self.captured[player]
            return (
                len(cards),
                sum(1 for card in cards if card.suit == "♦"),
                sum(1 for card in cards if card.rank == 7),
                sum(1 for card in cards if card.rank == 6),
            )

        def leader(values: list[int]) -> int | None:
            if values[0] == values[1]:
                return None
            return 0 if values[0] > values[1] else 1

        stats_by_player = [stats(0), stats(1)]
        cards = [value[0] for value in stats_by_player]
        diamonds = [value[1] for value in stats_by_player]
        sevens = [value[2] for value in stats_by_player]
        sixes = [value[3] for value in stats_by_player]

        final_points: dict[str, int | None] = {
            "carta": leader(cards),
            "dinari": leader(diamonds),
            "barmila": leader(sevens),
        }
        if sevens[0] == sevens[1]:
            final_points["barmila"] = leader(sixes)

        saba = None
        for player in (0, 1):
            if any(card.is_seven_of_diamonds for card in self.captured[player]):
                saba = player
                break
        final_points["saba"] = saba

        points = [self.chkobbas[0], self.chkobbas[1]]
        for winner in final_points.values():
            if winner is not None:
                points[winner] += 1
        totals = [self.scores[0] + points[0], self.scores[1] + points[1]]
        self.scores = totals

        above = [player for player in (0, 1) if totals[player] >= TARGET_SCORE]
        game_over = False
        winner = None
        if len(above) == 1:
            game_over = True
            winner = above[0]
        elif len(above) == 2 and totals[0] != totals[1]:
            game_over = True
            winner = 0 if totals[0] > totals[1] else 1

        self.phase = "game_over" if game_over else "round_over"
        result = RoundResult(
            final_points=final_points,
            chkobba_counts=list(self.chkobbas),
            points=points,
            totals=totals,
            game_over=game_over,
            winner=winner,
        )
        self.round_result = result
        return result
