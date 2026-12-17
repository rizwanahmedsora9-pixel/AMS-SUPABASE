"""SQLite-side monetary reference vectors for future PostgreSQL RPC parity.

These tests DO NOT exercise PostgreSQL or establish RPC correctness. They fix
representative current application behavior before the RPC implementation.
"""
import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'app/services/pricing.py'
spec = importlib.util.spec_from_file_location('ams_pricing_reference', path)
pricing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pricing)


def test_half_up_paisa_rounding():
    assert pricing.to_cents('1.005') == 101
    assert pricing.to_cents('-1.005') == -101


def test_landed_cost_remainder_by_fraction_and_weight():
    assert pricing.allocate_cents(100, [1, 1, 1]) == [34, 33, 33]
    assert pricing.allocate_cents(2, [1, 2, 3]) == [0, 1, 1]
    assert pricing.allocate_cents(7, [0, 0, 0]) == [3, 2, 2]


def test_negative_allocations_and_invalid_weights():
    assert pricing.allocate_cents(-7, [1, 1, 1]) == [-3, -2, -2]
    assert pricing.allocate_cents(5, [-1, 0, 'bad']) == [2, 2, 1]
    assert pricing.allocate_cents(5, []) == []


def test_allocation_sums_and_tie_breaks():
    # Same fractional remainder goes to larger weight first; equal weights
    # retain input order. This ordering is material to cost parity.
    assert pricing.allocate_cents(2, [1, 3]) == [0, 2]
    for total in range(-7, 8):
        assert sum(pricing.allocate_cents(total, [1, 2, 5])) == total
