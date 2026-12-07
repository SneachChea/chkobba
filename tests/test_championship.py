import unittest

from chkobba.championship import play_game, schedule
from chkobba.engine import TARGET_SCORE


class PlayGameTests(unittest.TestCase):
    def test_game_is_reproducible(self):
        first = play_game("facile", "moyen", seed=3)
        second = play_game("facile", "moyen", seed=3)
        self.assertEqual(first, second)
        self.assertGreaterEqual(max(first["scores"]), TARGET_SCORE)
        self.assertIn(first["winner"], ("facile", "moyen"))
        self.assertEqual(first["levels"], ["facile", "moyen"])
        self.assertEqual(first["seed"], 3)


class ScheduleTests(unittest.TestCase):
    def test_schedule_plays_each_seed_from_both_seats(self):
        games = schedule(("facile", "moyen"), rounds=2, seed=10)
        self.assertEqual(len(games), 4)
        self.assertEqual([game[2] for game in games], [10, 10, 11, 11])
        self.assertEqual(games[0][:2], ("facile", "moyen"))
        self.assertEqual(games[1][:2], ("moyen", "facile"))

    def test_schedule_covers_every_pair(self):
        games = schedule(("facile", "moyen", "difficile"), rounds=1, seed=0)
        pairs = {frozenset(game[:2]) for game in games}
        self.assertEqual(len(games), 6)
        self.assertEqual(len(pairs), 3)


if __name__ == "__main__":
    unittest.main()
