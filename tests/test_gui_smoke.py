import os
import unittest

from chkobba.engine import SUITS, Card, Game


@unittest.skipUnless(os.environ.get("DISPLAY"), "pas de display")
class GuiSmokeTests(unittest.TestCase):
    def test_window_builds_and_closes(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        gui.update()
        self.assertEqual(gui.game.phase, "cut")
        gui.destroy()

    def test_human_cut_shows_both_choices_and_deals_after_click(self):
        from tkinter import Button

        from chkobba.gui import CardView, ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        for label in ("Garder", "Poser sur la table"):
            with self.subTest(label=label):
                gui.game = Game(seed=1)
                gui.refresh()
                card = gui.game.cut_card
                views = gui.table_frame.winfo_children()
                visible = next(view for view in views if isinstance(view, CardView))
                self.assertEqual(visible.card, card)
                options = next(view for view in views if view.winfo_class() == "Frame")
                buttons = {
                    child.cget("text"): child
                    for child in options.winfo_children()
                    if isinstance(child, Button)
                }
                buttons[label].invoke()
                self.assertEqual(gui.game.phase, "playing")
                self.assertEqual(card in gui.game.hands[0], label == "Garder")
                self.assertEqual(card in gui.game.table, label == "Poser sur la table")

    def test_ai_kept_cut_card_is_hidden(self):
        from chkobba.gui import CardView, ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        gui.game = Game(seed=1)
        gui._next_round()
        cut = Card(7, "♦")
        gui.game.deck.append(gui.game.cut_card)
        gui.game.deck.remove(cut)
        gui.game.cut_card = cut
        gui.refresh()

        visible = next(
            view for view in gui.table_frame.winfo_children() if isinstance(view, CardView)
        )
        self.assertIsNone(visible.card)
        self.assertIsNotNone(visible.back)
        self._wait_for_gui(gui, lambda: gui.game.phase == "playing")
        self.assertIn(cut, gui.game.hands[1])
        self.assertTrue(all(view.card is None for view in gui.ai_hand_frame.winfo_children()))
        self.assertNotIn(str(cut), gui.log_text.get("1.0", "end"))

    def test_successful_recut_clears_the_redeal_message(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        gui.game = Game(seed=1)
        cut = gui.game.cut_card
        matching = [Card(cut.rank, suit) for suit in SUITS if suit != cut.suit][:2]
        for card in matching:
            gui.game.deck.remove(card)
        gui.game.deck.extend(matching)
        gui.refresh()

        gui._resolve_cut(False)
        self.assertIn("Donne à refaire", gui.flash_var.get())
        gui._resolve_cut(True)
        self.assertEqual(gui.game.phase, "playing")
        self.assertEqual(gui.flash_var.get(), "")
        self.assertIsNone(gui._flash_job)

    def _playing_window(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        gui.game = Game(seed=1)
        gui.game.choose_cut(True)
        gui.refresh()
        return gui

    def test_human_discard_updates_game(self):
        gui = self._playing_window()
        gui.game.table = [Card(2, "♥")]
        gui.game.hands = [[Card(8, "♠")], [Card(3, "♣")]]
        gui.game.deck = [Card(4, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui._human_play(Card(8, "♠"))
        self._wait_for_gui(gui, lambda: Card(8, "♠") in gui.game.table)
        self.assertNotIn(Card(8, "♠"), gui.game.hands[0])

    def test_human_capture_flies_over_its_prey_before_applying(self):
        gui = self._playing_window()
        played, taken, stays = Card(7, "♦"), Card(7, "♥"), Card(2, "♥")
        gui.game.hands = [[played], [Card(3, "♣")]]
        gui.game.table = [taken, stays]
        gui.game.deck = []
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()

        gui._human_play(played)
        preview = gui._flight
        self.assertIsNotNone(preview, "Le coup humain doit être animé.")
        taken_view = gui.table_frame.winfo_children()[0]
        self._wait_for_gui(gui, lambda: bool(taken_view.find_withtag("captured")))
        self.assertEqual(
            gui.game.table, [taken, stays], "L’animation doit précéder le coup."
        )
        self.assertEqual(gui.game.turn, 0)

        gui.update_idletasks()
        prey_x = taken_view.winfo_rootx() + taken_view.winfo_width() / 2
        prey_top = taken_view.winfo_rooty()
        prey_bottom = taken_view.winfo_rooty() + taken_view.winfo_height()

        def resting_on_prey():
            if not preview.winfo_exists():
                return False
            return (
                abs(preview.winfo_rootx() + preview.winfo_width() / 2 - prey_x) <= 3
                and abs(preview.winfo_rooty() + preview.winfo_height() / 2
                        - (prey_bottom + 36)) <= 3
            )

        self._wait_for_gui(gui, resting_on_prey)
        # À cheval sur la proie (20 px) : son rang et son enseigne restent
        # lisibles pendant toute la pause de lecture.
        self.assertGreaterEqual(preview.winfo_rooty(), prey_top + 45)

        self._wait_for_gui(gui, lambda: gui.game.turn == 1)
        self.assertEqual(gui.game.captured[0], [played, taken])
        self.assertEqual(gui.game.table, [stays])
        self.assertEqual(gui.game.hands[0], [])

    def test_discard_flight_converges_on_its_laid_out_slot(self):
        gui = self._playing_window()
        played = Card(1, "♣")
        gui.game.hands = [[Card(8, "♠")], [played]]
        gui.game.table = [Card(rank, "♦") for rank in range(5, 11)]
        gui.game.deck = []
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()

        gui._ai_turn(gui._generation)
        preview = gui._flight
        slot = gui.table_frame.winfo_children()[-1]
        gui.update_idletasks()
        # La 7e carte fait repasser la table en compact : la case vient d'être
        # posée et sa géométrie n'existe qu'après le layout.
        slot_x = slot.winfo_rootx() + slot.winfo_width() / 2
        slot_y = slot.winfo_rooty() + slot.winfo_height() / 2
        seen_near = []

        def converges():
            if not preview.winfo_exists():
                return bool(seen_near)
            if float(preview.place_info().get("relx", 0)):
                return bool(seen_near)  # atterri : position exacte garantie ailleurs
            if (
                abs(preview.winfo_rootx() + preview.winfo_width() / 2 - slot_x) <= 10
                and abs(preview.winfo_rooty() + preview.winfo_height() / 2 - slot_y) <= 10
            ):
                seen_near.append(True)
            return bool(seen_near)

        self._wait_for_gui(gui, converges)

    def test_refresh_keeps_the_same_card_views(self):
        gui = self._playing_window()
        gui.game.table = [Card(2, "♥"), Card(3, "♣")]
        gui.game.hands = [[Card(8, "♠"), Card(6, "♣")], [Card(4, "♦")]]
        gui.game.deck = [Card(5, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()
        table = list(gui.table_frame.winfo_children())
        hand = list(gui.human_hand_frame.winfo_children())
        ai = list(gui.ai_hand_frame.winfo_children())

        gui.refresh()
        gui.update_idletasks()

        self.assertEqual(list(gui.table_frame.winfo_children()), table)
        self.assertEqual(list(gui.human_hand_frame.winfo_children()), hand)
        self.assertEqual(list(gui.ai_hand_frame.winfo_children()), ai)

    def test_human_discard_keeps_the_table_and_reuses_its_slot(self):
        gui = self._playing_window()
        played = Card(4, "♣")
        gui.game.hands = [[played, Card(6, "♠")], [Card(8, "♦")]]
        gui.game.table = [Card(2, "♥"), Card(3, "♣")]
        gui.game.deck = [Card(5, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()
        table = list(gui.table_frame.winfo_children())
        hand = list(gui.human_hand_frame.winfo_children())
        remaining = next(view for view in hand if view.card == Card(6, "♠"))

        gui._human_play(played)
        children = list(gui.table_frame.winfo_children())
        slot = children[-1]
        self.assertEqual(children[:-1], table, "Le vol ne doit pas reconstruire la table.")
        self.assertNotIn(slot, table)

        self._wait_for_gui(gui, lambda: gui.game.turn == 1)
        self.assertIs(gui.table_frame.winfo_children()[-1], slot)
        self.assertTrue(slot.find_all(), "La case réservée doit être dessinée après le coup.")
        self.assertIs(
            next(
                view for view in gui.human_hand_frame.winfo_children()
                if view.card == Card(6, "♠")
            ),
            remaining,
            "Les cartes restantes de la main gardent leur vue.",
        )

    def test_capture_keeps_the_remaining_table_views(self):
        gui = self._playing_window()
        played, taken, stays = Card(7, "♦"), Card(7, "♥"), Card(2, "♥")
        gui.game.hands = [[played], [Card(3, "♣")]]
        gui.game.table = [taken, stays]
        gui.game.deck = [Card(4, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()
        stays_view = next(
            view for view in gui.table_frame.winfo_children() if view.card == stays
        )

        gui._human_play(played)
        self._wait_for_gui(gui, lambda: gui.game.turn == 1)

        self.assertIs(
            next(
                view for view in gui.table_frame.winfo_children()
                if view.card == stays
            ),
            stays_view,
            "La carte qui reste sur la table garde sa vue.",
        )

    def test_table_views_shrink_in_place_when_the_table_reaches_seven(self):
        gui = self._playing_window()
        gui.game.table = [Card(rank, "♦") for rank in range(1, 7)]
        gui.game.hands = [[Card(8, "♠")], [Card(9, "♣")]]
        gui.game.deck = [Card(10, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()
        views = list(gui.table_frame.winfo_children())
        self.assertFalse(views[0].compact)

        gui.game.table.append(Card(7, "♦"))
        gui.refresh()
        gui.update_idletasks()

        self.assertEqual(list(gui.table_frame.winfo_children())[:6], views)
        self.assertTrue(all(view.compact for view in views))
        self.assertEqual(int(views[0].cget("width")), 58)

    def test_second_human_click_during_the_flight_is_ignored(self):
        gui = self._playing_window()
        played = Card(8, "♠")
        gui.game.hands = [[played, Card(6, "♣")], [Card(3, "♣")]]
        gui.game.table = [Card(2, "♥")]
        gui.game.deck = [Card(4, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()
        errors = []
        gui.report_callback_exception = lambda *error: errors.append(error)

        gui._human_play(played)
        first = gui._flight
        self.assertIsNotNone(first)
        gui._human_play(played)
        self.assertIs(gui._flight, first)

        self._wait_for_gui(gui, lambda: gui.game.turn == 1)
        self.assertEqual(gui.game.table, [Card(2, "♥"), played])
        self.assertEqual(gui.game.hands[0], [Card(6, "♣")])
        self.assertFalse(errors)

    def test_capture_landing_hovers_the_lowest_prey(self):
        gui = self._playing_window()
        gui.game.table = [Card(rank, "♦") for rank in range(1, 10)]
        gui.game.hands = [[Card(8, "♠")], [Card(9, "♣")]]
        gui.game.deck = [Card(10, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update_idletasks()
        captured = (gui.game.table[0], gui.game.table[8])
        views = [
            view for view in gui.table_frame.winfo_children()
            if view.card in captured
        ]
        lowest = max(
            views, key=lambda view: view.winfo_rooty() + view.winfo_height()
        )

        x, y = gui._capture_landing(captured)

        self.assertAlmostEqual(
            x,
            lowest.winfo_rootx() - gui.winfo_rootx() + lowest.winfo_width() / 2,
            delta=1,
        )
        self.assertAlmostEqual(
            y,
            lowest.winfo_rooty() - gui.winfo_rooty()
            + lowest.winfo_height() + 36,
            delta=1,
        )

    def test_ai_discard_removes_the_played_view_and_keeps_the_other(self):
        gui = self._playing_window()
        played, other = Card(9, "♠"), Card(8, "♦")
        gui.game.hands = [[Card(8, "♠")], [played, other]]
        gui.game.table = [Card(2, "♥")]
        gui.game.deck = [Card(4, "♦")]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        first, second = gui.ai_hand_frame.winfo_children()
        gui.ai.choose = lambda game, player: (played, ())

        gui._ai_turn(gui._generation)
        self._wait_for_gui(gui, lambda: gui.game.turn == 0)

        self.assertFalse(first.winfo_exists(), "La carte jouée doit quitter la main.")
        self.assertTrue(second.winfo_exists(), "La carte non jouée doit rester.")
        self.assertEqual(gui.ai_hand_frame.winfo_children(), [second])
        self.assertEqual(gui.game.hands[1], [other])

    def test_pile_landing_aims_at_the_top_back(self):
        gui = self._playing_window()
        gui.game.captured[0] = [Card(1, "♥"), Card(2, "♦")]
        gui.refresh()
        gui.update_idletasks()
        pile = gui.pile_views[0]
        top = pile.find_withtag("card-back")[-1]
        left, top_y, right, bottom = pile.bbox(top)

        x, y = gui._pile_landing(0)

        self.assertAlmostEqual(
            x,
            pile.winfo_rootx() - gui.winfo_rootx() + (left + right) / 2,
            delta=1,
        )
        self.assertAlmostEqual(
            y,
            pile.winfo_rooty() - gui.winfo_rooty() + (top_y + bottom) / 2,
            delta=1,
        )

    def test_last_deal_banner(self):
        gui = self._playing_window()
        gui.game.deal_index = 6
        gui.refresh()
        self.assertIn("DERNIER TOUR", gui.final_var.get())

    def test_card_is_keyboard_playable(self):
        gui = self._playing_window()
        gui.game.table = [Card(2, "♥")]
        gui.game.hands = [[Card(8, "♠")], [Card(3, "♣")]]
        gui.game.deck = [Card(4, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui.update()

        view = gui.human_hand_frame.winfo_children()[0]
        self.assertTrue(view.cget("takefocus"))
        view.focus_force()
        gui.update()
        self.assertEqual(view, gui.focus_get())

        view.event_generate("<Return>")
        self._wait_for_gui(gui, lambda: Card(8, "♠") in gui.game.table)
        self.assertNotIn(Card(8, "♠"), gui.game.hands[0])

    def test_hidden_hand_and_deck_show_card_back_image(self):
        gui = self._playing_window()
        hand_card = gui.ai_hand_frame.winfo_children()[0]
        self.assertIn("image", [hand_card.type(item) for item in hand_card.find_all()])
        self.assertTrue(hasattr(gui, "deck_view"), "La pioche doit être visible.")
        self.assertTrue(gui.deck_view.find_withtag("card-back"))
        gui.game.deck.clear()
        gui.refresh()
        self.assertFalse(gui.deck_view.find_withtag("card-back"))

    def test_each_pile_shows_its_chkobba_until_next_round(self):
        gui = self._playing_window()
        self.assertTrue(hasattr(gui, "pile_views"), "Les deux plis doivent être visibles.")

        for player, card in ((0, Card(7, "♦")), (1, Card(4, "♣")), (0, Card(8, "♠"))):
            gui.game.turn = player
            gui.game.hands[player] = [card]
            gui.game.table = [Card(card.rank, "♥")]
            gui._apply_play(player, card, (gui.game.table[0],))
            pile = gui.pile_views[player]
            first_back = pile.find_withtag("card-back")[-1]
            markers = pile.find_withtag("chkobba-card")
            self.assertTrue(markers, "La chkobba doit avoir une face de carte.")
            marker = markers[0]
            self.assertEqual(pile.type(marker), "polygon")
            self.assertIn(marker, pile.find_overlapping(*pile.bbox(first_back)))

        for pile, card_labels in zip(gui.pile_views, (["7♦", "D♠"], ["4♣"])):
            self.assertTrue(pile.find_withtag("card-back"))
            markers = pile.find_withtag("chkobba-label")
            suits = pile.find_withtag("chkobba-suit")
            self.assertEqual(
                [
                    pile.itemcget(rank, "text") + pile.itemcget(suit, "text")
                    for rank, suit in zip(markers, suits)
                ],
                card_labels,
            )
            for item in markers:
                self.assertNotEqual(float(pile.itemcget(item, "angle")), 0)
            for item in suits:
                left, top, right, bottom = pile.bbox(item)
                x, y = (left + right) / 2, (top + bottom) / 2
                self.assertEqual(
                    pile.find_overlapping(x - 2, y - 2, x + 2, y + 2)[-1], item
                )
        self.assertIn("Cartes : 4", gui.pile_vars[0].get())

        gui.game.new_round()
        gui.refresh()
        for pile in gui.pile_views:
            self.assertFalse(pile.find_withtag("card-back"))
            self.assertFalse(pile.find_withtag("chkobba-label"))

    def test_second_table_row_fits_at_minimum_window_size(self):
        gui = self._playing_window()
        width, height = gui.minsize()
        gui.geometry(f"{width}x{height}")
        gui.game.deal_index = 6
        gui.game.table = [Card(rank, "♦") for rank in range(1, 11)]
        gui.game.table.extend((Card(1, "♥"), Card(2, "♥")))
        gui.refresh()
        gui._flash("Chkobba ! +1 point")
        gui.update_idletasks()

        last_card = gui.table_frame.winfo_children()[-1]
        holder = gui.table_frame.master
        self.assertGreater(last_card.winfo_y(), 0)
        self.assertLessEqual(
            last_card.winfo_rooty() + last_card.winfo_height(),
            holder.winfo_rooty() + holder.winfo_height(),
        )

    def _wait_for_gui(self, gui, condition):
        import tkinter as tk

        finished = tk.BooleanVar(master=gui)

        def check():
            nonlocal timer
            if condition():
                finished.set(True)
            else:
                timer = gui.after(10, check)

        timer = gui.after(0, check)
        deadline = gui.after(2500, finished.set, False)
        gui.wait_variable(finished)
        gui.after_cancel(deadline)
        gui.after_cancel(timer)
        self.assertTrue(finished.get())

    def test_ai_reveals_its_play_and_highlights_capture_before_taking_it(self):
        gui = self._playing_window()
        played, hidden = Card(7, "♦"), Card(2, "♠")
        captured = [Card(3, "♥"), Card(4, "♣")]
        stays = Card(1, "♥")
        gui.game.hands = [[Card(8, "♠")], [played, hidden]]
        gui.game.table = captured + [stays]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        gui._schedule_ai()
        self._wait_for_gui(gui, lambda: gui._flight is not None)

        self.assertEqual(gui.game.turn, 1, "L’animation doit précéder le coup.")
        preview = gui._flight
        self.assertEqual(preview.card, played)
        self.assertIsNone(preview.back)
        self.assertIsNotNone(gui.ai_hand_frame.winfo_children()[1].back)
        gui.update_idletasks()
        start = (preview.winfo_rootx(), preview.winfo_rooty())

        table_views = gui.table_frame.winfo_children()
        self.assertTrue(
            table_views[0].find_withtag("captured"),
            "Les proies sont surlignées dès le départ du vol.",
        )
        self._wait_for_gui(
            gui, lambda: (preview.winfo_rootx(), preview.winfo_rooty()) != start
        )
        self.assertEqual(gui.game.table, captured + [stays])
        highlighted = [view.card for view in table_views if view.find_withtag("captured")]
        self.assertEqual(highlighted, captured)

        self._wait_for_gui(gui, lambda: bool(gui._floats))
        pile = gui.pile_views[1]
        offset = min(len(gui.game.captured[1]) + 1, 3) - 1  # le dos que ce coup ajoute
        stack_x = pile.winfo_rootx() + gui.STACK_X + 3 * offset + gui.stack_back.width() / 2
        stack_y = pile.winfo_rooty() + gui.STACK_Y + 3 * offset + gui.stack_back.height() / 2

        def joins_the_pile():
            return any(
                abs(view.winfo_rootx() + view.winfo_width() / 2 - stack_x) <= 30
                and abs(view.winfo_rooty() + view.winfo_height() / 2 - stack_y) <= 30
                for view in gui._floats
            )

        self._wait_for_gui(gui, joins_the_pile)

        self._wait_for_gui(gui, lambda: gui.game.turn == 0)
        self.assertEqual(gui.game.hands[1], [hidden])
        self.assertEqual(gui.game.table, [stays])
        self.assertEqual(gui.game.captured[1], [played, *captured])
        self.assertFalse(preview.winfo_exists())

    def test_ai_discard_joins_the_table_after_animation(self):
        gui = self._playing_window()
        played, stays = Card(9, "♠"), Card(2, "♥")
        gui.game.hands = [[Card(8, "♠")], [played]]
        gui.game.table = [stays]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        gui._ai_turn(gui._generation)

        self.assertEqual(gui.game.table, [stays])
        preview = gui._flight
        self.assertEqual(preview.card, played)
        self._wait_for_gui(gui, lambda: float(preview.place_info()["relx"]) == 0.5)
        gui.update_idletasks()
        landing = (preview.winfo_rootx(), preview.winfo_rooty(), preview.winfo_width())
        self._wait_for_gui(gui, lambda: gui.game.turn == 0)
        self.assertEqual(gui.game.table, [stays, played])
        self.assertFalse(gui.game.captured[1])
        placed = gui.table_frame.winfo_children()[-1]
        gui.update_idletasks()
        self.assertEqual(
            landing, (placed.winfo_rootx(), placed.winfo_rooty(), placed.winfo_width())
        )

    def test_new_game_during_ai_capture_cancels_the_pending_play(self):
        import tkinter as tk

        gui = self._playing_window()
        played, taken, stays = Card(7, "♦"), Card(7, "♥"), Card(2, "♥")
        gui.game.hands = [[Card(8, "♠")], [played]]
        gui.game.table = [taken, stays]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        gui._ai_turn(gui._generation)

        preview = gui._flight
        taken_view = gui.table_frame.winfo_children()[0]
        self._wait_for_gui(gui, lambda: bool(taken_view.find_withtag("captured")))
        errors = []
        gui.report_callback_exception = lambda *error: errors.append(error)
        gui._new_game()
        expected_table = gui.game.table[:]
        expected_hands = [hand[:] for hand in gui.game.hands]
        expected_turn = gui.game.turn
        elapsed = tk.BooleanVar(master=gui)
        gui.after(750, elapsed.set, True)
        gui.wait_variable(elapsed)

        self.assertFalse(preview.winfo_exists())
        self.assertIsNone(gui._flight)
        self.assertIsNone(gui.game.last_play)
        self.assertEqual(gui.game.table, expected_table)
        self.assertEqual(gui.game.hands, expected_hands)
        self.assertEqual(gui.game.turn, expected_turn)
        self.assertFalse(errors)

    def test_level_selector_switches_ai(self):
        from chkobba.ai import ChkobbaAI, EasyAI, HardAI
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.assertIsInstance(gui.ai, ChkobbaAI)
        gui.level_var.set("Facile")
        gui._level_changed()
        self.assertIsInstance(gui.ai, EasyAI)
        gui.level_var.set("Difficile")
        gui._level_changed()
        self.assertIsInstance(gui.ai, HardAI)
        gui.destroy()

    def test_level_selector_event_and_new_game(self):
        from chkobba.ai import EasyAI
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        gui.level_box.set("Facile")
        gui.level_box.event_generate("<<ComboboxSelected>>")
        gui.update()
        self.assertIsInstance(gui.ai, EasyAI)
        gui._new_game()
        self.assertIsInstance(gui.ai, EasyAI)
        gui.destroy()


if __name__ == "__main__":
    unittest.main()
