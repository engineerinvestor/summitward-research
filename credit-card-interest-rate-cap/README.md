# credit-card-interest-rate-cap

Supports https://summitward.com/learn/credit-card-interest-rate-cap.

Standard library only.

```bash
python3 breakeven.py 4.14                  # funding rate in percent
python3 export_site_json.py 4.14 2026-12-10 out.json
```

## breakeven.py: the yield a card lender needs, by FICO band

Inputs are in `data/sr1143_table2_borrowers.csv`, transcribed from Table 2
Panel A of Drechsler, Jung, Peng, Supera and Zhou, "Credit Card Banking"
(New York Fed Staff Report 1143, revised August 2026; also NBER Working
Paper 35607). That panel covers revolving accounts at the 20 largest card
banks, originated 2015 to 2017 and followed to December 2023 in FR Y-14M
data. Every figure is a percent of lifetime average daily balance.

For each band the script computes

    needed = funding + charge_offs + opex * (1 - opex_cut)
             - (interchange - rewards * rewards_kept)
             - fees_offset
             + required_return

where `fees_offset` is the band's fee income when fees sit outside the cap
and zero when the cap counts them (S.381 caps the rate "inclusive of all
finance charges"). A band clears a cap when `needed <= cap`. The script
reports the lowest band that clears and the share of borrower balances in
the bands that clear, for caps of 10%, 15% and 18%. It also reports the
lowest band from which every higher band clears (`every_band_from`) and that
run's share (`share_from`), which the guide's table quotes. The two differ
when a band clears below one that fails: at a 15% cap with a 1.5% return, 660
clears and 680 does not, so the run starts at 700.

| Scenario (funding 4.14%, Dec 10, 2026) | Every band from, at 10% | Share of balances |
|---|---|---|
| Zero profit, rewards kept | 780 | 18.2% |
| 1.5% pre-tax return, rewards kept | 820 | 5.7% |
| 1.5% return, no rewards | 760 | 27.6% |
| 1.5% return, no rewards, operating costs cut 25% | 740 | 39.3% |
| Zero profit, no rewards, operating costs cut 25% | 700 | 67.4% |
| 1.5% return, every fee inside the cap | none | 0% |

Every row but the last leaves fees outside the cap. S.381 counts finance
charges, which under Regulation Z (12 CFR 1026.4) include balance-transfer and
cash-advance fees but not late, over-limit or annual fees. Those fees are at
most 17.9% of fee income ($5.6B of $31.3B in 2024, CFPB); counting that share
inside the cap in every band moves the zero-profit line at 10% from 780 to
800 (11.0%) and the no-rewards, opex-cut, zero-profit line from 700 to 720
(52.8%). The bill sits much closer to the fees-outside rows than to the last
row, which is a lower bound.

### Loss sensitivity

The paper's charge-offs come from 2015 to 2023, when card losses ran low.
`loss_multipliers()` reads `data/fed_history_quarterly.csv` (all-bank card
charge-off rate, seasonally adjusted): the 2015Q1-2023Q4 average is 3.13%,
the last four quarters (2025Q4-2026Q3) 3.84% (1.23x), 2024 4.55% (1.46x), and
the 2009Q4 peak 3.37x. Scaling every band's charge-offs by those ratios:

| Losses | 10% cap, zero profit | 18% cap, 1.5% return |
|---|---|---|
| 2015-2023 average | 780+ (18.2%) | all |
| Past four quarters, 1.23x | 800+ (11.0%) | 640+ (96.0%) |
| 2024, 1.46x | 820+ (5.7%) | 700+ (67.4%) |
| Doubled | 840+ (2.3%) | 760+ (27.6%) |

With each band's Table 4 default-risk premium as the required return
(`risk_premium_as_return`), an 18% cap clears from 700 up (67.4%), 15% from
740 (39.3%) and 10% from 820 (5.7%).

### Pay-in-full accounts counted (`combined`)

`data/sr1143_table2_transactors.csv` (Panel B) and
`data/sr1143_table2_all_users.csv` (Panel C) let the screen judge each band
as a whole. The borrowers' share of a band's balances, w, comes from
interchange, which both panels report (C = w A + (1 - w) B); charge-offs give
the same w within 0.005, since transactors have none. Every Panel C line,
funding included, is charged on all balances, and interest is earned on the
borrower share, so the yield needed on revolving balances is the line total
divided by w. Results at a 10% cap:

| Scenario | Revolvers only | Pay-in-full counted |
|---|---|---|
| Today's costs, zero profit | 780+ (18.2%) | 780+ (18.2%) |
| Today's costs, 1.5% return | 820+ (5.7%) | none |
| No rewards, 1.5% return | 760+ (27.6%) | 720+ (52.8%) |
| No rewards, opex cut 25%, zero profit | 700+ (67.4%) | all (600 needs 9.01%) |

With rewards kept, counting pay-in-full balances lowers the zero-profit yield
the 600 to 820 bands need by 0.2 to 0.8 points (600: 15.12% to 14.53%) and
raises it at 840 and 850, but moves no band across 10%; at 4.14% funding their
funding and operating costs use up most of their net interchange and fees. At
a 10% cap they move the line only once rewards are cut. The last row also
assumes 2015-2023 losses: at the past four quarters' rate the 600, 620 and 680
bands fall short. Run at the Vanderbilt Policy Accelerator's own settings (5%
funding, no rewards, advertising cut taken as a fifth of operating costs), the
method gives its line: every band clears 10% except 600, which needs 10.29%.

At 2015-2023 losses with a 1.5% return, the highest yield any band needs is
16.62% (600), so a cap near 17% covers every band; at the past four quarters'
losses that is 18.77%, and at 2024's 20.92%.

Clearing is decided on unrounded yields; the JSON reports them rounded to
two decimals. (At a 1.5% return and 1.23x losses, the 820 band needs
10.0035%, so it fails a 10% cap.)

The 1.5% return is about the pre-tax return on assets of the banking sector
as a whole, and close to the excess return the paper estimates for card
lending after a default-risk premium.

What it leaves out: any change in who borrows or how much, charge-offs under
a different borrower mix, the 0% promo periods inside the paper's effective
APR (so a capped APR would collect less than the cap; the screen is generous
to the cap on that count), repricing of annual fees, and the spending cardholders would move
elsewhere if rewards were cut (interchange is held fixed). The paper's
components add up to 0.03 to 0.36 points less than its ROA column; counting
that gap as income does not move any row's threshold at a 10% cap. It is an accounting screen on published
averages, not a forecast.

## build_history.py: funding plus charge-offs since 1985

Reads the Federal Reserve's G.19, charge-off (CHGDEL) and H.15 bulk files
(download steps in its docstring) and writes `data/fed_history_quarterly.csv`.
Adding the quarterly average fed funds rate to the seasonally adjusted
charge-off rate on card loans at all banks, the two exceeded 10% in 39 of the
167 quarters from 1985Q1 to 2026Q3, and summed to 7.31% in 2026Q3.

## export_site_json.py

Writes the JSON the guide's calculator, chart and share card read
(`web/src/data/credit-card-interest-rate-cap.json` in the Summitward repo):
the funding rate and date, the loss ratios, each band's borrower weight, every
scenario's inputs and results, and the quarterly history. The site's
`rate-cap-math.test.ts` recomputes every scenario from those inputs.
