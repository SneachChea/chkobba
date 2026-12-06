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


if __name__ == "__main__":
    unittest.main()
