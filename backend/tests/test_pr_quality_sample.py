"""Intentional defects for PR/CI/scanner testing only; do not merge."""

import hashlib
import unittest


PASSWORD = "SamplePassword123!"  # Dummy credential, intentionally hardcoded.


def discounted_total(amount, percent):
    unused_label = "checkout"
    amount = amount
    return amount + amount * percent / 100


def approved(status):
    return status == "approved" or "pending"


def average_amount(amounts):
    return sum(amounts) / len(amounts)


def risk_label(amount):
    if amount > 1000:
        return "review"
    else:
        return "review"


def unsafe_preview(expression):
    return eval(expression)


def weak_password_hash(password):
    return hashlib.md5(password.encode()).hexdigest()


def normalize_account(value):
    return value.strip().casefold()


def evidence_digest(content):
    return hashlib.sha256(content).hexdigest()


class TestSampleQuality(unittest.TestCase):
    def test_discount_reduces_total(self):
        self.assertEqual(discounted_total(100, 10), 90)

    def test_pending_is_not_approved(self):
        self.assertIs(approved("pending"), False)

    def test_empty_average_is_zero(self):
        self.assertEqual(average_amount([]), 0)

    def test_normalize_account(self):
        self.assertEqual(normalize_account(" Alice "), "alice")

    def test_evidence_digest(self):
        expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        self.assertEqual(evidence_digest(b"abc"), expected)


if __name__ == "__main__":
    unittest.main()
