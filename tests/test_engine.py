import unittest
from collections import Counter

from chkobba.engine import Card, Game


class DealTests(unittest.TestCase):
    def test_deck_has_40_unique_cards(self):
        game = Game(seed=1)
        all_cards = game.deck + game.table + game.hands[0] + game.hands[1]
        self.assertEqual(len(all_cards), 40)
        self.assertEqual(len(set(all_cards)), 40)

    def test_initial_deal_shape_and_no_triple(self):
        for seed in range(100):
            game = Game(seed=seed)
            self.assertEqual(len(game.table), 4)
            self.assertEqual(len(game.hands[0]), 3)
            self.assertEqual(len(game.hands[1]), 3)
            self.assertEqual(len(game.deck), 30)
            self.assertLess(max(Counter(c.rank for c in game.table).values()), 3)

    def test_round_roles_alternate(self):
        game = Game(seed=1)
        self.assertEqual((game.dealer, game.starter, game.turn), (1, 0, 0))
        game.new_round()
        self.assertEqual((game.dealer, game.starter, game.turn), (0, 1, 1))

    def test_card_labels_and_values(self):
        self.assertEqual(Card(1, "♠").label, "A♠")
        self.assertEqual(Card(8, "♥").label, "D♥")
        self.assertEqual(Card(9, "♦").label, "V♦")
        self.assertEqual(Card(10, "♣").label, "R♣")
        self.assertEqual(Card(7, "♦").value, 7)
        self.assertTrue(Card(7, "♦").is_seven_of_diamonds)
        self.assertFalse(Card(7, "♥").is_seven_of_diamonds)


if __name__ == "__main__":
    unittest.main()
