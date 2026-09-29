"""
Unit tests for sample calculator module using unittest
"""

import unittest
from calculator import compute_totals, process_large_dataset


class TestCalculator(unittest.TestCase):

    def test_compute_totals(self):
        self.assertEqual(compute_totals([1, 2, 3]), 12)
        self.assertEqual(compute_totals([]), 0)

    def test_process_large_dataset(self):
        res = process_large_dataset()
        self.assertEqual(res, 9999900000)


if __name__ == "__main__":
    unittest.main()
