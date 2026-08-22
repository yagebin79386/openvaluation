# Risk Factor Summation

**A pre-revenue valuation method that walks a twelve-item risk checklist, moving the valuation by a
fixed step for each.** Developed by the Ohio TechAngel Funds and circulated through Bill Payne's
valuation worksheets.

Its value is breadth. Where [Scorecard](scorecard.md) weights seven quality factors, this method
forces attention onto risks — litigation, legislation, international exposure — that quality-focused
methods have no slot for.

```bash
pip install openvaluation
```

## The formula

```
Pre-money valuation = comparable pre-money average + (Σ ratings × step)
```

Twelve risks, each rated from **−2 to +2**:

| Rating | Meaning |
|---|---|
| **+2** | Very positive for the company |
| **+1** | Positive |
| **0** | Neutral |
| **−1** | Negative |
| **−2** | Very negative |

| # | Risk | | # | Risk |
|---|---|---|---|---|
| 1 | Management | | 7 | Competition |
| 2 | Stage of the business | | 8 | Technology |
| 3 | Legislation and political | | 9 | Litigation |
| 4 | Manufacturing | | 10 | International |
| 5 | Sales and marketing | | 11 | Reputation |
| 6 | Funding and capital-raising | | 12 | Potential for a lucrative exit |

Each step is worth **$250,000** by convention. Twelve factors at ±2 bound the adjustment at ±24
steps, so the method can move a comparable average by at most **±$6,000,000**.

**Unrated factors count as neutral**, contributing nothing either way.

## Worked example

A SaaS company with an outstanding team and exit prospects, sound technology, and a crowded market:

```python
>>> from openvaluation import Engine
>>> company = {
...     "company": {"sector": "saas", "region": "us"},
...     "risk": {
...         "management": 2,       # very positive
...         "stage": 1,            # positive
...         "competition": -1,     # negative
...         "technology": 1,       # positive
...         "exit_potential": 2,   # very positive
...     },
... }
>>> result = Engine().run(company, "risk_factor_summation")
>>> f"{result.value:,.0f}"
'6,250,000'

```

The net rating is +5, worth 5 × $250,000 = $1.25M on top of the $5M comparable average:

```python
>>> result.assumptions["net_rating"]
5
>>> f"{result.assumptions['comparable_pre_money']:,.0f}"
'5,000,000'

```

Seven of the twelve factors went unrated and were treated as neutral. The result names them rather
than letting the omission pass:

```python
>>> any("7 of 12 factors were unrated" in note for note in result.limitations)
True

```

## Every risk counts the same

That is the method's defining simplification, and its weakest point:

```python
>>> litigation_risk = Engine().run(
...     {"company": {"sector": "saas"}, "risk": {"litigation": -2}},
...     "risk_factor_summation",
... )
>>> management_risk = Engine().run(
...     {"company": {"sector": "saas"}, "risk": {"management": -2}},
...     "risk_factor_summation",
... )
>>> litigation_risk.value == management_risk.value
True

```

A company with a catastrophic management problem and one with a lawsuit are valued identically.
Where you disagree — and on management you probably should — [Scorecard](scorecard.md) puts 30% of
its weight on the team, and running both is the cheap way to see how much the weighting matters.

The result states this plainly:

```python
>>> any("equally consequential" in note for note in result.limitations)
True

```

## Enough negative ratings floor the valuation

```python
>>> from openvaluation.methods import RISK_FACTORS
>>> everything_wrong = Engine().run(
...     {"company": {"sector": "other"},
...      "risk": {key: -2 for key, _ in RISK_FACTORS}},
...     "risk_factor_summation",
... )
>>> everything_wrong.value
0.0
>>> any("comparable average is wrong for this company" in note
...     for note in everything_wrong.limitations)
True

```

A valuation of zero from this method almost never means the company is worthless. It means the
comparable average was drawn from the wrong set — a $3M average cannot absorb −24 steps at $250,000.

## Changing the step

The step, like Berkus's cap, is a convention set for a particular market:

```python
>>> from openvaluation import Engine, RiskFactorSummation
>>> finer = Engine().run(company, RiskFactorSummation(step=100_000))
>>> f"{finer.value:,.0f}"
'5,500,000'

```

Same ratings, same comparable average, $750,000 less — entirely from the step size. Pick it to suit
the spread of valuations in your market, not by default.

## When to use it, and when not to

**Use it** alongside Scorecard on the same comparable average, as a breadth check. The twelve-item
checklist catches risks a seven-factor model skips, and the disagreement between the two is
informative.

**Do not use it alone as the headline number.** Equal weighting across twelve risks is a strong
claim that few people actually believe on inspection.

**Do not use it without a defensible comparable average**, for the same reason as Scorecard: the
adjustment is bounded at ±$6M, so for anything but a small comparable average, the average dominates
the answer.

## Limitations

- The result scales directly with the comparable average.
- Every risk moves the valuation by the same fixed step, so the method treats litigation risk and
  management risk as equally consequential.
- Ratings are judgements, not measurements.
- Unrated factors are treated as neutral, and the result names how many.
- Benchmark figures shipped by default are illustrative placeholders, not market data.

## Compared with the other pre-revenue methods

| | [Berkus](berkus.md) | [Scorecard](scorecard.md) | Risk Factor Summation |
|---|---|---|---|
| Starts from | Zero | A comparable average | A comparable average |
| Judgements needed | 5 | 7 | **12** |
| Weighted | No | **Yes** | No |
| Needs market data | No | Yes | Yes |
| Adjustment bound | n/a | Unbounded | **±24 steps** |

## Source

Ohio TechAngel Funds, *Risk Factor Summation Method*, as described in the Bill Payne valuation
worksheets. The twelve factors are stable across presentations; the step size is the part that
varies with the market being valued.

## Not investment advice

This produces a negotiating anchor and a sanity check. A valuation with legal or tax standing —
a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*Part of [openvaluation](../../README.md) · MIT licensed · Last updated 2026-08-21*
