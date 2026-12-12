import copy
import math
import random
import unittest

from chkobba.ai import (
    ALL_CARDS,
    ChkobbaAI,
    EasyAI,
    ExtremeAI,
    HardAI,
    LEVELS,
    _legal_moves,
    _sweep_risk,
    _sweeping_ranks,
    make_ai,
)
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

    def copy(self):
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


def _multi_capture_state(seat: int, opponent_card: Card = Card(9, "♣")) -> Game:
    """Plusieurs prises légales, cartes cachées non déductibles.

    Le deck compte un multiple de 6 cartes : le moteur redistribue par blocs
    de 3 et une simulation jouée jusqu'au bout ne doit jamais piocher à vide.
    """
    own = [Card(8, "♠"), Card(2, "♥")]
    table = [Card(7, "♦"), Card(1, "♣"), Card(7, "♥"), Card(1, "♠")]
    taken = [Card(3, "♦"), Card(6, "♣"), Card(9, "♦")]
    game = Game(seed=1)
    game.table = list(table)
    game.hands = [[], []]
    game.hands[seat] = list(own)
    game.hands[1 - seat] = [opponent_card]
    game.captured = [list(taken), []]
    game.chkobbas = [0, 0]
    game.deck = [
        card
        for card in ALL_CARDS
        if card not in set(own + table + taken + [opponent_card])
    ]
    game.phase = "playing"
    game.turn = seat
    game.deal_index = 1
    game.last_capture = None
    return game


def _risk_state(own, table, captured, opponent, deck):
    """État minimal cohérent pour éprouver le risque de chkobba laissée."""
    game = Game(seed=1)
    game.table = list(table)
    game.hands = [list(opponent), list(own)]
    game.captured = [list(captured), []]
    game.chkobbas = [0, 0]
    game.deck = list(deck)
    game.phase = "playing"
    game.turn = 1
    game.deal_index = 1
    game.last_capture = None
    return game


def _public_state(seat, own, table, captured, opponent):
    """État jouable en simulation : mains égales, deck multiple de 6."""
    used = set(own + table + captured + opponent)
    deck = [card for card in ALL_CARDS if card not in used]
    game = Game(seed=1)
    game.table = list(table)
    game.hands = [[], []]
    game.hands[seat] = list(own)
    game.hands[1 - seat] = list(opponent)
    game.captured = [list(captured), []]
    game.chkobbas = [0, 0]
    game.deck = deck
    game.phase = "playing"
    game.turn = seat
    game.deal_index = 1
    game.last_capture = None
    return game


