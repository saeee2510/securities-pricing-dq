# Securities Pricing Data Quality Report

500 securities (300 equities, 80 ETFs, 120 bonds), 60 business days, 3 vendors, 88,987 vendor prices.

## Error detection

- 1,789 injected bad prices; caught 1,716 (recall 95.9%) with 10 false alarms (precision 99.4%)
- decimal: 98.2% caught
- id_swap: 95.8% caught
- spike: 98.9% caught
- stale: 94.3% caught
- Unmapped identifiers: 0

## Golden copy accuracy (within 0.5% of true price)

- Golden copy (checked): 99.96%
- VendorA only, unchecked: 97.72%
- Average of all vendors, unchecked: 96.69%
- Security-days carried forward for review: 2

## Vendor scorecard

| Vendor | Completeness | Equity flag rate | ETF flag rate | Bond flag rate |
|---|---|---|---|---|
| VendorA | 99.0% | 1.62% | 1.60% | 1.90% |
| VendorB | 99.4% | 0.98% | 0.92% | 0.86% |
| VendorC | 97.7% | 3.29% | 3.34% | 2.94% |
