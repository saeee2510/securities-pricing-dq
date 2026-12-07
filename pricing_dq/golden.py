"""Builds one trusted 'golden copy' price per security per day from the checked vendor prices."""
import pandas as pd

# preferred vendor order by asset class (e.g., VendorB is the bond specialist)
PRIORITY = {"equity": ["VendorA", "VendorB", "VendorC"],
            "etf": ["VendorA", "VendorB", "VendorC"],
            "bond": ["VendorB", "VendorC", "VendorA"]}


def golden_copy(checked, master, dates):
    """Rule: take the highest-priority vendor whose price passed every check; if none passed,
    carry forward the previous golden price and mark it for review."""
    ok = checked[~checked.flagged].drop_duplicates(["vendor", "security_id", "date"])
    rank = {(cls, v): i for cls, vs in PRIORITY.items() for i, v in enumerate(vs)}
    ok = ok.assign(rank=[rank[(c, v)] for c, v in zip(ok.asset_class, ok.vendor)])
    best = ok.sort_values("rank").drop_duplicates(["security_id", "date"])
    grid = pd.MultiIndex.from_product([master.security_id, dates], names=["security_id", "date"]).to_frame(index=False)
    g = grid.merge(best[["security_id", "date", "vendor", "price"]], how="left").sort_values(["security_id", "date"])
    g["source"] = g.vendor.fillna("carried_forward")
    g["price"] = g.groupby("security_id").price.ffill()
    g["needs_review"] = g.source == "carried_forward"
    return g.drop(columns="vendor")


def accuracy(prices, truth, tolerance=0.005):
    """Share of security-days whose price is within `tolerance` of the true price."""
    j = truth.merge(prices, on=["security_id", "date"], how="left")
    return float(((j.price / j.true_price - 1).abs() <= tolerance).mean())
