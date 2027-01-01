import unittest
from datetime import date

from creator import Creator, pool
from main import play, reading_packet
from mock_news import edition
from player import Slot, choose


class EngineTests(unittest.TestCase):
    def test_reading_packet_hides_annotations_and_other_details(self):
        articles = edition(0, date(2027, 1, 1))
        sports = reading_packet(articles, "sports_fan")
        entertainment = reading_packet(articles, "entertainment_fan")
        self.assertIn("BATON", set(sum(sports, [])))
        self.assertNotIn("BATON", set(sum(entertainment, [])))
        self.assertIn("RELAY", set(sum(entertainment, [])))
        self.assertNotIn("CANDIDATES", set(sum(sports, [])))

    def test_crossing_changes_an_ambiguous_guess(self):
        slot = Slot("1A", "A ___ won", ((1,1),(1,2),(1,3)))
        sentences = [["A","CAT","WON"], ["A","BAT","WON"]]
        self.assertEqual(choose([slot], {}, sentences)[1], "CAT")
        self.assertEqual(choose([slot], {(1,1): "B"}, sentences)[1], "BAT")

    def test_give_up_and_ignore_unattempted_entries(self):
        words = [dict(id=f"{i}A", row=i, col=1, direction="across", answer="CAT", clue="A ___ won")
                 for i in range(1,9)]
        cards = {"CAT": dict(topic="sports", headline=True)}
        agent = Creator()
        for persona, limit in [("sports_fan",3),("entertainment_fan",4),("current_affairs_fan",6)]:
            result = play(words, [], persona)
            self.assertEqual(len(result["attempts"]), limit)
            self.assertTrue(result["gave_up"])
            observed = agent.learn(cards, words, [result])
            self.assertEqual(sum(sum(pair) for pair in observed.values()), limit)

    def test_wrong_edition_rejected(self):
        with self.assertRaisesRegex(ValueError, "Mixed publication dates"):
            pool(edition(0, date(2027,1,1)), "2027-01-01")
