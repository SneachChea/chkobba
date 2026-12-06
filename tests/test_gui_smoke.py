import os
import unittest

from chkobba.engine import Card, Game


@unittest.skipUnless(os.environ.get("DISPLAY"), "pas de display")
class GuiSmokeTests(unittest.TestCase):
    def test_window_builds_and_closes(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        gui.update()
        self.assertEqual(gui.game.phase, "playing")
        gui.destroy()

    def test_human_discard_updates_game(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        gui.game.table = [Card(2, "♥")]
        gui.game.hands = [[Card(8, "♠")], [Card(3, "♣")]]
        gui.game.deck = [Card(4, "♦")]
        gui.game.turn = 0
        gui.refresh()
        gui._human_play(Card(8, "♠"))
        self.assertNotIn(Card(8, "♠"), gui.game.hands[0])
        self.assertIn(Card(8, "♠"), gui.game.table)
        gui.destroy()

    def test_last_deal_banner(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        gui.game.deal_index = 6
        gui.refresh()
        self.assertIn("DERNIER TOUR", gui.final_var.get())
        gui.destroy()

    def test_card_is_keyboard_playable(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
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
        gui.update()
        self.assertNotIn(Card(8, "♠"), gui.game.hands[0])
        self.assertIn(Card(8, "♠"), gui.game.table)
        gui.destroy()

    def test_hidden_hand_and_deck_show_card_back_image(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        hand_card = gui.ai_hand_frame.winfo_children()[0]
        self.assertIn("image", [hand_card.type(item) for item in hand_card.find_all()])
        self.assertTrue(hasattr(gui, "deck_view"), "La pioche doit être visible.")
        self.assertTrue(gui.deck_view.find_withtag("card-back"))
        gui.game.deck.clear()
        gui.refresh()
        self.assertFalse(gui.deck_view.find_withtag("card-back"))

    def test_each_pile_shows_its_chkobba_until_next_round(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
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
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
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
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        played, hidden = Card(7, "♦"), Card(2, "♠")
        captured = [Card(3, "♥"), Card(4, "♣")]
        stays = Card(1, "♥")
        gui.game.hands = [[Card(8, "♠")], [played, hidden]]
        gui.game.table = captured + [stays]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        gui._schedule_ai()
        self._wait_for_gui(gui, lambda: gui._ai_preview is not None)

        self.assertEqual(gui.game.turn, 1, "L’animation doit précéder le coup.")
        preview = gui._ai_preview
        self.assertEqual(preview.card, played)
        self.assertIsNone(preview.back)
        self.assertIsNotNone(gui.ai_hand_frame.winfo_children()[1].back)
        gui.update_idletasks()
        start = (preview.winfo_rootx(), preview.winfo_rooty())

        table_views = gui.table_frame.winfo_children()
        self._wait_for_gui(gui, lambda: bool(table_views[0].find_withtag("ai-capture")))
        self.assertNotEqual((preview.winfo_rootx(), preview.winfo_rooty()), start)
        self.assertEqual(gui.game.table, captured + [stays])
        highlighted = [view.card for view in table_views if view.find_withtag("ai-capture")]
        self.assertEqual(highlighted, captured)

        self._wait_for_gui(gui, lambda: gui.game.turn == 0)
        self.assertEqual(gui.game.hands[1], [hidden])
        self.assertEqual(gui.game.table, [stays])
        self.assertEqual(gui.game.captured[1], [played, *captured])
        self.assertFalse(preview.winfo_exists())

    def test_ai_discard_joins_the_table_after_animation(self):
        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        played, stays = Card(9, "♠"), Card(2, "♥")
        gui.game.hands = [[Card(8, "♠")], [played]]
        gui.game.table = [stays]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        gui._ai_turn(gui._generation)

        self.assertEqual(gui.game.table, [stays])
        preview = gui._ai_preview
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

        from chkobba.gui import ChkobbaGUI

        gui = ChkobbaGUI()
        self.addCleanup(gui.destroy)
        played, taken, stays = Card(7, "♦"), Card(7, "♥"), Card(2, "♥")
        gui.game.hands = [[Card(8, "♠")], [played]]
        gui.game.table = [taken, stays]
        gui.game.turn = 1
        gui.refresh()
        gui.update_idletasks()
        gui._ai_turn(gui._generation)

        preview = gui._ai_preview
        taken_view = gui.table_frame.winfo_children()[0]
        self._wait_for_gui(gui, lambda: bool(taken_view.find_withtag("ai-capture")))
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
        self.assertIsNone(gui._ai_preview)
        self.assertIsNone(gui.game.last_play)
        self.assertEqual(gui.game.table, expected_table)
        self.assertEqual(gui.game.hands, expected_hands)
        self.assertEqual(gui.game.turn, expected_turn)
        self.assertFalse(errors)


if __name__ == "__main__":
    unittest.main()
