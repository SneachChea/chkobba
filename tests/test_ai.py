import copy
import random
import unittest

from chkobba.ai import (
    ALL_CARDS,
    ChkobbaAI,
    EasyAI,
    ExtremeAI,
    HardAI,
    LEVELS,
    _category_chances,
    _legal_moves,
    _ObjectiveAI,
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


def _category_state(captured_self=(), captured_opp=(), own=(), table=()):
    """État minimal pour estimer les catégories du point de vue du siège 1."""
    used = set(captured_self) | set(captured_opp) | set(own) | set(table)
    game = Game(seed=1)
    game.table = list(table)
    game.hands = [[], list(own)]
    game.captured = [list(captured_opp), list(captured_self)]
    game.chkobbas = [0, 0]
    game.deck = [card for card in ALL_CARDS if card not in used]
    game.phase = "playing"
    game.turn = 1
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

    def test_extreme_matches_difficile_on_multiple_captures(self):
        old = HardAI.SIMULATIONS
        HardAI.SIMULATIONS = 4
        try:
            for seat in (0, 1):
                game = _multi_capture_state(seat)
                # 8♠ : quatre sommes 7+1 ; 2♥ : la somme 1+1 — cinq coups légaux.
                self.assertEqual(len(_legal_moves(game, seat)), 5)
                # Témoin figé de Difficile (§3.1), les deux sièges.
                expected = (Card(8, "♠"), (Card(7, "♦"), Card(1, "♠")))
                self.assertEqual(HardAI(seed=7).choose(game, seat), expected)
                # §3.2 objectifs : la politique de rollout ramène ici
                # Extrême sur la prise de Difficile, aux deux sièges.
                self.assertEqual(
                    ExtremeAI(seed=7).choose(_multi_capture_state(seat), seat),
                    expected,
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


class ExtremeObjectiveTests(unittest.TestCase):
    """§3.2, levier objectifs : chances de gagner chaque catégorie."""

    def test_six_acquired_diamonds_win_dinari(self):
        game = _category_state(
            captured_self=[Card(rank, "♦") for rank in range(1, 7)]
        )
        chances = _category_chances(game, 1)
        self.assertEqual(chances["dinari"], 1.0)

    def test_twenty_one_acquired_cards_win_carta(self):
        game = _category_state(captured_self=ALL_CARDS[:21])
        chances = _category_chances(game, 1)
        self.assertEqual(chances["carta"], 1.0)

    def test_three_acquired_sevens_win_barmila(self):
        game = _category_state(
            captured_self=[Card(7, "♠"), Card(7, "♥"), Card(7, "♣")]
        )
        chances = _category_chances(game, 1)
        self.assertEqual(chances["barmila"], 1.0)

    def test_two_sevens_each_leave_barmila_to_the_sixes(self):
        sevens = [Card(7, "♠"), Card(7, "♥"), Card(7, "♣"), Card(7, "♦")]
        sixes = [Card(6, "♠"), Card(6, "♥"), Card(6, "♣"), Card(6, "♦")]
        lead = _category_state(
            captured_self=sevens[:2] + sixes[:3],
            captured_opp=sevens[2:] + sixes[3:],
        )
        behind = _category_state(
            captured_self=sevens[:2] + sixes[3:],
            captured_opp=sevens[2:] + sixes[:3],
        )
        tied = _category_state(
            captured_self=sevens[:2] + sixes[:2],
            captured_opp=sevens[2:] + sixes[2:],
        )
        self.assertEqual(_category_chances(lead, 1)["barmila"], 1.0)
        self.assertEqual(_category_chances(behind, 1)["barmila"], 0.0)
        # Égalité de sixes : aucun point, la catégorie n'est pas gagnée.
        self.assertEqual(_category_chances(tied, 1)["barmila"], 0.0)

    def test_seven_of_diamonds_accumulates_dinari_barmila_and_saba(self):
        with_diamond = _category_state(captured_self=[Card(7, "♦")])
        with_spade = _category_state(captured_self=[Card(7, "♠")])
        diamond = _category_chances(with_diamond, 1)
        spade = _category_chances(with_spade, 1)
        self.assertEqual(diamond["saba"], 1.0)
        self.assertEqual(spade["saba"], 0.5)
        # Le 7♦ compte aussi comme carreau ; le 7♠ non.
        self.assertGreater(diamond["dinari"], spade["dinari"])
        # Les deux restent des sept : même effet sur barmila.
        self.assertEqual(diamond["barmila"], spade["barmila"])

    def test_tied_dinari_with_no_hidden_diamond_scores_nothing(self):
        game = _category_state(
            captured_self=[Card(rank, "♦") for rank in range(1, 6)],
            captured_opp=[Card(rank, "♦") for rank in range(6, 11)],
        )
        self.assertEqual(_category_chances(game, 1)["dinari"], 0.0)

    def test_category_chances_do_not_read_hidden_cards(self):
        game = _category_state(captured_self=[Card(7, "♦")])
        game.hands[0] = HiddenCards([Card(2, "♣")])
        game.deck = HiddenCards(game.deck)
        self.assertEqual(_category_chances(game, 1)["saba"], 1.0)

    def test_extreme_rollouts_use_objectives_only_for_itself(self):
        for seat in (0, 1):
            policies = ExtremeAI(seed=7)._rollout_policies(seat, 123)
            self.assertIsInstance(policies[seat], _ObjectiveAI)
            # L'adversaire reste le modèle ChkobbaAI, jamais le solveur.
            self.assertIs(type(policies[1 - seat]), ChkobbaAI)
        hard = HardAI(seed=7)._rollout_policies(1, 123)
        self.assertIs(hard[0], hard[1])
        self.assertIs(type(hard[0]), ChkobbaAI)


if __name__ == "__main__":
    unittest.main()
