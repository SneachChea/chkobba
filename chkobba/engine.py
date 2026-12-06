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


class Game:
    """Partie à deux joueurs : joueur 0 = humain, joueur 1 = IA."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.scores = [0, 0]
        self.round_number = 0
        self.dealer = 0
        self.starter = 0
        self.turn = 0
        self.phase = "playing"
        self.round_result = None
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
        self.phase = "playing"
        self.deal_index = 1

        deck = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        while True:
            self.rng.shuffle(deck)
            table = deck[:TABLE_SIZE]
            if max(Counter(card.rank for card in table).values()) < 3:
                break
        self.table = table
        rest = deck[TABLE_SIZE:]
        self.hands = [rest[:HAND_SIZE], rest[HAND_SIZE:2 * HAND_SIZE]]
        self.deck = rest[2 * HAND_SIZE:]
