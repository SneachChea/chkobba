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
            marker = next(
                item for item in pile.find_all() if pile.type(item) == "rectangle"
            )
            self.assertIn(marker, pile.find_overlapping(*pile.bbox(first_back)))

        for pile, card_labels in zip(gui.pile_views, (["7♦", "D♠"], ["4♣"])):
            self.assertTrue(pile.find_withtag("card-back"))
            markers = pile.find_withtag("chkobba-label")
            self.assertEqual(
                [pile.itemcget(item, "text") for item in markers], card_labels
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


if __name__ == "__main__":
    unittest.main()
