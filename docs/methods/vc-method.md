# The Venture Capital Method

**Works backwards from what the company might sell for.** Project a value at exit, discount it at
the rate the fund underwrites to, subtract the money going in. Formalised by William Sahlman at
Harvard Business School.

It answers "what can an investor pay today and still hit their fund return", which is not quite
the same question as "what is this company worth" — and that distinction is the method.

```bash
pip install openvaluation
```

## The formula

```
exit value    = exit revenue × exit multiple      (or supplied directly)
post-money    = exit value / (1 + discount rate) ^ years
after dilution= post-money × (1 − expected dilution)
pre-money     = post-money − investment
```

| Input | Where | Default |
|---|---|---|
| Exit value | `exit.value` | derived from `exit.revenue × exit.multiple` |
| Years to exit | `exit.years` | 5 |
| Discount rate | `exit.discount_rate` | benchmark rate for the stage |
| Expected dilution | `exit.dilution` | none assumed, and the result says so |
| Investment | `funding.round_size` | none, so the figure stays post-money |

## Why the discount rates look absurd

Venture discount rates run **40% to 70%**, far above any cost of capital. They are not a forecast
for this company. They price a portfolio in which most investments return nothing, so the few that
work have to carry the rest.

```python
>>> from openvaluation.benchmarks import StaticBenchmarks
>>> rates = StaticBenchmarks()
>>> [rates.discount_rate(stage) for stage in ("seed", "series_a", "series_b")]
[0.6, 0.5, 0.4]

```

The rate falls as the company de-risks. Treat these as the shape of the convention, not as market
data — they are illustrative placeholders, like every default benchmark in this package.

## Worked example

A SaaS company projecting $40M of revenue at exit in five years, raising $2M now, expecting 30%
dilution from later rounds:

```python
>>> from openvaluation import Engine
>>> company = {
...     "company": {"sector": "saas", "stage": "seed"},
...     "exit": {"revenue": 40_000_000, "years": 5, "dilution": 0.3},
...     "funding": {"round_size": 2_000_000},
... }
>>> result = Engine().run(company, "vc_method")
>>> f"{result.value:,.0f}"
'16,692,017'

```

Every step of the chain:

```python
>>> for step in result.steps:
...     print(step)
Exit value: 280,000,000  — 40,000,000 exit revenue x 7.0 benchmark revenue multiple
Discount rate: 0.6  — benchmark rate for seed
Discount factor: 10.49  — (1 + 0.60) ^ 5 years
Post-money valuation: 26,702,881  — exit value discounted to today
After expected dilution: 18,692,017  — reduced by 30% for later rounds
Pre-money valuation: 16,692,017  — post-money less 2,000,000 invested

```

The range comes from moving the exit a year either way, which is the largest single source of
variation in practice:

```python
>>> f"{result.low:,.0f} – {result.high:,.0f}"
'10,282,510 – 28,507,227'

```

A year later at a 60% rate costs roughly 38% of the value. That sensitivity is the honest headline
of this method.

## Dilution matters more than people expect

Skip `exit.dilution` and the method assumes none — then tells you it did:

```python
>>> no_dilution = Engine().run(
...     {"company": {"sector": "saas", "stage": "seed"},
...      "exit": {"revenue": 40_000_000, "years": 5},
...      "funding": {"round_size": 2_000_000}},
...     "vc_method",
... )
>>> f"{no_dilution.value:,.0f}"
'24,702,881'
>>> any("No dilution assumed" in note for note in no_dilution.limitations)
True

```

The same company, $8M higher, purely from ignoring later rounds. A seed investor who does not model
dilution is valuing a stake they will not still hold.

## Supplying your own figures

Anything with a default can be overridden:

```python
>>> conservative = Engine().run(
...     {"company": {"sector": "saas", "stage": "seed"},
...      "exit": {"value": 150_000_000, "years": 7,
...               "discount_rate": 0.45, "dilution": 0.4},
...      "funding": {"round_size": 2_000_000}},
...     "vc_method",
... )
>>> f"{conservative.value:,.0f}"
'4,678,309'

```

Rates accept either form: `0.45` and `45` both mean 45%.

## When to use it, and when not to

**Use it** when raising a round with a credible exit story — the method is how the investor across
the table is thinking, so running it yourself tells you what they can justify paying.

**Do not use it as an intrinsic valuation.** It is explicitly the investor's affordability
calculation. The result carries that caveat:

```python
>>> any("hit a fund return" in note for note in result.limitations)
True

```

**Do not trust it past the exit assumption.** Everything downstream of `exit value` is arithmetic;
the exit value itself is a guess, and the method transmits it without testing it. A 2× error there
is a 2× error in the answer.

**Watch for a non-clearing round.** If the round is large relative to the discounted exit, pre-money
goes to zero or below, and the result says so rather than reporting a negative valuation.

## Limitations

- Everything rests on the exit assumption; the method transmits that estimate, it does not test it.
- The discount rate prices portfolio-wide venture risk, so this is what an investor can pay to hit
  a fund return, not an intrinsic value.
- Without a dilution assumption the figure overstates what today's stake is worth at exit.
- Benchmark rates and multiples shipped by default are illustrative placeholders.

## Compared with First Chicago

The [First Chicago method](first-chicago.md) is the VC Method run three times — success, base,
failure — and probability-weighted. Use the VC Method when there is one plausible story; use First
Chicago when the outcome is genuinely bimodal and a single expected path would be a fiction.

## Source

William A. Sahlman, *A Method for Valuing High-Risk, Long-Term Investments: The Venture Capital
Method*, Harvard Business School note 9-288-006.

## Not investment advice

This produces a negotiating anchor and a sanity check. A valuation with legal or tax standing —
a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*Part of [openvaluation](../../README.md) · MIT licensed · Last updated 2026-08-21*
