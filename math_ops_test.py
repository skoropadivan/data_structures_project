#!/usr/bin/env python3

import unittest
from math_ops import MathOps

class TestMathOperations(unittest.TestCase):

    def test_add(self):
        mo = MathOps()
        self.assertEqual(mo.add(2, 3), 5)
        self.assertEqual(mo.add(-1, 1), 0)
        self.assertEqual(mo.add(100, -69), 31)

    def test_subtract(self):
        mo = MathOps()
        self.assertEqual(mo.subtract(0, -1), 1)
        self.assertEqual(mo.subtract(1, 1), 0)
        self.assertEqual(mo.subtract(3, 2), 1)

    def test_multiply(self):
        mo = MathOps()
        self.assertEqual(mo.multiply(3, 21), 63)
        self.assertEqual(mo.multiply(0, 14), 0)
        self.assertEqual(mo.multiply(-2, 2), -4)

    def test_divide(self):
        mo = MathOps()
        self.assertEqual(mo.divide(10, 2), 5)
        self.assertEqual(mo.divide(5, 2), 2.5)

        with self.assertRaises(ValueError):
            mo.divide(10, 0)

if __name__ == "__main__":
    unittest.main()
