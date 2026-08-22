# The First Chicago Method

**Values a company under three futures and weights them by probability.** Developed at First
Chicago Venture Capital for investments whose outcomes are genuinely bimodal — where a single
expected path would be a fiction nobody believes.

```bash
pip install openvaluation
```

## The formula

```
expected value = Σ (scenario value × scenario probability)
```

Three scenarios, and the probabilities must sum to 1:

| Scenario | Meaning |
|---|---|
| Success | The plan works |
| Base | The company does reasonably well |
| Failure | The company does not work out |

## Worked example

A company with a 15% shot at an $80M outcome, a 35% chance of a $15M one, and a 50% chance of
nothing:

```python
>>> from openvaluation import Engine
>>> company = {
...     "scenarios": {
...         "success": {"value": 80_000_000, "probability": 0.15},
...         "base":    {"value": 15_000_000, "probability": 0.35},
...         "failure": {"value": 0,          "probability": 0.50},
...     }
... }
>>> result = Engine().run(company, "first_chicago")
>>> f"{result.value:,.0f}"
'17,250,000'

```

Contribution by contribution:

```python
>>> for step in result.steps:
...     print(step)
Success — the plan works: 80,000,000  — p=15%
Base case — the company does reasonably well: 15,000,000  — p=35%
Failure — the company does not work out: 0  — p=50%
Success contribution: 12,000,000  — 80,000,000 x 15%
Base contribution: 5,250,000  — 15,000,000 x 35%
Failure contribution: 0  — 0 x 50%
Expected value: 17,250,000  — probability-weighted across scenarios

```

**70% of the expected value comes from a 15% probability.** That concentration is the finding, and
it is why the reported range spans the raw scenarios rather than a band around the mean:

```python
>>> f"{result.low:,.0f} – {result.high:,.0f}"
'0 – 80,000,000'

```

Nobody transacts at $17.25M here. The expectation is a portfolio construct; the company is worth
either a lot or nothing, and the method's job is to stop a single number from hiding that.

## Scenarios from revenue

Give each scenario a revenue figure instead and a sector multiple does the conversion:

```python
>>> from_revenue = Engine().run(
...     {"company": {"sector": "saas"},
...      "scenarios": {
...          "success": {"revenue": 10_000_000, "probability": 0.15},
...          "base":    {"revenue": 2_000_000,  "probability": 0.35},
...          "failure": {"revenue": 0,          "probability": 0.50}}},
...     "first_chicago",
... )
>>> f"{from_revenue.value:,.0f}"
'15,400,000'

```

That applies one multiple to every future, which is a strong assumption — a company that succeeds
usually trades at a higher multiple than one that muddles through. The result flags it:

```python
>>> any("same multiple holds in every future" in note for note in from_revenue.limitations)
True

```

Override it with `scenarios.multiple`, or set values directly.

## The probabilities are the method

Probabilities must sum to 1, and the method refuses rather than silently normalising:

```python
>>> Engine().run(
...     {"scenarios": {"success": {"value": 1, "probability": 0.9},
...                    "base":    {"value": 1, "probability": 0.9},
...                    "failure": {"value": 0, "probability": 0.9}}},
...     "first_chicago",
... )
Traceback (most recent call last):
  ...
ValueError: scenario probabilities must sum to 1, got 2.700

```

An optimistic success probability gets a warning, because the most common way to abuse this method
is to quietly raise it:

```python
>>> optimistic = Engine().run(
...     {"scenarios": {"success": {"value": 80_000_000, "probability": 0.6},
...                    "base":    {"value": 15_000_000, "probability": 0.3},
...                    "failure": {"value": 0,          "probability": 0.1}}},
...     "first_chicago",
... )
>>> any("far above observed venture outcomes" in note for note in optimistic.limitations)
True

```

A failure case worth zero is a real input, not a missing one — the method counts an explicit zero
as supplied.

## When to use it, and when not to

**Use it** when the outcome is genuinely bimodal: a biotech awaiting a trial readout, a company
whose value hangs on one contract or one regulatory decision, a startup where the honest answer is
"either this works or it does not".

**Do not use it as a transaction price.** The expected value is what a diversified portfolio holder
would pay across many such bets. A single buyer is not that.

**Do not use it when you cannot defend the probabilities.** Three made-up numbers multiplied by
three made-up values produce a figure with false authority. If the probabilities are guesses, say
so, and let the range do the talking.

## Limitations

- The answer is only as good as the three probabilities, which are estimates about the future and
  are rarely tested against outcomes.
- The weighted figure is an expectation, not a value anyone will transact at.
- Three scenarios stand in for a continuous distribution, so the tails are coarse.
- Deriving values from revenue assumes one multiple holds in every future.

## Compared with the VC Method

The [VC Method](vc-method.md) discounts a single exit path. First Chicago runs that logic three
times and weights the results. If your three scenarios differ mainly in timing rather than in
whether the company survives, the VC Method with a sensitivity range is simpler and says the same
thing.

## Source

First Chicago Venture Capital; described in Kenneth W. Rind, *The Role of Venture Capital in
Corporate Development*. The method predates its name in the literature and appears in various forms
with three to five scenarios; three is the common presentation.

## Not investment advice

This produces a negotiating anchor and a sanity check. A valuation with legal or tax standing —
a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*Part of [openvaluation](../../README.md) · MIT licensed · Last updated 2026-08-21*
