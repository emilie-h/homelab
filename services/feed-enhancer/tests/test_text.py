import unittest

from app import discord, text


class SplitTag(unittest.TestCase):
    def test_tag_kept_exactly(self):
        self.assertEqual(text.split_tag("[News] SOME BIG NEWS"), ("[News]", "SOME BIG NEWS"))

    def test_no_tag(self):
        self.assertEqual(text.split_tag("Plain title"), ("", "Plain title"))

    def test_full_title(self):
        self.assertEqual(text.full_title("[News]", "Big news"), "[News] Big news")
        self.assertEqual(text.full_title("[News]", "Big news", keep_tag=False), "Big news")


class Caps(unittest.TestCase):
    def test_shouting(self):
        self.assertTrue(text.is_shouting('"ARE THOSE REALLY SHOES?" SINGER WEARS OLD HEELS'))
        self.assertFalse(text.is_shouting("Singer wears 16-year-old heels at the BBMAs"))
        self.assertFalse(text.is_shouting("OK"))

    def test_sentence_case(self):
        self.assertEqual(text.sentence_case("BIG NEWS. MORE NEWS"), "Big news. More news")


class Images(unittest.TestCase):
    full = "https://blogger.googleusercontent.com/img/b/abc/s1600/image.png"

    def test_first_full_size_img(self):
        html = f'<p>x</p><img alt="" src="{self.full}"><img src="https://x/y/w400-h91/i.png">'
        self.assertEqual(text.pick_image(html), self.full)

    def test_thumbnail_upsized(self):
        for size in ("s72-c", "s72-w640-h497-c"):
            thumb = f"https://blogger.googleusercontent.com/img/b/abc/{size}/image.png"
            self.assertEqual(text.pick_image("<p>no image</p>", thumb), self.full)

    def test_skips_thumbnail_sized_img_in_description(self):
        html = '<img src="https://blogger.googleusercontent.com/img/b/abc/s72-c/image.png">'
        self.assertEqual(text.pick_image(html), "")


class CleanAndTruncate(unittest.TestCase):
    def test_clean_html(self):
        self.assertEqual(text.clean_html("<div>Hello&nbsp;<b>world</b></div><script>x()</script>"), "Hello world")

    def test_truncate_word_boundary(self):
        self.assertEqual(text.truncate("one two three four", 10), "one two…")
        self.assertEqual(text.truncate("short", 10), "short")


class Validate(unittest.TestCase):
    good_summary = "A singer wore a pair of heels from 16 years ago to an awards show."

    def test_valid_and_tag_removed(self):
        out = text.validate({"title": "[News] Singer wears old heels", "summary": self.good_summary}, "[News]")
        self.assertEqual(out["title"], "Singer wears old heels")

    def test_rejects_caps_and_short(self):
        with self.assertRaises(ValueError):
            text.validate({"title": "SINGER WEARS OLD HEELS AGAIN", "summary": self.good_summary})
        with self.assertRaises(ValueError):
            text.validate({"title": "Fine title", "summary": "short"})
        with self.assertRaises(ValueError):
            text.validate("not a dict")

    def test_long_summary_truncated(self):
        out = text.validate({"title": "Fine title", "summary": "word " * 200})
        self.assertLessEqual(len(out["summary"]), text.SUMMARY_MAX)

    def test_fallback_fixes_caps(self):
        out = text.fallback("SINGER WEARS OLD HEELS", "First sentence here. Second one. Third one.")
        self.assertEqual(out["title"], "Singer wears old heels")
        self.assertEqual(out["summary"], "First sentence here. Second one.")


class Embed(unittest.TestCase):
    def test_limits_and_no_mentions(self):
        payload = discord.build_embed("t" * 300, "https://example.com", "s" * 5000, "https://img", "feed")
        embed = payload["embeds"][0]
        self.assertLessEqual(len(embed["title"]), discord.EMBED_TITLE_MAX)
        self.assertLessEqual(len(embed["description"]), discord.EMBED_DESCRIPTION_MAX)
        self.assertEqual(embed["image"], {"url": "https://img"})
        self.assertEqual(payload["allowed_mentions"], {"parse": []})

    def test_no_image_key_when_missing(self):
        self.assertNotIn("image", discord.build_embed("t", "u", "s", "", "f")["embeds"][0])


if __name__ == "__main__":
    unittest.main()


class WebhookTest(unittest.TestCase):
    def test_env_reference_wins(self):
        from app.pipeline import webhook_for
        feed = {"discord_webhook_env": "HOOK", "discord_webhook": "literal"}
        self.assertEqual(webhook_for(feed, {"HOOK": "from-env"}), "from-env")

    def test_missing_env_var_is_empty(self):
        from app.pipeline import webhook_for
        self.assertEqual(webhook_for({"discord_webhook_env": "HOOK"}, {}), "")

    def test_literal_fallback(self):
        from app.pipeline import webhook_for
        self.assertEqual(webhook_for({"discord_webhook": "literal"}, {}), "literal")
