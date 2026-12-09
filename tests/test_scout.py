import json
import unittest
from pathlib import Path

from scout.report import build_report
from scout.scoring import normalize_pool, rank_pools, score_pool

SAMPLE = Path(__file__).parent.parent / "data" / "sample_pools.json"


def pool(**over):
    base = {"name": "TEST / SOL", "pool_address": "P", "mint": "M",
            "price_usd": 0.01, "fdv_usd": 500_000, "market_cap_usd": 400_000,
            "reserve_usd": 120_000, "volume_h24_usd": 200_000,
            "price_change_h1": 2.0, "price_change_h6": 10.0,
            "price_change_h24": 40.0, "buys_h24": 800, "sells_h24": 500,
            "buyers_h24": 600, "sellers_h24": 400,
            "pool_created_at": "2026-12-01T00:00:00Z"}
    base.update(over)
    return base


class TestScoring(unittest.TestCase):
    def test_healthy_pool_scores_high(self):
        r = score_pool(pool())
        self.assertGreaterEqual(r["score"], 65)
        self.assertEqual(r["risk_flags"], [])

    def test_rug_like_pool_scores_low_and_flagged(self):
        r = score_pool(pool(reserve_usd=800, fdv_usd=9_000, buyers_h24=3,
                            price_change_h24=900, volume_h24_usd=500))
        self.assertLess(r["score"], 45)
        self.assertGreaterEqual(len(r["risk_flags"]), 3)

    def test_score_bounds(self):
        for over in ({}, {"reserve_usd": 10**9, "volume_h24_usd": 10**9},
                     {"reserve_usd": 0, "volume_h24_usd": 0, "fdv_usd": 0}):
            s = score_pool(pool(**over))["score"]
            self.assertTrue(0 <= s <= 100)

    def test_every_factor_explained(self):
        r = score_pool(pool())
        self.assertEqual(len(r["factors"]), 5)
        for f in r["factors"]:
            self.assertTrue(f["reason"])
            self.assertLessEqual(f["points"], f["max"] + 0.01)

    def test_parabolic_penalized_vs_steady(self):
        steady = score_pool(pool(price_change_h24=50))["score"]
        parabolic = score_pool(pool(price_change_h24=800))["score"]
        self.assertGreater(steady, parabolic)


class TestPipeline(unittest.TestCase):
    def test_sample_data_ranks(self):
        raw = json.loads(SAMPLE.read_text())["data"]
        ranked = rank_pools(raw, top=10)
        self.assertTrue(ranked)
        scores = [t["score"] for t in ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for t in ranked:
            self.assertTrue(t["mint"])

    def test_normalize_extracts_mint(self):
        raw = json.loads(SAMPLE.read_text())["data"][0]
        p = normalize_pool(raw)
        self.assertNotIn("_", p["mint"])
        self.assertGreater(len(p["mint"]), 30)

    def test_report_format(self):
        raw = json.loads(SAMPLE.read_text())["data"]
        report = build_report(rank_pools(raw), "test")
        self.assertIn("LongTail Scout", report)
        self.assertIn("CoinGecko", report)
        self.assertIn("not financial advice", report)


if __name__ == "__main__":
    unittest.main()
