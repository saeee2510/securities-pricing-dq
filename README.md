# Securities Pricing Data Quality

A pricing data quality pipeline for a simulated securities master: it maps three vendors' identifiers to one master, checks every end-of-day price, builds a trusted golden copy price per security per day, and scores each vendor.

All data is synthetic: 500 securities (300 equities, 80 ETFs, 120 bonds) over 60 business days, priced by three vendors that each identify securities differently (ticker, ISIN, CUSIP). Each vendor makes realistic errors at its own rate: stale prices, fat-finger spikes, decimal shifts, missing prices, and prices filed under the wrong security. Every error is labeled, so each check can be measured.

## Results

| | |
|---|---|
| Bad prices caught | 1,716 of 1,789 (95.9% recall) with 10 false alarms (99.4% precision) |
| By error type | decimal shifts 98.2%, spikes 98.9%, wrong-security prices 95.8%, stale prices 94.3% |
| Golden copy accuracy | 99.96% of security-days within 0.5% of the true price |
| Unchecked baselines | 97.72% trusting one vendor, 96.69% averaging all vendors |

Full output, including the vendor scorecard: `output/report.md`.

## How it works

**Identifier mapping (`checks.map_identifiers`).** Each vendor's ticker, ISIN or CUSIP is translated to the internal security ID. Anything that doesn't map is reported, not silently dropped.

**Checks (`checks.run_checks`).** Every price is compared with the median of all vendors for that security and day.
- **Cross-vendor:** too far from the other vendors (2% for equities, 1.5% for ETFs, 1% for bonds).
- **Stale:** exactly the same price as the day before while the market moved.
- **Jump:** a big move against yesterday's consensus that today's market doesn't confirm. Comparing with yesterday's consensus, rather than the vendor's own price, keeps the day a bad price gets corrected from being flagged as a second jump; that one change cut false alarms from 644 to 10.
- **Duplicate:** two prices from one vendor for the same security and day, usually a mapping error.

**Golden copy (`golden.py`).** For each security and day, take the highest-priority vendor whose price passed every check (Vendor B first for bonds, Vendor A first for equities and ETFs). If none passed, carry the previous golden price forward and mark it for review.

**Vendor scorecard.** Completeness and flag rate by vendor and asset class, so weak feeds are visible.

## Run

```bash
pip install -r requirements.txt
python -m pricing_dq.run
python -m unittest discover -s tests -t .
```

## Limitations

- Prices and errors are simulated; real vendor feeds have more formats, corporate actions and timing differences.
- Checks rely on having three vendors; with one or two, cross-vendor checks can't tell which vendor is wrong.
- Thresholds were set by hand for this data, not tuned on real history.
# securities-pricing-dq