class AITests(unittest.TestCase):
    def test_ai_keeps_cut_cards_from_seven_up(self):
        for ai in (ChkobbaAI(), HardAI(), ExtremeAI()):
            for card in (
                Card(7, "♦"),
                Card(7, "♠"),
                Card(8, "♠"),
                Card(9, "♥"),
                Card(10, "♣"),
            ):
                self.assertTrue(ai.keep_cut(card), card)

    def test_ai_places_cut_cards_below_seven(self):
        for ai in (ChkobbaAI(), HardAI(), ExtremeAI()):
            for card in (
                Card(1, "♦"),
                Card(2, "♠"),
                Card(6, "♥"),
                Card(6, "♦"),
            ):
                self.assertFalse(ai.keep_cut(card), card)

    def test_all_levels_choose_a_cut(self):
        for ai in (ChkobbaAI(), HardAI(), ExtremeAI()):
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
        for ai in (HardAI(seed=0), ExtremeAI(seed=0)):
            self.assertEqual(
                ai.choose(game, 1),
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


class ExtremeAITests(unittest.TestCase):
    """§3.1 : Extrême démarrait identique à Difficile ; depuis §3.2, les
    traces figées témoignent de la divergence voulue, les invariances
    (cartes cachées, jeu inchangé) restent acquises."""

    def test_factory_builds_the_extreme_candidate(self):
        extreme = make_ai("extrême")
        self.assertIsInstance(extreme, ExtremeAI)
        self.assertIsInstance(make_ai("Extrême"), ExtremeAI)
        # Frontière de publication : le menu du jeu (LEVELS) ne change pas.
        self.assertEqual(set(LEVELS), {"facile", "moyen", "difficile"})
        with self.assertRaises(ValueError):
            make_ai("expert")

    def test_extreme_cut_matches_difficile(self):
        for card in ALL_CARDS:
            self.assertEqual(
                ExtremeAI().keep_cut(card), HardAI().keep_cut(card), card
            )

    def test_extreme_returns_the_only_legal_move(self):
        for seat, hand, other in (
            (1, Card(2, "♥"), Card(5, "♦")),
            (0, Card(2, "♥"), Card(5, "♦")),
        ):
            game = Game(seed=1)
            game.table = [Card(3, "♣")]
            game.hands = [[], []]
            game.hands[seat] = [hand]
            game.hands[1 - seat] = [other]
            game.captured = [[], []]
            game.chkobbas = [0, 0]
            game.deck = [Card(4, "♠")]
            game.phase = "playing"
            game.turn = seat
            game.deal_index = 1
            game.last_capture = None
            self.assertEqual(len(_legal_moves(game, seat)), 1)
            for ai in (HardAI(seed=0), ExtremeAI(seed=0)):
                self.assertEqual(ai.choose(game, seat), (Card(2, "♥"), ()))

    def test_extreme_replays_difficile_endgame_decisions(self):
        cases = [
            (_medium_endgame(13), 0, (Card(3, "♥"), ())),
            (_medium_endgame(9), 0, (Card(7, "♦"), ())),
        ]
        for game, player, expected in cases:
            for ai in (HardAI(seed=0), ExtremeAI(seed=0)):
                self.assertEqual(ai.choose(game, player), expected)

    def test_extreme_diverges_from_difficile_on_multiple_captures(self):
        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            for seat in (0, 1):
                game = _multi_capture_state(seat)
                # 8♠ : quatre sommes 7+1 ; 2♥ : la somme 1+1 — cinq coups légaux.
                self.assertEqual(len(_legal_moves(game, seat)), 5)
                # Témoin figé de Difficile (§3.1), les deux sièges.
                self.assertEqual(
                    HardAI(seed=7).choose(game, seat),
                    (Card(8, "♠"), (Card(7, "♦"), Card(1, "♠"))),
                )
            # Siège 0 : les marges simulées dominent, Extrême suit Difficile.
            self.assertEqual(
                ExtremeAI(seed=7).choose(_multi_capture_state(0), 0),
                (Card(8, "♠"), (Card(7, "♦"), Card(1, "♠"))),
            )
            # Siège 1 : le risque de chkobba laissée tranche. La prise à 2♥
            # laisse une table qu'aucune carte ne vide (7+7), les prises à
            # 8♠ laissent un 7+1 qu'un 8 inconnu peut balayer.
            self.assertEqual(
                ExtremeAI(seed=7).choose(_multi_capture_state(1), 1),
                (Card(2, "♥"), (Card(1, "♣"), Card(1, "♠"))),
            )
        finally:
            HardAI.SIMULATIONS = old

    def test_extreme_ignores_hidden_card_permutations(self):
        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            for seat in (0, 1):
                first = ExtremeAI(seed=7).choose(
                    _multi_capture_state(seat, Card(9, "♣")), seat
                )
                second = ExtremeAI(seed=7).choose(
                    _multi_capture_state(seat, Card(4, "♦")), seat
                )
                self.assertEqual(first, second)
        finally:
            HardAI.SIMULATIONS = old

    def test_extreme_does_not_read_hidden_cards(self):
        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            for seat in (0, 1):
                game = _multi_capture_state(seat)
                game.hands[1 - seat] = HiddenCards(game.hands[1 - seat])
                game.deck = HiddenCards(game.deck)
                card, capture = ExtremeAI(seed=7).choose(game, seat)
                self.assertIn((card, capture), _legal_moves(game, seat))
        finally:
            HardAI.SIMULATIONS = old
        # Chemin minimax : la main adverse entièrement déductible reste illisible.
        game = _medium_endgame(13)
        game.hands[1] = HiddenCards(game.hands[1])
        self.assertEqual(ExtremeAI(seed=0).choose(game, 0), (Card(3, "♥"), ()))

    def test_extreme_decision_leaves_the_game_unchanged(self):
        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            for game, seat in ((_multi_capture_state(1), 1), (_medium_endgame(13), 0)):
                before = {
                    key: copy.deepcopy(value)
                    for key, value in vars(game).items()
                    if key != "rng"
                }
                rng_state = game.rng.getstate()
                ExtremeAI(seed=7).choose(game, seat)
                after = {
                    key: copy.deepcopy(value)
                    for key, value in vars(game).items()
                    if key != "rng"
                }
                self.assertEqual(after, before)
                self.assertEqual(game.rng.getstate(), rng_state)
        finally:
            HardAI.SIMULATIONS = old


class ExtremeDefenceTests(unittest.TestCase):
    """§3.2, levier défense : le risque de chkobba laissée classe les coups."""

    OWN = [Card(3, "♠"), Card(9, "♦")]
    TABLE = [Card(5, "♥"), Card(3, "♣")]
    # Poser 3♠ capture 3♣ et laisse un 5 isolé sur la table.
    MOVE = (Card(3, "♠"), (Card(3, "♣"),))

    def test_sweeping_ranks_follow_engine_capture_rules(self):
        game = Game(seed=1)
        # Un 5 isolé ne tombe que sur l'égalité de valeur.
        self.assertEqual(_sweeping_ranks(game, [Card(5, "♥")]), {5})
        # Sans égalité, seule la somme 5+3 vide la table d'un seul coup.
        self.assertEqual(
            _sweeping_ranks(game, [Card(5, "♥"), Card(3, "♣")]), {8}
        )
        # L'égalité de valeur interdit la somme : un 5 ne prend jamais deux 5.
        self.assertEqual(
            _sweeping_ranks(game, [Card(5, "♥"), Card(5, "♠")]), {10}
        )
        self.assertEqual(_sweeping_ranks(game, []), set())

    def test_leaving_a_five_is_risky_only_if_fives_remain_unseen(self):
        opponent = [Card(2, "♣"), Card(3, "♥"), Card(8, "♥")]
        captured = [Card(8, "♠"), Card(9, "♣"), Card(2, "♦")]
        pool = [
            card
            for card in ALL_CARDS
            if card
            not in set(self.OWN + self.TABLE + captured + opponent)
        ]
        # Plusieurs 5 inconnus : la table laissée est un danger réel.
        risky = _risk_state(self.OWN, self.TABLE, captured, opponent, pool)
        unseen = HardAI._unseen_cards(risky, 1)
        hidden = sum(1 for card in unseen if card.rank == 5)
        self.assertGreater(hidden, 0)
        self.assertEqual(
            _sweep_risk(risky, 1, *self.MOVE, unseen),
            1 - math.comb(len(unseen) - hidden, 3) / math.comb(len(unseen), 3),
        )
        # Zéro 5 inconnu : les trois autres 5 sont visibles, la table est sûre.
        safe = _risk_state(
            self.OWN,
            self.TABLE,
            [Card(5, "♠"), Card(5, "♦"), Card(5, "♣")],
            opponent,
            pool,
        )
        self.assertEqual(_sweep_risk(safe, 1, *self.MOVE, HardAI._unseen_cards(safe, 1)), 0.0)

    def test_last_capture_earns_no_chkobba_but_penultimate_earns_one(self):
        captured = [Card(8, "♠"), Card(9, "♣"), Card(2, "♦")]
        # Un 5 reste inconnu, mais la réponse adverse épuise toutes les mains
        # et toutes les cartes : c'est la dernière prise, sans chkobba.
        final = _risk_state(
            [Card(3, "♠")], self.TABLE, captured, [Card(9, "♦")], []
        )
        unseen = HardAI._unseen_cards(final, 1)
        self.assertIn(Card(5, "♠"), unseen)
        self.assertEqual(_sweep_risk(final, 1, *self.MOVE, unseen), 0.0)
        # Même coup une carte plus tôt : la prise adverse rapporterait une chkobba.
        pen = _risk_state(
            [Card(3, "♠"), Card(2, "♥")],
            self.TABLE,
            captured,
            [Card(9, "♦"), Card(6, "♣")],
            [Card(7, "♥")],
        )
        unseen = HardAI._unseen_cards(pen, 1)
        hidden = sum(1 for card in unseen if card.rank == 5)
        self.assertGreater(hidden, 0)
        expected = 1 - math.comb(len(unseen) - hidden, 2) / math.comb(
            len(unseen), 2
        )
        self.assertEqual(_sweep_risk(pen, 1, *self.MOVE, unseen), expected)
        self.assertGreater(expected, 0.0)

    def test_extreme_ranks_moves_by_the_leftover_sweep_risk(self):
        # Deux défausses de valeur égale : Difficile les départage au
        # pile-ou-face (marges simulées égales, tie-break aléatoire) ;
        # Extrême suit le risque de chkobba laissée. Défausser 2♠ ne craint
        # que le 7♦ inconnu, tandis que la table laissée par 3♥ tombe sur
        # n'importe quel 8 — les quatre sont inconnus.
        own = [Card(2, "♠"), Card(3, "♥")]
        table = [Card(5, "♥")]
        captured = [
            Card(7, "♠"),
            Card(7, "♥"),
            Card(7, "♣"),
            Card(6, "♠"),
            Card(9, "♣"),
        ]
        opponent = [Card(9, "♦"), Card(6, "♣")]
        for seat, hard_pick in ((0, (Card(2, "♠"), ())), (1, (Card(3, "♥"), ()))):
            game = _public_state(seat, own, table, captured, opponent)
            self.assertEqual(HardAI(seed=7).choose(game, seat), hard_pick)
            self.assertEqual(
                ExtremeAI(seed=7).choose(game, seat), (Card(2, "♠"), ())
            )

    def test_sweep_risk_never_forbids_a_profitable_capture(self):
        # Capturer le 7♦ laisse un 4 isolé avec deux 4 inconnus : le risque
        # existe, mais la prise reste rentable — la pénalité classe, elle
        # n'interdit pas.
        own = [Card(7, "♣"), Card(2, "♦"), Card(2, "♥")]
        table = [Card(7, "♦"), Card(4, "♥")]
        captured = [
            Card(2, "♣"),
            Card(3, "♥"),
            Card(5, "♦"),
            Card(6, "♠"),
            Card(8, "♥"),
            Card(9, "♣"),
            Card(10, "♥"),
            Card(3, "♦"),
        ]
        opponent = [Card(10, "♠"), Card(9, "♥"), Card(8, "♠")]
        for seat in (0, 1):
            game = _public_state(seat, own, table, captured, opponent)
            move = (Card(7, "♣"), (Card(7, "♦"),))
            unseen = HardAI._unseen_cards(game, seat)
            self.assertGreater(_sweep_risk(game, seat, *move, unseen), 0.0)
            self.assertEqual(ExtremeAI(seed=7).choose(game, seat), move)


if __name__ == "__main__":
    unittest.main()
