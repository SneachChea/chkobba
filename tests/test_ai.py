import unittest

from chkobba.ai import ChkobbaAI
from chkobba.engine import Card, Game


class AITests(unittest.TestCase):
    def test_ai_keeps_valuable_cut_cards(self):
        ai = ChkobbaAI()
        self.assertTrue(ai.keep_cut(Card(7, "♦")))
        self.assertTrue(ai.keep_cut(Card(6, "♥")))
        self.assertFalse(ai.keep_cut(Card(2, "♠")))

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


if __name__ == "__main__":
    unittest.main()
