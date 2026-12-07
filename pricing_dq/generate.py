"""
Simulates a securities master and daily end-of-day price feeds from three vendors.
Each vendor identifies securities differently (ticker, ISIN, CUSIP) and makes realistic
errors at its own rates. Every injected error is labeled so checks can be measured.
All data is synthetic.
"""
import numpy as np
import pandas as pd

VENDORS = {"VendorA": "ticker", "VendorB": "isin", "VendorC": "cusip"}
# per-vendor probability of each error type on a given security-day
ERROR_RATES = {
    "VendorA": {"stale": 0.010, "spike": 0.004, "decimal": 0.002, "missing": 0.010, "id_swap": 0.001},
    "VendorB": {"stale": 0.004, "spike": 0.002, "decimal": 0.001, "missing": 0.004, "id_swap": 0.002},
    "VendorC": {"stale": 0.020, "spike": 0.006, "decimal": 0.004, "missing": 0.020, "id_swap": 0.003},
}
VOL = {"equity": 0.018, "etf": 0.010, "bond": 0.003}


def securities(n_equity=300, n_etf=80, n_bond=120, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for cls, n in [("equity", n_equity), ("etf", n_etf), ("bond", n_bond)]:
        for _ in range(n):
            i = len(rows)
            cusip = f"{rng.integers(10**8, 10**9)}"
            rows.append({"security_id": f"S{i:04d}", "asset_class": cls,
                         "ticker": f"T{i:04d}", "cusip": cusip, "isin": f"US{cusip}0",
                         "start_price": float(rng.uniform(10, 400)) if cls != "bond" else float(rng.uniform(90, 110))})
    return pd.DataFrame(rows)


def true_prices(master, days=60, seed=5):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2026-09-01", periods=days)
    out = []
    for s in master.itertuples():
        rets = rng.normal(0, VOL[s.asset_class], days)
        path = s.start_price * np.exp(np.cumsum(rets))
        out.append(pd.DataFrame({"date": dates, "security_id": s.security_id, "true_price": path}))
    return pd.concat(out, ignore_index=True)


def vendor_feeds(master, truth, seed=9):
    """Returns (feeds, errors): feeds are what vendors send; errors label every injected problem."""
    rng = np.random.default_rng(seed)
    m = master.set_index("security_id")
    feeds, errors = [], []
    for vendor, id_col in VENDORS.items():
        rates = ERROR_RATES[vendor]
        df = truth.copy()
        # normal vendor noise: small timing/quote differences
        df["price"] = df.true_price * np.exp(rng.normal(0, 0.0005, len(df)))
        df["error"] = ""
        df = df.sort_values(["security_id", "date"]).reset_index(drop=True)
        r = rng.random(len(df))
        cum = 0.0
        for kind in ["stale", "spike", "decimal", "missing", "id_swap"]:
            hit = (r >= cum) & (r < cum + rates[kind]) & (df.error == "")
            cum += rates[kind]
            df.loc[hit, "error"] = kind
        # apply errors
        prev = df.groupby("security_id").price.shift(1)
        stale = (df.error == "stale") & prev.notna()
        df.loc[stale, "price"] = prev[stale]
        df.loc[(df.error == "stale") & prev.isna(), "error"] = ""
        spike = df.error == "spike"
        df.loc[spike, "price"] *= 1 + rng.choice([-1, 1], spike.sum()) * rng.uniform(0.15, 0.40, spike.sum())
        dec = df.error == "decimal"
        df.loc[dec, "price"] *= rng.choice([100.0, 0.01], dec.sum())
        df["security_id_reported"] = pd.Series([None] * len(df), dtype=object)
        swap = df.index[df.error == "id_swap"]
        other = rng.choice(len(master), len(swap))
        df.loc[swap, "security_id_reported"] = master.security_id.iloc[other].to_numpy()
        df["security_id_reported"] = df["security_id_reported"].fillna(df.security_id)
        # label each error on the security whose record actually shows the bad price
        lab = df.loc[df.error != ""].copy()
        lab["security_id"] = np.where(lab.error == "id_swap", lab.security_id_reported, lab.security_id)
        errors.append(lab[["date", "security_id", "error"]].assign(vendor=vendor))
        df = df[df.error != "missing"]
        # vendors report their own identifier, for the security they *claim* the price belongs to
        df["vendor_id"] = df.security_id_reported.map(m[id_col])
        # `label` is the injected error (empty if clean); used only to evaluate checks
        feeds.append(pd.DataFrame({"date": df.date, "vendor": vendor, "vendor_id": df.vendor_id,
                                   "price": df.price.round(4), "label": df.error}))
    return pd.concat(feeds, ignore_index=True), pd.concat(errors, ignore_index=True)
