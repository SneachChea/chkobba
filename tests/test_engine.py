import unittest
from collections import Counter

from chkobba.engine import Card, Game


def rig(game, *, table, hand, other=(), deck=(), turn=0):
    game.table = list(table)
    game.hands = [list(hand), list(other)]
    game.deck = list(deck)
    game.turn = turn
    game.deal_index = 1


class CaptureTests(unittest.TestCase):
    def test_exact_value_has_priority(self):
        game = Game(seed=1)
        rig(game, table=[Card(8, "♥"), Card(7, "♣"), Card(1, "♦")], hand=[Card(8, "♠")])
        self.assertEqual(game.legal_captures(Card(8, "♠")), [(Card(8, "♥"),)])

    def test_each_copy_of_same_value_is_a_separate_capture(self):
        game = Game(seed=1)
        rig(game, table=[Card(8, "♥"), Card(8, "♦")], hand=[Card(8, "♠")])
        self.assertEqual(
            game.legal_captures(Card(8, "♠")),
            [(Card(8, "♥"),), (Card(8, "♦"),)],
        )

    def test_only_shortest_sum_is_legal(self):
        game = Game(seed=1)
        table = [Card(6, "♥"), Card(4, "♣"), Card(5, "♠"), Card(3, "♣"), Card(2, "♦")]
        self.assertEqual(
            game.legal_captures(Card(10, "♠"), table),
            [(Card(6, "♥"), Card(4, "♣"))],
        )

    def test_equal_shortest_sums_are_all_returned(self):
        game = Game(seed=1)
        table = [Card(6, "♥"), Card(3, "♣"), Card(5, "♠"), Card(4, "♦")]
        self.assertEqual(
            set(game.legal_captures(Card(9, "♠"), table)),
            {
                (Card(6, "♥"), Card(3, "♣")),
                (Card(5, "♠"), Card(4, "♦")),
            },
        )

    def test_no_capture_returns_empty(self):
        game = Game(seed=1)
        self.assertEqual(game.legal_captures(Card(8, "♠"), [Card(2, "♥")]), [])

    def test_played_card_is_not_in_capture(self):
        game = Game(seed=1)
        table = [Card(3, "♥"), Card(5, "♣")]
        for capture in game.legal_captures(Card(8, "♠"), table):
            self.assertNotIn(Card(8, "♠"), capture)


class PlayTests(unittest.TestCase):
    def test_chkobba_when_table_emptied(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(7, "♦"), Card(1, "♣")],
            hand=[Card(8, "♠")],
            other=[Card(2, "♥")],
            deck=[Card(3, "♣")],
        )
        play = game.play(0, Card(8, "♠"), (Card(7, "♦"), Card(1, "♣")))
        self.assertTrue(play.chkobba)
        self.assertEqual(game.chkobbas[0], 1)
        self.assertEqual(game.chkobba_cards[0], [Card(8, "♠")])

    def test_chkobba_requires_an_empty_table(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(7, "♦"), Card(1, "♣"), Card(2, "♥")],
            hand=[Card(8, "♠")],
            other=[Card(4, "♥")],
            deck=[Card(3, "♣")],
        )
        play = game.play(0, Card(8, "♠"), (Card(7, "♦"), Card(1, "♣")))
        self.assertFalse(play.chkobba)
        self.assertEqual(game.chkobbas[0], 0)

    def test_no_chkobba_on_final_play(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(7, "♦"), Card(1, "♣")],
            hand=[],
            other=[Card(8, "♠")],
            deck=[],
            turn=1,
        )
        play = game.play(1, Card(8, "♠"), (Card(7, "♦"), Card(1, "♣")))
        self.assertTrue(play.final)
        self.assertFalse(play.chkobba)
        self.assertEqual(game.chkobbas[1], 0)
        self.assertEqual(game.phase, "round_over")

    def test_leftovers_go_to_last_capturer(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(7, "♦"), Card(1, "♣")],
            hand=[],
            other=[Card(3, "♠")],
            deck=[],
            turn=1,
        )
        game.last_capture = 0
        play = game.play(1, Card(3, "♠"))
        self.assertEqual(play.leftovers_to, 0)
        self.assertEqual(
            set(game.captured[0]),
            {Card(7, "♦"), Card(1, "♣"), Card(3, "♠")},
        )
        self.assertEqual(game.table, [])
        self.assertEqual(game.phase, "round_over")

    def test_illegal_capture_rejected(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(2, "♥"), Card(3, "♥")],
            hand=[Card(5, "♠")],
            other=[Card(2, "♣")],
            deck=[Card(4, "♣")],
        )
        with self.assertRaises(ValueError):
            game.play(0, Card(5, "♠"), (Card(2, "♥"),))

    def test_out_of_turn_rejected(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(2, "♥")],
            hand=[Card(3, "♠")],
            other=[Card(4, "♣")],
            deck=[Card(5, "♦")],
        )
        with self.assertRaises(ValueError):
            game.play(1, Card(4, "♣"))

    def test_deal_continues_after_six_plays(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(1, "♥")],
            hand=[Card(8, "♠"), Card(6, "♠"), Card(4, "♠")],
            other=[Card(10, "♦"), Card(5, "♦"), Card(3, "♦")],
            deck=[
                Card(9, "♥"),
                Card(9, "♣"),
                Card(10, "♥"),
                Card(10, "♣"),
                Card(7, "♣"),
                Card(7, "♥"),
            ],
        )
        for index in range(6):
            player = index % 2
            game.play(player, game.hands[player][0])
        self.assertEqual(len(game.hands[0]), 3)
        self.assertEqual(len(game.hands[1]), 3)
        self.assertEqual(game.deal_index, 2)

    def test_is_last_deal(self):
        game = Game(seed=1)
        game.deal_index = 5
        self.assertFalse(game.is_last_deal)
        game.deal_index = 6
        self.assertTrue(game.is_last_deal)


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
