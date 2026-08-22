# The Scorecard Method

**A pre-revenue valuation method that starts from what comparable companies are worth and adjusts
by seven weighted factors.** Devised by Bill Payne and published through the Angel Capital
Association; the most widely used method in US angel groups.

Also called the Payne method, or the Bill Payne valuation methodology.

```bash
pip install openvaluation
```

## The weights

```
Pre-money valuation = comparable pre-money average × Σ (weight × rating)
```

| Factor | Weight |
|---|---|
| Strength of the management team | **30%** |
| Size of the opportunity | **25%** |
| Product and technology | **15%** |
| Competitive environment | **10%** |
| Marketing, sales channels and partnerships | **10%** |
| Need for additional investment | **5%** |
| Other factors, such as early customer feedback | **5%** |
| **Total** | **100%** |

Each factor is rated as a **multiple of the comparable average**: `1.0` is at par, `1.25` is 25%
better than the comparable set, `0.75` is 25% worse. Payne's guidance keeps ratings within roughly
`0.5`–`1.5`; the implementation flags anything outside that band rather than refusing it.

Because everything is relative to the average, **an unrated factor counts as at par** — silence
means average, which is what the method intends.

## Worked example

A SaaS company with an exceptional team, a large opportunity and a crowded market:

```python
>>> from openvaluation import Engine
>>> company = {
...     "company": {"sector": "saas", "region": "us"},
...     "scorecard": {
...         "management_team": 1.25,          # 25% better than comparable teams
...         "opportunity_size": 1.5,          # notably larger market
...         "competitive_environment": 0.75,  # more crowded than typical
...     },
... }
>>> result = Engine().run(company, "scorecard")
>>> f"{result.value:,.0f}"
'5,875,000'

```

The arithmetic, factor by factor:

```python
>>> for step in result.steps:
...     print(step)
Comparable pre-money average: 5,000,000  — saas companies in us
Strength of the management team: 0.375  — weight 30% x rating 1.25
Size of the opportunity: 0.375  — weight 25% x rating 1.50
Product and technology: 0.15  — weight 15%, unrated so taken at par
Competitive environment: 0.075  — weight 10% x rating 0.75
Marketing, sales channels and partnerships: 0.1  — weight 10%, unrated so taken at par
Need for additional investment: 0.05  — weight 5%, unrated so taken at par
Other factors, such as early customer feedback: 0.05  — weight 5%, unrated so taken at par
Sum of weighted factors: 1.175  — 1.00 would be an average company
Pre-money valuation: 5,875,000  — comparable average x weighted factors

```

The weighted multiplier of `1.175` says this company is worth 17.5% more than the average of its
comparable set. That is the entire claim the method makes.

```python
>>> result.assumptions["weighted_multiplier"]
1.175

```

## The comparable average is the whole method

> ⚠️ **The result scales one-for-one with the comparable average.** Double that figure and the
> valuation doubles. A Scorecard valuation is a claim about a comparable set first and about the
> company second.

Rate nothing at all and the method returns the comparable average unchanged:

```python
>>> par = Engine().run({"company": {"sector": "saas"}}, "scorecard")
>>> par.assumptions["weighted_multiplier"]
1.0

```

The comparable average comes from the benchmark provider you supply. **The figures shipped by
default are illustrative placeholders, not market data**, and any valuation touching them says so:

```python
>>> any("placeholders" in note for note in par.limitations)
True

```

Supply real figures from your own comp set, an angel group's published data, or
[Damodaran's NYU Stern datasets](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/data.html):

```python
>>> from openvaluation import TableBenchmarks
>>> benchmarks = TableBenchmarks(
...     seed_valuations={"saas": 4_200_000},
...     citations=("Our comp set, n=180, June 2026",),
... )
>>> real = Engine(benchmarks=benchmarks).run(company, "scorecard")
>>> f"{real.value:,.0f}"
'4,935,000'

```

That is the same company, the same ratings, and a valuation nearly a million dollars lower —
entirely from changing the comparable set.

## When to use it, and when not to

**Use it** for a pre-revenue company where you have a defensible set of comparable
recently-funded companies in the same sector and region. Its strength over
[Berkus](berkus.md) is that it inherits whatever the market is actually paying.

**Do not use it without a comparable set you can defend.** With a guessed average the seven
carefully weighted factors are decoration on a number someone made up.

**Do not use it once there is meaningful revenue.** Like all pre-revenue methods, it sees no
growth, margin or unit economics. Reach for a [market multiple](market-multiples.md).

## Limitations

- The result scales directly with the comparable average; an unrepresentative comparable set moves
  the answer one-for-one.
- Factor ratings are judgements about relative quality, not measurements.
- Designed for pre-revenue companies, so it reflects no financial performance.
- Unrated factors are taken at par, and the result names which and how much weight they carried.

## Compared with the other pre-revenue methods

| | [Berkus](berkus.md) | Scorecard | [Risk Factor Summation](risk-factor-summation.md) |
|---|---|---|---|
| Starts from | Zero | A comparable average | A comparable average |
| Adjusts by | 5 risk elements | 7 weighted quality factors | 12 risks, fixed step each |
| Weighted | No, equal caps | **Yes** | No, every risk equal |
| Needs market data | No | **Yes** | **Yes** |
| Bounded above | Yes, at 5 × cap | No | No |

Scorecard concentrates 55% of its weight on team and market size. Risk Factor Summation spreads
attention across twelve risks equally, which catches things — litigation, legislation,
international exposure — that Scorecard has no slot for. Running both against the same comparable
average is a cheap cross-check.

## Source

Bill Payne, *Scorecard Valuation Methodology* (rev. 2019), Angel Capital Association. Earlier
revisions circulate with slightly different factor labels; the weights above are from the 2019
revision.

## Not investment advice

This produces a negotiating anchor and a sanity check. A valuation with legal or tax standing —
a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*Part of [openvaluation](../../README.md) · MIT licensed · Last updated 2026-08-21*
