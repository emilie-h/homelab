import unittest

from app import deals

SAMPLE = ("Outer Wilds Historical low: 7,79 € 8,99 € -61% on Playsum with voucher FALL "
          "9,00 € -61% on IndieGala Store")


class ParseDeals(unittest.TestCase):
    def test_sample(self):
        parsed = deals.parse_deals("Outer Wilds", SAMPLE)
        self.assertEqual(parsed["low"], "7,79 €")
        self.assertEqual(len(parsed["deals"]), 2)
        self.assertEqual(parsed["deals"][0], {"price": "8,99 €", "discount": 61, "store": "Playsum", "voucher": "FALL"})
        self.assertEqual(parsed["deals"][1]["store"], "IndieGala Store")
        self.assertEqual(parsed["deals"][1]["voucher"], "")

    def test_no_low_no_voucher(self):
        parsed = deals.parse_deals("Game", "Game 4,99 € -50% on Steam")
        self.assertEqual(parsed["low"], "")
        self.assertEqual(parsed["deals"], [{"price": "4,99 €", "discount": 50, "store": "Steam", "voucher": ""}])

    def test_dollar_prefix(self):
        parsed = deals.parse_deals("", "$9.99 -10% on GOG")
        self.assertEqual(parsed["deals"][0]["price"], "$9.99")

    def test_not_a_deal(self):
        self.assertIsNone(deals.parse_deals("News", "Something unrelated happened"))

    def test_summary(self):
        out = deals.format_summary(deals.parse_deals("Outer Wilds", SAMPLE))
        self.assertEqual(out.splitlines()[0], "Best: **8,99 €** (-61%) at Playsum (voucher `FALL`)")
        self.assertIn("• **9,00 €** (-61%) at IndieGala Store", out)
        self.assertTrue(out.endswith("Historical low: 7,79 €"))


if __name__ == "__main__":
    unittest.main()
