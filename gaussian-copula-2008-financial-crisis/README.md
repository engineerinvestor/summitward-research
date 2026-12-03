# gaussian-copula-2008-financial-crisis

Supports https://summitward.com/learn/gaussian-copula-2008-financial-crisis.

`reference.py` computes the copula and tranche figures the guide and its
Copula Lab show, and writes `output/reference.json`. The site's TypeScript
implementation (`web/src/lib/copula-math.ts`) is tested against these values.

```bash
pip install numpy scipy
python3 reference.py
```

## Method

- Gaussian copula joint probability `C(q, q)` from SciPy's bivariate normal
  CDF.
- Student t copula joint probability by integrating the Gaussian joint
  probability over the chi-square mixing variable (SciPy adaptive
  quadrature), at the t quantile of `q`.
- Tail dependence of the t copula:
  `2 * t_{nu+1}(-sqrt((nu+1)(1-rho)/(1+rho)))`.
- Tranche expected losses for a one-period, one-factor model of a finite pool:
  100 equal loans, default probability 2%, recovery 40%. Conditional on the
  common factor (and, for the t copula, the shared chi-square draw), defaults
  are binomial; the loss distribution integrates over the factor with 400
  Gauss-Legendre nodes on [-10, 10] and, for the t copula, over the
  chi-square draw with 300 Gauss-Legendre nodes on its CDF. Doubling both
  moves no tranche value by more than 0.015% of itself. Pool expected loss is
  1.2% in every case, which the script asserts.

## Output the guide quotes

Joint lower tails at rho = 0.5, nu = 4 (Kendall's tau 1/3 for both):

| q | Gaussian C(q,q) | t C(q,q) | Gaussian C/q | t C/q |
| --- | --- | --- | --- | --- |
| 5% | 1.219% | 1.694% | 24.4% | 33.9% |
| 1% | 0.1294% | 0.2877% | 12.9% | 28.8% |
| 0.1% | 0.00543% | 0.02635% | 5.4% | 26.3% |

t copula tail dependence: 0.2532 at rho 0.5, 0.1618 at rho 0.3.

Two borrowers with 2% default probabilities: both default with probability
0.04% if independent, 0.166% under a Gaussian copula at rho 0.3 and 0.410%
under a t copula (nu 4) at rho 0.3; given one defaults, the other does with
probability 2%, 8.3% and 20.5%.

Tranche expected loss (share of tranche notional):

| rho | copula | 0-3% | 3-7% | 7-10% | 10-20% | 20-100% |
| --- | --- | --- | --- | --- | --- | --- |
| 0.1 | Gaussian | 36.1% | 2.76% | 0.181% | 0.0077% | ~0 |
| 0.1 | t, nu 4 | 22.0% | 7.53% | 3.52% | 1.17% | 0.0227% |
| 0.3 | Gaussian | 27.9% | 6.17% | 2.05% | 0.491% | 0.00642% |
| 0.3 | t, nu 4 | 17.7% | 7.16% | 4.05% | 1.86% | 0.0946% |
| 0.5 | Gaussian | 20.5% | 6.95% | 3.54% | 1.47% | 0.0665% |
| 0.5 | t, nu 4 | 13.7% | 6.47% | 4.19% | 2.36% | 0.212% |

This is a teaching model. Actual CDOs had cash-flow waterfalls, default
timing, recovery uncertainty and, for ABS CDOs, collateral that was itself
tranched.
