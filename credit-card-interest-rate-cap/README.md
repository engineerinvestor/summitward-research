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
cash-advance fees but not late, over-limit or annual fees, so the bill sits
close to the fees-outside rows; the last row is a lower bound.

The 1.5% return is about the pre-tax return on assets of the banking sector
as a whole, and close to the excess return the paper estimates for card
lending after a default-risk premium.

What it leaves out: any change in who borrows or how much, charge-offs under
a different borrower mix, the 0% promo periods inside the paper's effective
APR, repricing of annual fees, and the spending cardholders would move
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
the funding rate and date, the scenario results above, and the quarterly
history.
