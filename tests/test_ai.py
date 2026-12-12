import random
import unittest

from chkobba.ai import ChkobbaAI, EasyAI, HardAI, _legal_moves, make_ai
from chkobba.engine import RANKS, SUITS, Card, Game


class HiddenCards(list):
    """Liste cachée : le comptage est permis, la lecture et la copie ne le sont pas."""

    def __iter__(self):
        raise AssertionError("cartes cachées lues")

    def __getitem__(self, index):
        raise AssertionError("cartes cachées lues")

    def __copy__(self):
        raise AssertionError("cartes cachées copiées")

    def __deepcopy__(self, memo):
        raise AssertionError("cartes cachées copiées")


def _medium_endgame(seed: int) -> Game:
    """Joue la manche avec l'IA moyenne jusqu'à la dernière donne."""
    game = Game(seed=seed)
    ai = ChkobbaAI(seed=seed)
    while game.phase == "cut":
        if not game.choose_cut(ai.keep_cut(game.cut_card)):
            continue
    while game.phase == "playing" and game.deck:
        player = game.turn
        card, capture = ai.choose(game, player)
        game.play(player, card, capture)
    return game


class AITests(unittest.TestCase):
    def test_ai_keeps_cut_cards_from_seven_up(self):
        for ai in (ChkobbaAI(), HardAI()):
            for card in (
                Card(7, "♦"),
                Card(7, "♠"),
                Card(8, "♠"),
                Card(9, "♥"),
                Card(10, "♣"),
            ):
                self.assertTrue(ai.keep_cut(card), card)

    def test_ai_places_cut_cards_below_seven(self):
        for ai in (ChkobbaAI(), HardAI()):
            for card in (
                Card(1, "♦"),
                Card(2, "♠"),
                Card(6, "♥"),
                Card(6, "♦"),
            ):
                self.assertFalse(ai.keep_cut(card), card)

    def test_all_levels_choose_a_cut(self):
        for ai in (ChkobbaAI(), HardAI()):
            self.assertTrue(ai.keep_cut(Card(7, "♦")))
            self.assertFalse(ai.keep_cut(Card(2, "♠")))
        easy = EasyAI(seed=0)
        decisions = {easy.keep_cut(Card(2, "♠")) for _ in range(20)}
        self.assertEqual(decisions, {True, False})

    def test_ai_prefers_seven_of_diamonds_among_equal_sums(self):
        game = Game(seed=1)
        game.table = [Card(7, "♦"), Card(1, "♣"), Card(7, "♥"), Card(1, "♠")]
        game.hands = [[], [Card(8, "♠")]]
        game.captured = [[], []]
        game.chkobbas = [0, 0]
        game.deck = [Card(4, "♣")]
        game.turn = 1
        card, capture = ChkobbaAI(seed=1).choose(game, 1)
        self.assertEqual(card, Card(8, "♠"))
        self.assertIn(Card(7, "♦"), capture)
        self.assertEqual(len(capture), 2)

    def test_ai_takes_chkobba(self):
        game = Game(seed=3)
        game.table = [Card(7, "♦"), Card(1, "♣")]
        game.hands = [[Card(2, "♥")], [Card(8, "♠")]]
        game.captured = [[], []]
        game.chkobbas = [0, 0]
        game.deck = [Card(4, "♣")]
        game.turn = 1
        game.phase = "playing"
        card, capture = ChkobbaAI(seed=3).choose(game, 1)
        self.assertTrue(capture)
        game.play(1, card, capture)
        self.assertEqual(game.chkobbas[1], 1)

    def test_ai_discards_low_card_before_seven_of_diamonds(self):
        game = Game(seed=4)
        game.table = [Card(3, "♥")]
        game.hands = [[Card(4, "♣")], [Card(7, "♦"), Card(2, "♠")]]
        game.captured = [[], []]
        game.chkobbas = [0, 0]
        game.deck = [Card(5, "♦")]
        game.turn = 1
        card, capture = ChkobbaAI(seed=4).choose(game, 1)
        self.assertEqual(capture, ())
        self.assertEqual(card, Card(2, "♠"))

    def test_ai_move_is_legal_and_plays(self):
        game = Game(seed=2)
        ai = ChkobbaAI(seed=2)
        while not game.choose_cut(ai.keep_cut(game.cut_card)):
            pass
        for _ in range(12):
            if game.phase != "playing":
                break
            player = game.turn
            card, capture = ai.choose(game, player)
            game.play(player, card, capture)
        self.assertIsNotNone(game.last_play)

    def test_ai_ignores_opponent_hand_contents(self):
        def state(opponent_card):
            game = Game(seed=1)
            game.table = [Card(7, "♦"), Card(1, "♣")]
            game.hands = [[opponent_card], [Card(8, "♠"), Card(3, "♥")]]
            game.deck = [Card(2, "♣")]
            game.captured = [[], []]
            game.chkobbas = [0, 0]
            game.turn = 1
            game.last_capture = None
            return game

        first = ChkobbaAI(seed=5).choose(state(Card(5, "♠")), 1)
        second = ChkobbaAI(seed=5).choose(state(Card(10, "♣")), 1)
        self.assertEqual(first, second)

    def test_factory_returns_expected_levels(self):
        self.assertIsInstance(make_ai("facile"), EasyAI)
        self.assertIsInstance(make_ai("moyen"), ChkobbaAI)
        self.assertIsInstance(make_ai("difficile"), HardAI)
        with self.assertRaises(ValueError):
            make_ai("expert")

    def test_easy_ai_plays_legal_moves(self):
        for seed in range(10):
            game = Game(seed=seed)
            ai = EasyAI(seed=seed)
            while not game.choose_cut(ai.keep_cut(game.cut_card)):
                pass
            while game.phase == "playing":
                player = game.turn
                card, capture = ai.choose(game, player)
                options = game.legal_captures(card)
                if options:
                    self.assertIn(capture, options)
                else:
                    self.assertEqual(capture, ())
                game.play(player, card, capture)

    def test_hard_ai_ignores_hidden_cards(self):
        full = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        own = full[0:2]
        table = full[2:5]
        captured = [full[5:13], full[13:21]]
        hidden = full[21:23]
        deck_a = full[22:]
        deck_b = [full[21]] + full[23:]

        def state(opponent_card, deck):
            game = Game(seed=1)
            game.hands = [[opponent_card], list(own)]
            game.table = list(table)
            game.captured = [list(captured[0]), list(captured[1])]
            game.deck = list(deck)
            game.chkobbas = [0, 0]
            game.phase = "playing"
            game.turn = 1
            game.deal_index = 1
            return game

        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            first = HardAI(seed=7).choose(state(hidden[0], deck_a), 1)
            second = HardAI(seed=7).choose(state(hidden[1], deck_b), 1)
        finally:
            HardAI.SIMULATIONS = old
        self.assertEqual(first, second)

    def test_hard_ai_solves_endgame_instead_of_sampling(self):
        game = _medium_endgame(13)
        self.assertEqual(game.deck, [])
        game.hands[1] = HiddenCards(game.hands[1])
        # Fin de manche entièrement déductible : le minimax préfère poser 3♥.
        self.assertEqual(HardAI(seed=0).choose(game, 0), (Card(3, "♥"), ()))

    def test_hard_ai_minimizes_opponent_replies(self):
        game = _medium_endgame(9)
        self.assertEqual(game.deck, [])
        self.assertEqual(HardAI(seed=0).choose(game, 0), (Card(7, "♦"), ()))

    def test_hard_ai_prefers_game_win_at_21(self):
        game = Game(seed=203)
        rng = random.Random(203)
        medium = ChkobbaAI(seed=203)
        for round_index in range(2):
            if round_index:
                game.new_round()
            while not game.choose_cut(medium.keep_cut(game.cut_card)):
                pass
            while game.phase == "playing" and (round_index == 0 or game.deck):
                player = game.turn
                game.play(player, *rng.choice(_legal_moves(game, player)))

        self.assertEqual(game.turn, 1)
        self.assertEqual(game.deal_index, 6)
        self.assertEqual(game.deck, [])
        game.scores = [0, 20]
        self.assertEqual(
            HardAI(seed=0).choose(game, 1),
            (Card(10, "♠"), (Card(9, "♦"), Card(1, "♠"))),
        )

    def test_hard_ai_does_not_read_hidden_cards(self):
        full = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        own = full[0:2]
        table = full[2:5]
        captured = [full[5:13], full[13:21]]
        opponent = full[21]
        deck = full[22:]

        game = Game(seed=1)
        game.hands = [HiddenCards([opponent]), list(own)]
        game.table = list(table)
        game.captured = [list(captured[0]), list(captured[1])]
        game.deck = HiddenCards(deck)
        game.chkobbas = [0, 0]
        game.phase = "playing"
        game.turn = 1
        game.deal_index = 1

        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            card, _capture = HardAI(seed=7).choose(game, 1)
        finally:
            HardAI.SIMULATIONS = old
        self.assertIn(card, own)

    def test_hard_ai_plays_legal_moves(self):
        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            game = Game(seed=11)
            ai = HardAI(seed=11)
            while not game.choose_cut(ai.keep_cut(game.cut_card)):
                pass
            for _ in range(6):
                if game.phase != "playing":
                    break
                player = game.turn
                card, capture = ai.choose(game, player)
                options = game.legal_captures(card)
                if options:
                    self.assertIn(capture, options)
                else:
                    self.assertEqual(capture, ())
                game.play(player, card, capture)
        finally:
            HardAI.SIMULATIONS = old
        self.assertIn(game.phase, {"playing", "round_over", "game_over"})


if __name__ == "__main__":
    unittest.main()
