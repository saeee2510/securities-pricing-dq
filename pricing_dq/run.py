"""Runs the pipeline and writes output/report.md plus CSVs.

Run: python -m pricing_dq.run
"""
import pandas as pd

from . import checks, generate, golden


def main():
    master = generate.securities()
    truth = generate.true_prices(master)
    dates = sorted(truth.date.unique())
    feeds, error_log = generate.vendor_feeds(master, truth)

    mapped, unmapped = checks.map_identifiers(feeds, master)
    checked = checks.run_checks(mapped)
    gold = golden.golden_copy(checked, master, dates)

    bad = checked.label != ""
    tp, fp, fn = int((checked.flagged & bad).sum()), int((checked.flagged & ~bad).sum()), int((~checked.flagged & bad).sum())
    by_type = checked[bad].groupby("label").flagged.mean()

    # baselines: trust one vendor blindly, or average all vendors without checks
    raw_a = checked[checked.vendor == "VendorA"].drop_duplicates(["security_id", "date"])[["security_id", "date", "price"]]
    raw_avg = checked.groupby(["security_id", "date"]).price.mean().reset_index()
    acc = {"Golden copy (checked)": golden.accuracy(gold, truth),
           "VendorA only, unchecked": golden.accuracy(raw_a, truth),
           "Average of all vendors, unchecked": golden.accuracy(raw_avg, truth)}

    comp = checks.completeness(mapped, master, dates)
    score = checked.groupby(["vendor", "asset_class"]).flagged.mean().unstack().round(4)
    review = int(gold.needs_review.sum())

    checked.to_csv("output/checked_prices.csv", index=False)
    gold.to_csv("output/golden_copy.csv", index=False)

    lines = ["# Securities Pricing Data Quality Report", "",
             f"{len(master)} securities ({(master.asset_class=='equity').sum()} equities, "
             f"{(master.asset_class=='etf').sum()} ETFs, {(master.asset_class=='bond').sum()} bonds), "
             f"{len(dates)} business days, 3 vendors, {len(feeds):,} vendor prices.", "",
             "## Error detection", "",
             f"- {tp + fn:,} injected bad prices; caught {tp:,} (recall {tp/(tp+fn):.1%}) "
             f"with {fp} false alarms (precision {tp/(tp+fp):.1%})"]
    lines += [f"- {k}: {v:.1%} caught" for k, v in by_type.items()]
    lines += [f"- Unmapped identifiers: {len(unmapped)}", "",
              "## Golden copy accuracy (within 0.5% of true price)", ""]
    lines += [f"- {k}: {v:.2%}" for k, v in acc.items()]
    lines += [f"- Security-days carried forward for review: {review}", "",
              "## Vendor scorecard", "", "| Vendor | Completeness | Equity flag rate | ETF flag rate | Bond flag rate |",
              "|---|---|---|---|---|"]
    for v in comp.index:
        lines.append(f"| {v} | {comp[v]:.1%} | {score.loc[v,'equity']:.2%} | {score.loc[v,'etf']:.2%} | {score.loc[v,'bond']:.2%} |")
    open("output/report.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
