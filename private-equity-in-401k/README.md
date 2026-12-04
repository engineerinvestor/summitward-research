# private-equity-in-401k

Supports https://summitward.com/learn/private-equity-in-401k.

`reconstruct.py` (standard library only) works from figures typed in from
Vanguard's October 2025 paper "Private assets in defined contribution plans:
Benefits, risks, and implications" (Figure 3, footnotes 7 and 10), Cambridge
Associates' US Private Equity benchmark statistics at June 30, 2026, and AQR's
forward-looking private equity estimate (Ilmanen, Chandra and McQuinn, 2020).
It computes:

1. Vanguard's Figure 3 balances rebuilt with a constant net return and pay
   growing 3% a year. Vanguard grows pay with the Social Security average
   wage index; the flat 3% is our substitute, and it lands within 1% of all
   four published balances.
2. How the 20%-private gain over the passive fund moves with the wage-growth
   assumption (2%, 3%, 4%).
3. The private sleeve's edge implied by Figure 3. Footnote 7 says the private
   sleeve sits inside an otherwise all-passive glide path, so the portfolio
   return gap divided by the private share is the sleeve's edge over the
   public assets it replaces, net of fees. Returns are published to a tenth of
   a point, so each gap carries a +/- 0.1 point rounding range.
4. Cambridge's pooled horizon returns and published spreads against the
   Russell 3000 mPME.
5. The change in the age-65 balance for Vanguard's modeled worker at a range
   of sleeve edges, for 10% and 20% private shares (the guide's sensitivity
   table; the guide's calculator is tested against these cells).
6. An illustrative stale-NAV transfer: a fund reports $100 of assets worth
   $95 and 10% of holders leave.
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

5. Change in the age-65 balance for Vanguard's modeled worker
   (public net return 6.9%; sleeve edge applied to the private share)
   edge (pts)                        10% sleeve  20% sleeve
   Two points behind (-2.00)              -4.2%       -8.3%
   Cambridge 10-year spread (-0.36)       -0.8%       -1.6%
   Zero edge (+0.00)                       0.0%        0.0%
   AQR forward estimate (+0.80)            1.8%        3.6%
   Cambridge 20-year spread (+1.47)        3.3%        6.7%
   Cambridge 25-year spread (+2.29)        5.1%       10.6%
   Vanguard 20% case (implied) (+4.50)       10.4%       22.1%

6. Illustrative stale-NAV transfer
   Fund reports $100, assets worth $95. Leavers holding 10% get $10.00 for a claim worth $9.50; stayers' assets fall from $85.50 to $85.00, a 0.58% loss.

7. AR(1) appraisal smoothing, iid true returns
   theta 0.25: reported volatility 77% of true, same-period beta 75% of true
   theta 0.50: reported volatility 58% of true, same-period beta 50% of true
   theta 0.75: reported volatility 38% of true, same-period beta 25% of true

Wrote results.json
```

## Limits

- Constant returns stand in for the median of Vanguard's 10,000 simulated
  paths, so the rebuild checks the arithmetic, not the capital markets model.
- The Cambridge spreads compare private equity with stocks. A target-date
  sleeve replaces a mix of stocks and bonds, so its edge against that mix is
  a different quantity; the guide says so wherever the two sit side by side.
- The stale-NAV and smoothing figures are illustrations, not estimates of any
  fund.
