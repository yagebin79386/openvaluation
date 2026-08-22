# The Berkus Method

**A pre-revenue valuation method that assigns up to a fixed amount for each of five retired
risks, and adds them.** Devised by Dave Berkus for angel investors valuing companies with no
financials to discount.

With the conventional cap of $500,000 per element, the method values a pre-revenue company at
**$0 to $2.5 million**. That ceiling is the point, not a limitation to work around.

```bash
pip install openvaluation
```

## The formula

```
Pre-money valuation = Σ (rating for each element × cap per element)
```

Five elements, each addressing one kind of risk:

| Element | Risk it retires | Maximum |
|---|---|---|
| Sound idea | Basic value, product risk | $500,000 |
| Prototype | Technology risk | $500,000 |
| Quality management team | Execution risk | $500,000 |
| Strategic relationships | Market risk | $500,000 |
| Product rollout or sales | Production risk | $500,000 |
| **Total** | | **$2,500,000** |

Berkus's original presentation assigns each element a dollar amount between zero and the cap
according to how far that risk has been retired. This implementation takes a rating from `0.0`
(risk untouched) to `1.0` (risk fully retired) and multiplies, which is the same arithmetic with
the judgement made explicit.

## Worked example

A company with a proven idea, a working prototype, a team that has done it before, one signed
pilot and no sales yet:

```python
>>> from openvaluation import Engine
>>> company = {
...     "berkus": {
...         "sound_idea": 1.0,               # fully de-risked
...         "prototype": 0.75,               # works, not yet hardened
...         "management_team": 0.5,          # strong, with gaps
...         "strategic_relationships": 0.25, # one pilot
...         "product_rollout": 0.0,          # nothing sold
...     }
... }
>>> result = Engine().run(company, "berkus")
>>> f"{result.value:,.0f}"
'1,250,000'

```

The sum is `(1.0 + 0.75 + 0.5 + 0.25 + 0.0) × 500,000`. Every step is on the result:

```python
>>> for step in result.steps:
...     print(step)
Sound idea — basic value, product risk: 500,000  — rating 1.00
Prototype — technology risk: 375,000  — rating 0.75
Quality management team — execution risk: 250,000  — rating 0.50
Strategic relationships — market risk: 125,000  — rating 0.25
Product rollout or sales — production risk: 0  — rating 0.00
Pre-money valuation: 1,250,000  — sum of five elements

```

The reported range is one element's cap either side, standing in for the scoring disagreement
between two people looking at the same company — not a modelled distribution:

```python
>>> f"{result.low:,.0f} – {result.high:,.0f}"
'750,000 – 1,750,000'

```

## Rating scale

Ratings run from `0.0` to `1.0`. Percentages work too, so `80` and `0.8` are the same input:

```python
>>> a = Engine().run({"berkus": {"sound_idea": 80}}, "berkus")
>>> b = Engine().run({"berkus": {"sound_idea": 0.8}}, "berkus")
>>> a.value == b.value
True

```

**An unscored element counts as zero**, which makes an incomplete Berkus run a floor rather than
an estimate. The result says so:

```python
>>> sparse = Engine().run({"berkus": {"sound_idea": 1.0}}, "berkus")
>>> f"{sparse.value:,.0f}"
'500,000'
>>> any("floor, not an estimate" in note for note in sparse.limitations)
True

```

The one exception is `prototype`, which falls back to `product.stage` when no explicit rating is
given — a company at MVP has retired its technology risk whether or not anyone scored it:

```python
>>> inferred = Engine().run({"product": {"stage": "mvp"}}, "berkus")
>>> print(inferred.steps[1])
Prototype — technology risk: 500,000  — inferred from product stage 'mvp'

```

## Changing the cap

Berkus set $500,000 per element for a US early-stage market and has since said it should move
with the market being valued. It is a constructor argument, not a constant:

```python
>>> from openvaluation import Berkus, Engine
>>> modest = Berkus(cap_per_element=300_000)
>>> f"{modest.cap:,.0f}"
'1,500,000'
>>> result = Engine().run({"berkus": {"sound_idea": 1.0}}, modest)
>>> f"{result.value:,.0f}"
'300,000'

```

## When to use it, and when not to

**Use it** for a pre-revenue company where the question is "has this team retired enough risk to
justify a seed cheque", and where a revenue multiple would be meaningless because there is no
revenue.

**Do not use it** once there is revenue. The method has no way to see growth, margin or market
size, so a company doing $2M ARR and one doing $0 can score identically. Running it against a
company with revenue produces a warning to that effect:

```python
>>> revenue_stage = Engine().run(
...     {"berkus": {"sound_idea": 1.0}, "financials": {"revenue": {"arr": 2_000_000}}},
...     "berkus",
... )
>>> any("pre-revenue" in note for note in revenue_stage.limitations)
True

```

**Do not use it to argue above the cap.** Five elements at $500,000 bound the answer at $2.5M by
construction. A company worth more than that is a company this method cannot describe — reach for
[Scorecard](scorecard.md), a [market multiple](market-multiples.md), or the
[VC Method](vc-method.md).

## Limitations

Every run carries these, and they belong in any write-up that quotes the number:

- Berkus caps pre-revenue value and ignores market size, growth and financials.
- Ratings are judgements, not measurements.
- Unscored elements count as zero, so a partial run is a floor.

The ratings are the whole method. It contributes discipline — five named risks, a fixed ceiling,
no room to talk the number upward — not information. Whoever scores it should be able to say what
evidence each rating rests on.

## Compared with the other pre-revenue methods

| | Berkus | [Scorecard](scorecard.md) | [Risk Factor Summation](risk-factor-summation.md) |
|---|---|---|---|
| Starts from | Zero | A comparable average | A comparable average |
| Judgements needed | 5 | 7 | 12 |
| Needs market data | **No** | Yes | Yes |
| Bounded | Yes, at 5 × cap | No | Effectively, at ±24 steps |

Berkus is the only one of the three that needs no benchmark data, which makes it the one to reach
for when you have no defensible comparable set. Run all three and compare — where they disagree,
the disagreement is the finding.

```python
>>> report = Engine().run_all({"company": {"sector": "saas"},
...                            "berkus": {"sound_idea": 1.0, "prototype": 1.0}}, stage="seed")
>>> sorted(v.method for v in report.valuations)
['berkus', 'risk_factor_summation', 'scorecard']

```

## Source

Dave Berkus, *The Berkus Method: Valuing an Early Stage Investment*, berkonomics.com. Berkus has
published several revisions; the five elements and the per-element cap structure are constant
across them, and the dollar figure is the part he says to adapt.

## Not investment advice

This produces a negotiating anchor and a sanity check. A valuation with legal or tax standing —
a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*Part of [openvaluation](../../README.md) · MIT licensed · Last updated 2026-08-21*
