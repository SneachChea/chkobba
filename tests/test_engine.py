import unittest
from collections import Counter

from chkobba.engine import SUITS, Card, Game


def rig(game, *, table, hand, other=(), deck=(), turn=0):
    game.phase = "playing"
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
        self.assertEqual(
            game.captured[0],
            [Card(8, "♠"), Card(7, "♦"), Card(1, "♣")],
        )

    def test_capture_is_mandatory_when_one_is_legal(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(7, "♦"), Card(1, "♣")],
            hand=[Card(8, "♠")],
            other=[Card(2, "♥")],
            deck=[Card(3, "♣")],
        )
        play = game.play(0, Card(8, "♠"))
        self.assertEqual(
            play.captured,
            (Card(7, "♦"), Card(1, "♣")),
        )

    def test_choice_required_between_two_legal_captures(self):
        game = Game(seed=1)
        rig(
            game,
            table=[Card(7, "♦"), Card(1, "♣"), Card(1, "♠")],
            hand=[Card(8, "♠")],
            other=[Card(2, "♥")],
            deck=[Card(3, "♣")],
        )
        with self.assertRaises(ValueError):
            game.play(0, Card(8, "♠"))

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
    def test_cut_waits_before_dealing(self):
        game = Game(seed=1)
        self.assertEqual(game.phase, "cut")
        self.assertIsInstance(game.cut_card, Card)
        self.assertEqual(game.table, [])
        self.assertEqual(game.hands, [[], []])
        self.assertEqual(len(game.deck), 39)
        with self.assertRaises(ValueError):
            game.play(game.starter, game.cut_card)

    def test_cut_card_goes_to_the_starter_or_the_table(self):
        for keep in (True, False):
            with self.subTest(keep=keep):
                game = Game(seed=1)
                self.assertEqual(game.phase, "cut")
                card = game.cut_card
                self.assertTrue(game.choose_cut(keep))
                self.assertEqual(card in game.hands[game.starter], keep)
                self.assertEqual(card in game.table, not keep)
                self.assertNotIn(card, game.hands[game.dealer])
                self.assertEqual(game.turn, game.starter)
                self.assertEqual(game.deal_index, 1)
                with self.assertRaises(ValueError):
                    game.choose_cut(keep)

    def test_triple_on_table_restarts_cut_without_changing_roles(self):
        game = Game(seed=1)
        self.assertEqual(game.phase, "cut")
        matching = [
            Card(game.cut_card.rank, suit) for suit in SUITS if suit != game.cut_card.suit
        ][:2]
        for card in matching:
            game.deck.remove(card)
        game.deck.extend(matching)
        self.assertFalse(game.choose_cut(False))
        self.assertEqual((game.round_number, game.dealer, game.starter), (1, 1, 0))
        self.assertEqual(game.phase, "cut")
        self.assertEqual(game.table, [])
        self.assertEqual(game.hands, [[], []])
        self.assertEqual(len(set(game.deck + [game.cut_card])), 40)

    def test_deck_has_40_unique_cards(self):
        game = Game(seed=1)
        game.choose_cut(True)
        all_cards = game.deck + game.table + game.hands[0] + game.hands[1]
        self.assertEqual(len(all_cards), 40)
        self.assertEqual(len(set(all_cards)), 40)

    def test_initial_deal_shape_and_no_triple(self):
        for seed in range(100):
            game = Game(seed=seed)
            while not game.choose_cut(False):
                pass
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


def captured_for(ranks_suits):
    return [Card(rank, suit) for rank, suit in ranks_suits]


class ScoringTests(unittest.TestCase):
    def test_final_points_and_chkobbas(self):
        game = Game(seed=1)
        game.captured = [
            captured_for(
                [(7, "♦"), (1, "♠"), (2, "♥"), (3, "♥"), (6, "♦")]
            ),
            captured_for([(7, "♥"), (7, "♣"), (6, "♠"), (6, "♣")]),
        ]
        game.chkobbas = [2, 0]
        result = game.finish_round()
        self.assertEqual(
            result.final_points,
            {"carta": 0, "dinari": 0, "barmila": 1, "saba": 0},
        )
        self.assertEqual(result.points, [5, 1])
        self.assertEqual(result.totals, [5, 1])
        self.assertFalse(result.game_over)
        self.assertEqual(game.phase, "round_over")
        self.assertIs(game.round_result, result)

    def test_tied_final_points_score_nobody(self):
        game = Game(seed=1)
        game.captured = [
            captured_for([(1, "♠"), (7, "♦")]),
            captured_for([(2, "♦"), (7, "♥")]),
        ]
        result = game.finish_round()
        self.assertIsNone(result.final_points["carta"])
        self.assertIsNone(result.final_points["dinari"])
        self.assertIsNone(result.final_points["barmila"])
        self.assertEqual(result.final_points["saba"], 0)

    def test_barmila_tiebreak_on_sixes(self):
        game = Game(seed=1)
        game.captured = [
            captured_for([(7, "♦"), (7, "♠"), (6, "♣")]),
            captured_for([(7, "♥"), (7, "♣"), (6, "♠"), (6, "♥")]),
        ]
        result = game.finish_round()
        self.assertEqual(result.final_points["barmila"], 1)

    def test_barmila_tie_on_sevens_and_sixes_scores_nobody(self):
        game = Game(seed=1)
        game.captured = [
            captured_for([(7, "♦"), (7, "♠"), (6, "♣")]),
            captured_for([(7, "♥"), (7, "♣"), (6, "♠")]),
        ]
        result = game.finish_round()
        self.assertIsNone(result.final_points["barmila"])

    def test_match_ends_at_21(self):
        game = Game(seed=1)
        game.scores = [20, 20]
        game.captured = [captured_for([(7, "♦")]), captured_for([])]
        game.chkobbas = [1, 0]
        result = game.finish_round()
        self.assertEqual(result.totals, [25, 20])
        self.assertTrue(result.game_over)
        self.assertEqual(result.winner, 0)
        self.assertEqual(game.phase, "game_over")

    def test_both_reach_21_but_tied_continue(self):
        game = Game(seed=1)
        game.scores = [20, 20]
        game.captured = [captured_for([(1, "♠")]), captured_for([(2, "♥")])]
        game.chkobbas = [1, 1]
        result = game.finish_round()
        self.assertEqual(result.totals, [21, 21])
        self.assertFalse(result.game_over)
        self.assertIsNone(result.winner)

    def test_new_round_keeps_scores(self):
        game = Game(seed=1)
        game.scores = [10, 5]
        game.new_round()
        self.assertEqual(game.scores, [10, 5])
        self.assertEqual((game.dealer, game.starter), (0, 1))


if __name__ == "__main__":
    unittest.main()
