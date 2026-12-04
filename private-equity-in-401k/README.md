# private-equity-in-401k

Supports https://summitward.com/learn/private-equity-in-401k.

`reconstruct.py` (standard library only) works from figures typed in from
Vanguard's October 2025 paper "Private assets in defined contribution plans:
Benefits, risks, and implications" (Figure 3, footnotes 7 and 10), Cambridge
Associates' US Private Equity benchmark statistics at June 30, 2026 (page 3),
AQR's 2026 Capital Market Assumptions, and Vanguard's February 2026 article
"An optimistic but measured outlook for private equity." It computes:

1. Vanguard's Figure 3 balances rebuilt with a constant net return and pay
   growing 3% a year. Vanguard grows pay with the Social Security average
   wage index; the flat 3% is our substitute, and it lands within 1% of all
   four published balances.
2. How the 20%-private gain over the passive fund moves with the wage-growth
   assumption (2%, 3%, 4%).
3. The private sleeve's edge implied by Figure 3. Footnote 7 says the private
   sleeve sits inside an otherwise all-passive glide path, so the portfolio
   return gap divided by the private share is the constant sleeve edge, net of
   fees, that reproduces the gap in this simplified model. Returns are
   published to a tenth of a point, so each gap carries a +/- 0.1 point
   rounding range.
4. Cambridge's pooled horizon returns and published spreads against all three
   of its mPMEs (Russell 3000, Russell 2000, MSCI World/ACWI), and a split of
   the 25-year spread over the global index into the spread over the Russell
   3000 plus the Russell 3000 mPME's lead over the ACWI mPME.
   (4b) The AQR 2026 and Vanguard 2026 forward estimates the guide quotes.
   (4c) The fee identity Delta R = w * Delta r_gross - Delta f with Figure 3's
   fee ranges: the edge the 20% sleeve needs before fees.
