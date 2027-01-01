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


class GroundedCreatorTests(unittest.TestCase):
    def test_generation_requires_a_source_span_and_one_whole_word(self):
        from llm_creator import grounded
        article = {"title":"Rovers win the shield", "body":"A corner decided the final."}
        proposals = [
            ("SHIELD", "Rovers win the ___"),
            ("TROPHY", "Rovers win the ___"),
            ("COR", "A ___ner decided the final."),
            ("CORNER", "A clever ___ decided the final."),
            ("FINAL", "A ___ decided the ___."),
            ("CORNER", "A ___ decided the final."),
        ]
        accepted = grounded({"entries":[dict(answer=w,clue=c) for w,c in proposals]},article)
        self.assertEqual(set(accepted), {"SHIELD","CORNER"})

    def test_model_controls_clues_and_cache_prevents_second_call(self):
        import io
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from llm_creator import OllamaCreator
        article = edition(0,date(2027,1,1))[0]
        clue = "Harbour ___ squad sets a school record"
        reply = {"entries":[{"answer":"RELAY","clue":clue}]}
        response = json.dumps({"message":{"content":json.dumps(reply)}}).encode()
        with TemporaryDirectory() as folder, patch("llm_creator.urlopen",return_value=io.BytesIO(response)) as send:
            model = OllamaCreator("local-test", Path(folder))
            cards = pool([article], article["published_date"], model)
            self.assertEqual(list(cards), ["RELAY"])
            self.assertEqual(cards["RELAY"]["clue"], clue)
            self.assertEqual(pool([article], article["published_date"], model), cards)
            send.assert_called_once()

    def test_source_repair_preserves_model_answer_and_rejects_invented_answers(self):
        from llm_creator import grounded
        article = dict(title="Rovers win the shield", body="A corner decided the final.")
        result = grounded({"entries":[{"answer":"CORNER","clue":"Made-up text ___"},
                                      {"answer":"BATON","clue":"Entirely fictional ___"}]},article,repair=True)
        self.assertEqual(list(result), ["CORNER"])
        self.assertEqual(result["CORNER"]["clue"], "A ___ decided the final.")
        self.assertEqual(result["CORNER"]["clue_origin"], "source_repair")
