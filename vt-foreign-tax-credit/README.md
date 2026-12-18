# vt-foreign-tax-credit

Supports https://summitward.com/learn/vt-foreign-tax-credit.

Standard library only.

```bash
python3 vt_ftc.py      # prints every figure the guide quotes, writes vt_ftc.json
```

## What it computes

**The pair's yearly edge over VT in a taxable account,** per dollar held at
VT's weights:

    foreign tax passed through   F = w * y * f
    net value of the credit        = F * (u - t_g)
    fee gap                        = e_VT - [(1 - w) e_VTI + w e_VXUS]

`w` is VT's non-U.S. share, `y` VXUS's cash dividend yield, `f` VXUS's foreign
tax as a share of cash dividends, `u` the share of the credit usable this
year, and `t_g` the tax rate on the extra dividend income the pass-through adds
(26 CFR 1.853-2: the shareholder reports the foreign tax as income, then
claims it). A VT holder reports dividends already net of the withholding, so
what VT gives up is the credit less that tax.

**Sell now or keep,** for a VT position worth `V` with basis `B`, growth `g`
for both choices and gains rate `t`:

    keep(n) = V (1+g)^n - T [V (1+g)^n - B]
    sell(n) = P_n - T (P_n - basis_n)

Selling starts at `S = V - t (V - B)` with basis `S`. Each year the position
grows by `g` plus the fee gap, which is unrealized gain, and the year's net
credit (credit times the position's value at the start of the year) is a
smaller tax bill, reinvested at full basis. `T = t` when the remaining gain is
taxed at the end and `T = 0` for a step-up at death or a gift to charity. New money goes to the pair either way,
so it drops out. The break-even year is the first year `sell >= keep`.

**How far U.S. stocks would have to lag** for VT's U.S. weight to fall from
`s` to a target `s'`: U.S. growth over non-U.S. growth of
`[s'/(1-s')] / [s/(1-s)]`.

The cases at the end of `main()` are the ones `web/src/lib/vt-switch-math.test.ts`
pins on the site, so the guide's calculator and this script agree.

## Output (run December 18, 2026)

| Item | Value |
|---|---|
| VXUS trailing yield, 2026 distributions over the Dec 17, 2026 close | 2.74% |
| VT non-U.S. share, Nov 30, 2026 | 37.06% |
| Foreign tax passed through, per $100k at VT's weights | $72 (7.2 bp) |
| Credit after a 20% tax on the gross-up | $58 (5.8 bp) |
| Fee gap, VT 0.06% vs. the pair at VT's weights | $23 (2.3 bp) |
| Total edge | $80 (8.0 bp) |
| Range, foreign tax 5.94% to 8.52% and gross-up tax 0% to 40% | 5.9 to 10.9 bp |
| Total edge with 75% / 50% of the credit used this year | 6.2 / 4.4 bp |
| No credit used and no tax on the gross-up (fees only) | 2.3 bp |
| U.S. growth relative to non-U.S. for VT to reach 52.4% U.S. | 0.648 |
| Same, to reach 50% U.S. | 0.589 |

Break-even years for selling, 15% gains rate, 6% growth, 5.77 bp of credit
and 2.26 bp of fees:

| Gain, % of value | Taxed at the end | Never taxed |
|---|---|---|
| 5% | 1 | 10 |
| 10% | 2 | 20 |
| 15% | 19 | 31 |
| 20% | 33 | 41 |
| 25% | 45 | 51 |
| 50% | over 100 | over 100 |

The largest gain that pays back within ten years when taxed at the end is
12% of value at a 15% gains rate, 10% at 18.8% (with NIIT) and 8% at 23.8%.

The total edge assumes the whole credit is used each year. When the Form 1116
limit binds or federal tax is small, less of it is used that year; unused
credit carries back one year and forward ten, so the partial-use rows
understate its eventual value. The range is a sensitivity over the inputs
shown, not a confidence interval.

VT's history: designations for fiscal 2008 to 2018, none for 2019, 2020 and
2022 to 2025. Fiscal 2021 is printed separately as unresolved (the annual
report designates $32.3 million; Vanguard's tax-year 2021 table omits VT).

## Data and sources (read December 2026)

- **Expense ratios:** Vanguard summary prospectuses, VT (sp3141) and VXUS
  (sp3369) dated February 27, 2026, VTI (sp970) dated April 28, 2026. VT went
  from 0.07% to 0.06% and VXUS from 0.08% to 0.05% on February 3, 2025.
- **VT weights:** Vanguard VT advisor product page, November 30, 2026.
- **VXUS distributions:** Vanguard distribution history; closing price
  $78.53 on December 17, 2026.
- **VXUS foreign tax by tax year:** Vanguard, "Foreign tax credit information
  for eligible Vanguard funds," 2021 to 2025 (column 3, applied to ordinary
  cash dividends); 2015, 2017, 2018 and 2020 from the older per-share format.
  2016 and 2019 were not found.
- **VT history:** "Special tax information" and "Market Diversification"
  sections of VT's annual reports (Vanguard International Equity Index Funds,
  EDGAR CIK 857489), fiscal years ending October 31. VT designated foreign
  taxes in every fiscal year from 2008 to 2018 and none in 2019, 2020 and 2022
  to 2025. Fiscal 2021 is unresolved: the annual report designates $32.3
  million, but Vanguard's tax-year 2021 table does not list VT. On the
  schedule-of-investments basis VT was 54.6% U.S. at the end of fiscal 2018
  and 54.7% a year later, so the weight alone does not explain why the
  pass-through stopped. The 52.4% target assumes foreign-incorporated
  companies in the U.S. sleeve stay near the 2.4% of net assets they were in
  fiscal 2018 (Medtronic, Accenture, Chubb and others).
