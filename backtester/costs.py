"""What a trade costs, in price, and so in R.

Candles are bid prices and stops sit at chart prices (rule 5.2: spread is handled here, not by moving the
stop). So gross R is measured on the chart, and net R = gross R - cost in price / stop distance, the
formula in playbook section 6.3.
"""

from __future__ import annotations

from .data import Pair

COMMISSION_PER_LOT = 4.0  # dollars, round turn


def commission_in_price(pair: Pair, price: float, per_lot: float = COMMISSION_PER_LOT) -> float:
    """The price move that earns `per_lot` dollars on one lot.

    Quoted in dollars (EURUSD, XAUUSD): dollars / units. Dollar first (USDJPY, USDCAD): the profit is in
    the other currency, so dollars are converted at the price: dollars x price / units.
    """
    if pair.name.endswith("USD"):
        return per_lot / pair.contract_size
    if pair.name.startswith("USD"):
        return per_lot * price / pair.contract_size
    raise ValueError(f"{pair.name}: no dollar in the pair; commission needs another rate")


def cost_in_price(pair: Pair, price: float, spread_pips: float | None = None, slippage_pips: float = 0.0,
                  per_lot: float = COMMISSION_PER_LOT, multiplier: float = 1.0) -> float:
    """Spread + commission + slippage for one whole trade. `multiplier` 2 is the stress test."""
    spread = pair.spread_pips if spread_pips is None else spread_pips
    return multiplier * ((spread + slippage_pips) * pair.pip + commission_in_price(pair, price, per_lot))


def net_r(gross_r: float, cost: float, risk: float) -> float:
    return gross_r - cost / risk
