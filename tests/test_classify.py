import unittest

from bookmark_triage.classify import classify_items, classify_text, group_by


class ClassifyTests(unittest.TestCase):
    def test_keyword_topics(self):
        self.assertEqual(classify_text("New Starship flight from SpaceX"), "Space")
        self.assertEqual(classify_text("GTA 6 reviews are out on Steam"), "Gaming")
        self.assertEqual(classify_text("Set autoCompactWindow in Claude settings"), "Dev / AI")
        self.assertEqual(classify_text("funding rate dumped on hyperliquid"), "Crypto / trading")
        self.assertEqual(classify_text("just an nsfw clip from onlyfans"), "Adult")
        self.assertEqual(classify_text("تحریم تازه علیه ایران"), "Iran / news")
        self.assertEqual(classify_text("hello world"), "Other")

    def test_persian_lang_fallback(self):
        self.assertEqual(classify_text("سلام دوستان", lang="fa"), "Iran / news")

    def test_classify_and_group_items(self):
        items = [
            {"id": "1", "text": "Starship caught", "author_username": "a", "lang": "en"},
            {"id": "2", "text": "GTA VI trailer", "author_username": "b", "lang": "en"},
            {"id": "3", "text": "Starship tiles", "author_username": "a", "lang": "en"},
        ]
        labelled = classify_items(items)
        self.assertEqual([i["topic"] for i in labelled], ["Space", "Gaming", "Space"])
        by_author = group_by(labelled, "author_username")
        self.assertEqual(len(by_author["a"]), 2)
        self.assertEqual(len(by_author["b"]), 1)
        by_topic = group_by(labelled, "topic")
        self.assertEqual(len(by_topic["Space"]), 2)


if __name__ == "__main__":
    unittest.main()
