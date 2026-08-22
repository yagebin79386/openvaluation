# Market Multiples: EV/ARR, EV/Revenue, EV/EBITDA

**Multiply the company's own metric by what comparable companies fetch.** The arithmetic is one
line, which means everything that matters lives in the comparable set — and in whether your metric
is stated the way the comparables state theirs.

```bash
pip install openvaluation
```

## The three methods

| Method | id | Metric read from | Use when |
|---|---|---|---|
| EV / ARR | `ev_arr` | `financials.revenue.arr` | Revenue genuinely recurs |
| EV / Revenue | `ev_revenue` | `financials.revenue.annual` | Growing, not yet profitable |
| EV / EBITDA | `ev_ebitda` | `financials.ebitda` | Positive operating earnings |

```
enterprise value = metric × comparable median multiple
```

All three refuse a zero or negative metric rather than returning a meaningless number.

## Worked example

A SaaS company at $2M ARR:

```python
>>> from openvaluation import Engine
>>> company = {
...     "company": {"sector": "saas", "region": "us"},
...     "financials": {"revenue": {"arr": 2_000_000}},
... }
>>> result = Engine().run(company, "ev_arr")
>>> f"{result.value:,.0f}"
'16,000,000'

```

```python
>>> for step in result.steps:
...     print(step)
ARR: 2,000,000  — read from financials.revenue.arr
Comparable ARR multiple (median): 8  — saas in us; range 5.0x–12.0x
Enterprise value: 16,000,000  — 2,000,000 x 8.0

```

## The range is the comparable spread, not a guess

Most methods here invent a band. These do not: the reported range is the **interquartile range of
the comparable set**. If comparable companies trade between 5× and 12×, that spread is the honest
uncertainty, and it is wide:

```python
>>> f"{result.low:,.0f} – {result.high:,.0f}"
'10,000,000 – 24,000,000'

```

The same $2M of ARR supports a $10M valuation and a $24M one depending only on which comparable
you pick. Quoting the median alone from a spread like that is the most common way these methods
get misused.

## Enterprise value is not equity value

> ⚠️ These produce **enterprise value**. To reach equity value, add cash and subtract debt. The
> result says so on every run:

```python
>>> any("adjust for cash and debt" in note for note in result.limitations)
True

```

## Multiples go stale, and the package says so

A multiple is a snapshot of a market that moves. Supply your multiples with a date and a sample
size and every valuation carries them:

```python
>>> from openvaluation import Engine, Multiple, TableBenchmarks
>>> benchmarks = TableBenchmarks(
...     multiple_table={
...         ("saas", "ARR"): Multiple(4.1, 6.8, 11.2, basis="ARR",
...                                   source="Our comp set", sample_size=180,
...                                   as_of="2026-06-30"),
...     },
...     citations=("Our comp set, n=180, June 2026",),
... )
>>> dated = Engine(benchmarks=benchmarks).run(company, "ev_arr")
>>> f"{dated.value:,.0f}"
'13,600,000'
>>> any("as of 2026-06-30" in note for note in dated.limitations)
True
>>> any("Comparable set of 180 companies" in note for note in dated.limitations)
True

```

Undated multiples get the opposite treatment — a warning rather than a date:

```python
>>> any("carry no date" in note for note in result.limitations)
True

```

Sector multiples published by
[Aswath Damodaran at NYU Stern](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/data.html) are
the usual free starting point; they are updated each January and cover roughly 94 industries.

## When to use which

**EV/ARR** only where revenue actually recurs. Contracted subscription revenue earns a higher
multiple than the same amount of one-off revenue, and applying an ARR multiple to project revenue
is the single most common way a SaaS valuation gets inflated.

**EV/Revenue** is the broadest and works before profitability, which is why it dominates
early-growth valuation. It is also the least discriminating: it prices the top line and says
nothing about whether that revenue is worth having.

**EV/EBITDA** is the most defensible where it applies, because it prices earnings rather than the
hope of them. It rules out most early-stage companies by construction:

```python
>>> Engine().run({"company": {"sector": "saas"},
...               "financials": {"ebitda": -500_000}}, "ev_ebitda")
Traceback (most recent call last):
  ...
openvaluation.types.MissingInput: ev_ebitda needs financials.ebitda (must be present and greater than zero)

```

Do not reach for EV/EBITDA on a company burning cash. The absence of an answer is the answer.

## Limitations

- A multiple carries the market's view of the comparable set, not of this company; a genuinely
  different business will be mispriced by it.
- The comparable interquartile range routinely spans a factor of two.
- The output is enterprise value, not equity value.
- Multiples move with the market, and undated ones say nothing about when they were true.
- Benchmark figures shipped by default are illustrative placeholders, not market data.

## Compared with the pre-revenue methods

Multiples need a metric. Below meaningful revenue there is nothing to multiply, which is the whole
reason [Berkus](berkus.md), [Scorecard](scorecard.md) and
[Risk Factor Summation](risk-factor-summation.md) exist. Once revenue is real, a multiple usually
says more than any of them — and the readiness report will tell you which of the two worlds a
company is in:

```python
>>> report = Engine().readiness(company)
>>> [entry.method for entry in report.ready]
['berkus', 'scorecard', 'risk_factor_summation', 'ev_arr']

```

## Source

Standard comparable-company analysis. See Aswath Damodaran, *Investment Valuation*, on relative
valuation, for the treatment of multiple selection and the adjustments this simple form skips.

## Not investment advice

This produces a negotiating anchor and a sanity check. A valuation with legal or tax standing —
a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*Part of [openvaluation](../../README.md) · MIT licensed · Last updated 2026-08-21*
