# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        tests/test_cost_model.py
# Description: Unit tests for src/cost_model.py (hand-computed ₱/ton).
# Group members: Feevol Into
# ==============================================================

import unittest

from src.cost_model import cost_per_ton
from src.data_loader import CostConfig


class TestCostPerTon(unittest.TestCase):
    def setUp(self):
        self.config = CostConfig(diesel_price_php_per_liter=70.0, truck_km_per_liter=3.5,
                                 other_cost_php_per_km=25.0, payload_tons=15.0)

    def test_hand_computed_example(self):
        # 70 / 3.5 = 20 ₱/km fuel; + 25 = 45 ₱/km; × 100 km = 4500; ÷ 15 t = 300.00
        self.assertEqual(cost_per_ton(100, self.config), 300.00)

    def test_rounds_to_two_decimals(self):
        # 60 / 3.5 + 25 = 42.142857...; × 55 ÷ 15 = 154.5238... -> 154.52
        config = CostConfig(60.0, 3.5, 25.0, 15.0)
        self.assertEqual(cost_per_ton(55, config), 154.52)

    def test_non_positive_inputs_raise(self):
        with self.assertRaises(ValueError):
            cost_per_ton(0, self.config)
        with self.assertRaises(ValueError):
            cost_per_ton(-5, self.config)
        with self.assertRaises(ValueError):
            cost_per_ton(10, CostConfig(70.0, 3.5, 25.0, 0.0))
        with self.assertRaises(ValueError):
            cost_per_ton(10, CostConfig(-1.0, 3.5, 25.0, 15.0))


if __name__ == "__main__":
    unittest.main()
