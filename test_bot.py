import unittest

import bot
import simulate


class BotTests(unittest.TestCase):
    def test_effective_count_uses_ones_as_wild(self):
        dice = [1, 2, 2, 5, 6]
        self.assertEqual(bot.effective_count(2, dice), 3)
        self.assertEqual(bot.effective_count(5, dice), 2)
        self.assertEqual(bot.effective_count(1, dice), 1)

    def test_opening_bid_uses_best_supported_face(self):
        move = bot.choose_move({"my-id": 1, "my-dice": [3, 1, 2, 2, 5], "history": []})
        self.assertEqual(move["action"], "bid")
        self.assertEqual(move["quantity"], 3)
        self.assertEqual(move["face"], 2)

    def test_challenge_when_last_bid_is_too_unlikely(self):
        move = bot.choose_move(
            {
                "my-id": 1,
                "my-dice": [2, 2, 3, 4, 6],
                "history": [
                    {
                        "player-id": 0,
                        "move": {"action": "bid", "quantity": 9, "face": 6},
                    }
                ],
            }
        )
        self.assertEqual(move, {"action": "challenge"})

    def test_bid_is_strictly_higher_than_last(self):
        move = bot.choose_move(
            {
                "my-id": 1,
                "my-dice": [1, 2, 2, 2, 3],
                "history": [
                    {
                        "player-id": 0,
                        "move": {"action": "bid", "quantity": 3, "face": 2},
                    }
                ],
            }
        )
        self.assertEqual(move["action"], "bid")
        self.assertTrue(
            move["quantity"] > 3 or (move["quantity"] == 3 and move["face"] > 2)
        )

    def test_probability_bid_true_accounts_for_my_duplicate_face_dice(self):
        # With two 2s in our hand, a 4-on-2 bid only needs two hits from opponent.
        prob = bot.probability_bid_true(4, 2, [2, 2, 3, 4, 6])
        self.assertAlmostEqual(prob, 131 / 243)

    def test_probability_for_four_twos_with_two_twos_in_hand(self):
        prob = bot.probability_bid_true(4, 2, [2, 2, 3, 4, 5])
        self.assertAlmostEqual(prob, 131 / 243)

    def test_resolve_bid_counts_ones_as_wild_for_non_one_face(self):
        bid = {"action": "bid", "quantity": 4, "face": 2}
        ours = [2, 2, 3, 4, 5]
        theirs = [1, 1, 2, 2, 6]
        self.assertTrue(
            simulate.resolve_bid(bid, bidder_dice=theirs, challenger_dice=ours)
        )


if __name__ == "__main__":
    unittest.main()
