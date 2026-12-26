"""Synthetic invoice math used only to demonstrate a reproducible repair."""

def discounted_total(subtotal, discount_percent):
    return round(subtotal * (1 + discount_percent / 100), 2)
