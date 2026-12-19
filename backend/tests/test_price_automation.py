import asyncio
import unittest
from unittest.mock import AsyncMock, patch



class PricePolicyTests(unittest.TestCase):
    @staticmethod
    def _policy():
        from backend import price_automation
        return price_automation

    def test_pricecharting_is_preferred_only_when_configured_and_supported(self):
        policy = self._policy()
        self.assertEqual(policy.choose_price_provider(True, True, True), "pricecharting_api")
        self.assertEqual(policy.choose_price_provider(True, False, True), "ebay_browse")
        self.assertEqual(policy.choose_price_provider(False, True, True), "ebay_browse")
        self.assertIsNone(policy.choose_price_provider(False, True, False))

    def test_completeness_uses_explicit_labels_and_checks_negatives_first(self):
        cases = {
            "New/Sealed": "new",
            "Sealed": "new",
            "CIB (Complete In Box)": "complete",
            "Complete in the box": "complete",
            "Box + Game": "complete",
            "Game + Manual": "loose",
            "Loose": "loose",
            "Incomplete": "loose",
            "No Box": "loose",
            "Box not included": "loose",
            "Unknown": "loose",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(self._policy().classify_requested_tier(value), expected)

    def test_requested_tier_wins_even_when_generic_value_is_missing(self):
        self.assertEqual(
            self._policy().select_automated_price({"complete": 31.5, "new": 48}, "complete", None),
            (31.5, "complete", False),
        )

    def test_missing_requested_tier_falls_back_to_same_source_generic(self):
        self.assertEqual(
            self._policy().select_automated_price({"complete": None, "loose": 12.25}, "complete", 12.25),
            (12.25, "generic", True),
        )

    def test_unusable_prices_are_not_selected_or_written(self):
        self.assertEqual(
            self._policy().select_automated_price({"new": 0, "complete": float("nan")}, "new", None),
            (None, None, False),
        )
        self.assertEqual(
            self._policy().select_automated_price({"new": False}, "new", False),
            (None, None, False),
        )


class AutomatedProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from backend import price_automation
        self.policy = price_automation

    async def test_pricecharting_api_uses_requested_tier_even_without_loose(self):
        with patch("backend.price_automation._pricecharting_token", return_value="[REDACTED]"), \
             patch("backend.price_automation._ebay_credentials", return_value=("id", "secret")), \
             patch("backend.price_automation._fetch_pricecharting_api", new=AsyncMock(return_value={
                 "pricecharting_id": "pc-1", "loose_usd": None, "cib_usd": 20, "new_usd": 35,
             })), \
             patch("backend.price_automation.get_eur_rate", new=AsyncMock(return_value=0.9)), \
             patch("backend.price_automation.fetch_ebay_market_price", new=AsyncMock(side_effect=AssertionError("unexpected fallback"))):
            result = await self.policy.fetch_automated_price({
                "title": "Test game", "platform_name": "NES", "item_type": "game", "completeness": "New/Sealed",
            })
        self.assertEqual(result["status"], "priced")
        self.assertEqual(result["provider"], "pricecharting_api")
        self.assertEqual(result["price"], 31.5)
        self.assertEqual(result["used_tier"], "new")
        self.assertIsNone(result["history"][0]["loose_price"])

    async def test_configured_pricecharting_no_result_does_not_cross_fallback_to_ebay(self):
        ebay = AsyncMock(return_value={"market_price": 14.0})
        with patch("backend.price_automation._pricecharting_token", return_value="[REDACTED]"), \
             patch("backend.price_automation._ebay_credentials", return_value=("id", "secret")), \
             patch("backend.price_automation._fetch_pricecharting_api", new=AsyncMock(return_value=None)), \
             patch("backend.price_automation.fetch_ebay_market_price", new=ebay):
            result = await self.policy.fetch_automated_price({"title": "Test", "item_type": "game", "completeness": "CIB"})
        self.assertEqual(result["status"], "no_result")
        ebay.assert_not_awaited()

    async def test_unsupported_pricecharting_type_uses_configured_ebay_and_market_fallback(self):
        ebay = AsyncMock(return_value={
            "market_price": 12.5,
            "loose_price": None,
            "complete_price": None,
            "new_price": None,
        })
        with patch("backend.price_automation._pricecharting_token", return_value="[REDACTED]"), \
             patch("backend.price_automation._ebay_credentials", return_value=("id", "secret")), \
             patch("backend.price_automation.fetch_ebay_market_price", new=ebay):
            result = await self.policy.fetch_automated_price({
                "title": "Test figure", "item_type": "figure", "completeness": "CIB",
            })
        self.assertEqual(result["status"], "priced")
        self.assertEqual(result["provider"], "ebay_browse")
        self.assertEqual(result["price"], 12.5)
        self.assertEqual(result["used_tier"], "generic")
        self.assertEqual(result["history"][0]["source"], "ebay_market")

    async def test_no_configured_provider_never_touches_local_catalog_or_scraper(self):
        with patch("backend.price_automation._pricecharting_token", return_value=None), \
             patch("backend.price_automation._ebay_credentials", return_value=(None, None)), \
             patch("backend.price_automation.fetch_ebay_market_price", new=AsyncMock(side_effect=AssertionError("provider called"))):
            result = await self.policy.fetch_automated_price({"title": "Test", "item_type": "game"})
        self.assertEqual(result["status"], "no_provider")



if __name__ == "__main__":
    unittest.main()
