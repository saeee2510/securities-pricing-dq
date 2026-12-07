"""Maps vendor identifiers to the security master, then runs data quality checks on every price."""
import numpy as np
import pandas as pd

from .generate import VENDORS

TOLERANCE = {"equity": 0.02, "etf": 0.015, "bond": 0.01}   # allowed gap vs other vendors
JUMP = {"equity": 0.12, "etf": 0.08, "bond": 0.04}          # allowed day-over-day move


def map_identifiers(feeds, master):
    """Translates each vendor's identifier (ticker, ISIN, CUSIP) to the internal security_id."""
    parts = []
    for vendor, id_col in VENDORS.items():
        f = feeds[feeds.vendor == vendor].merge(
            master[[id_col, "security_id", "asset_class"]], left_on="vendor_id", right_on=id_col, how="left")
        parts.append(f.drop(columns=[id_col]))
    mapped = pd.concat(parts, ignore_index=True)
    unmapped = mapped[mapped.security_id.isna()]
    return mapped.dropna(subset=["security_id"]), unmapped


def run_checks(prices):
    """Adds one boolean column per check, plus `flagged` (any check failed)."""
    p = prices.sort_values(["vendor", "security_id", "date"]).copy()
    # consensus: median price across vendors for the same security and day
    p["consensus"] = p.groupby(["security_id", "date"]).price.transform("median")
    p["n_vendors"] = p.groupby(["security_id", "date"]).price.transform("size")
    tol = p.asset_class.map(TOLERANCE)
    p["deviation"] = (p.price / p.consensus - 1).abs()

    prev = p.groupby(["vendor", "security_id"]).price.shift(1)
    prev_cons = p.groupby(["vendor", "security_id"]).consensus.shift(1)
    # stale: exact same price as the day before while the market (consensus) moved
    p["chk_stale"] = (p.price == prev) & ((p.consensus / prev_cons - 1).abs() > 1e-6)
    # cross-vendor: too far from what other vendors report (needs 3 vendors to know who is wrong)
    p["chk_cross_vendor"] = (p.n_vendors >= 3) & (p.deviation > tol)
    # jump: big move vs yesterday's consensus that today's market doesn't confirm
    # (compared with yesterday's consensus, not the vendor's own price, so the day a bad
    #  price is corrected isn't flagged as a second jump)
    ret = (p.price / prev_cons - 1).abs()
    cons_ret = (p.consensus / prev_cons - 1).abs()
    p["chk_jump"] = (ret > p.asset_class.map(JUMP)) & (cons_ret < p.asset_class.map(JUMP) / 2)
    # duplicate: a vendor sent two prices for one security-day (often a mapping error)
    dup = p.duplicated(["vendor", "security_id", "date"], keep=False)
    p["chk_duplicate"] = dup & (p.deviation > tol)
    p["flagged"] = p[["chk_stale", "chk_cross_vendor", "chk_jump", "chk_duplicate"]].any(axis=1)
    return p


def completeness(prices, master, dates):
    """Share of expected security-days each vendor actually delivered."""
    expected = len(master) * len(dates)
    got = prices.drop_duplicates(["vendor", "security_id", "date"]).groupby("vendor").size()
    return (got / expected).rename("completeness")