5. The change in the age-65 balance for Vanguard's modeled worker at a range
   of sleeve edges, for 10% and 20% private shares (the guide's sensitivity
   table; the guide's calculator is tested against these cells).
6. An illustrative stale-NAV transfer: a fund reports $100, 20% of it in
   private holdings that would sell 10% below their reported value, and 10% of
   holders leave.
7. Reported volatility and same-period beta under AR(1) appraisal smoothing
   with independent true returns: sqrt((1 - theta) / (1 + theta)) and
   1 - theta.

```bash
python3 reconstruct.py
```

Writes `results.json`.

## Output

```
1. Figure 3 reproduced with constant returns and 3% wage growth
   case         return    Vanguard       model   error
   passive        6.9%   1,487,000   1,489,536   0.17%
   active         7.1%   1,541,000   1,556,170   0.98%
   private_10     7.4%   1,649,000   1,662,830   0.84%
   private_20     7.8%   1,812,000   1,818,649   0.37%
   Published gain of the 20% case: 21.9% vs passive, 17.6% vs active

2. Wage-growth sensitivity of the 20%-private gain over passive
   wage growth 2%: +23.3%
   wage growth 3%: +22.1%
   wage growth 4%: +20.9%

3. Sleeve edge implied by Figure 3 (footnote 7: the private sleeve
   sits inside an otherwise all-passive glide path)
   private_10: portfolio gap 0.5% / weight 10% = 5.0% a year (rounding range 4.0% to 6.0%)
   private_20: portfolio gap 0.9% / weight 20% = 4.5% a year (rounding range 4.0% to 5.0%)

4. Cambridge Associates spreads (PE minus Russell 3000 mPME), June 30, 2026
     3y: PE  7.48%  mPME 20.31%  spread -12.82
     5y: PE  7.16%  mPME 12.95%  spread -5.79
    10y: PE 15.01%  mPME 15.38%  spread -0.36
    15y: PE 14.35%  mPME 14.12%  spread +0.23
    20y: PE 12.88%  mPME 11.42%  spread +1.47
    25y: PE 12.77%  mPME 10.48%  spread +2.29
   vs MSCI World/ACWI:
    10y: mPME 13.86%  spread +1.15
    15y: mPME 11.27%  spread +3.09
    20y: mPME  9.50%  spread +3.38
    25y: mPME  9.37%  spread +3.40
   vs Russell 2000:
    10y: mPME 12.20%  spread +2.81
    15y: mPME 11.06%  spread +3.29
    20y: mPME  9.60%  spread +3.28
    25y: mPME  9.60%  spread +3.16
   25y decomposition: PE vs ACWI +3.40 = PE vs Russell 3000 +2.29 + Russell 3000 vs ACWI mPME +1.11

4b. Forward estimates
   AQR 2026 U.S. buyouts (net of fees)   4.2% real
   AQR 2026 U.S. large-cap equity        3.9% real
   AQR 2026 Global equity                4.2% real
   AQR 2026 U.S. small-cap equity        5.1% real
   AQR 2026 U.S. private credit          2.6% real
   AQR 2026 U.S. high yield              2.7% real
   AQR buyout minus U.S. large cap: +0.3 points
   AQR buyout minus global equity: +0.0 points
   Vanguard VCMM Buyout        about   8% nominal
   Vanguard VCMM U.S. equity   about   4% nominal
   Vanguard VCMM Global equity about   5% nominal
   Vanguard buyout minus U.S. equity: about +4 points
   Vanguard buyout minus global equity: about +3 points

4c. Fee identity: Delta R = w * Delta r_gross - Delta f
   20% fund costs 0.24% to 0.59% more than passive; sleeve edge before fees 5.70% to 7.45%

5. Change in the age-65 balance for Vanguard's modeled worker
   (public net return 6.9%; sleeve edge applied to the private share)
   edge (pts)                                          10% sleeve  20% sleeve
   Two points behind (-2.00)                                -4.2%       -8.3%
   Cambridge 10y vs Russell 3000 (-0.36)                    -0.8%       -1.6%
   AQR 2026, buyouts vs global equity (+0.00)                0.0%        0.0%
   AQR 2026, buyouts vs U.S. large cap (+0.30)               0.7%        1.3%
   Cambridge 10y vs MSCI ACWI (+1.15)                        2.5%        5.2%
   Cambridge 25y vs Russell 3000 (+2.29)                     5.1%       10.6%
   Vanguard 2026 vs global equity (approx.) (+3.00)          6.8%       14.1%
   Cambridge 25y vs MSCI ACWI (+3.40)                        7.7%       16.2%
   Vanguard 2026 vs U.S. equity (approx.) (+4.00)            9.2%       19.4%
   Vanguard 20% case (implied) (+4.50)                      10.4%       22.1%

6. Illustrative stale-NAV transfer
   Fund reports $100 with 20% private, and the private holdings would sell 10% below reported value, so the assets are worth $98.00. Leavers holding 10% get $10.00 for a claim worth $9.80; stayers' assets fall from $88.20 to $88.00, a 0.23% loss.

7. AR(1) appraisal smoothing, iid true returns
   theta 0.25: reported volatility 77% of true, same-period beta 75% of true
   theta 0.50: reported volatility 58% of true, same-period beta 50% of true
   theta 0.75: reported volatility 38% of true, same-period beta 25% of true

Wrote results.json
```

## Limits

- Constant returns stand in for the median of Vanguard's 10,000 simulated
  paths, so the rebuild checks the arithmetic, not the capital markets model.
  Medians of compounded returns do not add up linearly across a portfolio's
  parts, and the glide path, volatility drag, correlations and rebalancing
  all move the true hurdle, so 4.5 points is an illustrative hurdle, not a
  decomposition of Vanguard's model. The paper does not say what the sleeve
  holds in Figure 3, what it displaces, or whether its share is fixed.
- The Cambridge spreads compare pooled US private equity funds with stocks;
  the free report gives no buyout-only figures. A target-date sleeve replaces some mix of public
  assets, so its edge against that mix is a different quantity; the guide
  says so wherever the two sit side by side.
- The forward estimates differ in basis: AQR's are real, Vanguard's nominal,
  and Vanguard publishes rounded medians. Only the differences are used.
- The stale-NAV and smoothing figures are illustrations, not estimates of any
  fund.
