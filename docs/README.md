# openvaluation documentation

Startup valuation methods as auditable code. Free and open source, MIT licensed, no dependencies.

```bash
pip install openvaluation
```

## Methods

Each page carries the formula, a worked example you can run, the limitations, and the source it was
implemented from. **Every example on these pages is executed by the test suite**, so nothing here
can drift from the code.

### Pre-revenue

Nothing to multiply yet, so these work from judgements and comparable companies.

- **[Berkus Method](methods/berkus.md)** — up to a fixed amount for each of five retired risks.
  The only one needing no market data. Caps at 5 × the per-element amount.
- **[Scorecard Method](methods/scorecard.md)** — a comparable average adjusted by seven weighted
  factors (30% team, 25% opportunity, 15% product…). The most used method in US angel groups.
- **[Risk Factor Summation](methods/risk-factor-summation.md)** — a comparable average moved a
  fixed step for each of twelve rated risks. Broadest checklist of the three.

### Raising, with a forward story

- **[Venture Capital Method](methods/vc-method.md)** — discount a projected exit back at a venture
  rate. What the investor across the table is calculating.
- **[First Chicago Method](methods/first-chicago.md)** — probability-weight a success, base and
  failure case. For genuinely bimodal outcomes.

### With revenue or earnings

- **[Market multiples](methods/market-multiples.md)** — EV/ARR, EV/Revenue and EV/EBITDA. One line
  of arithmetic; everything rests on the comparable set.

## Choosing

Rather than choosing up front, ask what your data supports:

```python
>>> from openvaluation import Engine
>>> company = {"company": {"sector": "saas"}, "financials": {"revenue": {"arr": 2_000_000}}}
>>> report = Engine().readiness(company)
>>> [entry.method for entry in report.ready]
['berkus', 'scorecard', 'risk_factor_summation', 'ev_arr']

```

`report.unlocks()` orders what is missing by how many methods each would free up, so the first
entry is the most useful thing to go and find out.

Then run everything applicable and read the disagreement:

```python
>>> print(Engine().run_all(company, stage="seed").summary())
4 methods ran; median 5,000,000 USD (range 0–24,000,000)
<BLANKLINE>
  berkus                                 0  [0 – 500,000]
  scorecard                      5,000,000  [4,500,000 – 5,500,000]
  risk_factor_summation          5,000,000  [4,750,000 – 5,250,000]
  ev_arr                        16,000,000  [10,000,000 – 24,000,000]
<BLANKLINE>
  Methods disagree by 3.2x the median. Read them individually rather than quoting the median.
<BLANKLINE>
  2 methods could not run:
    vc_method: vc_method needs exit.value, exit.revenue (supply an exit value, or projected revenue at exit to apply a multiple to)
    first_chicago: first_chicago needs scenarios.success.probability, scenarios.base.probability, scenarios.failure.probability (each scenario needs a probability and either a value or a revenue figure)

```

Berkus reports zero because nothing was scored, and says so in its limitations. Scorecard and Risk
Factor Summation both return the comparable average untouched, because nothing was rated there
either. Only `ev_arr` had real input, and it is the outlier.

That is the report working: a 3.2× disagreement on one company is a warning that the methods were
asked questions they had no data to answer, not a valuation range. Feed them properly and read the
ones that apply.

## Also here

- **[FAQ](faq.md)** — licensing, benchmark data, 409A, agents, why the methods disagree.
- **[Using it from an AI agent](../README.md#give-it-to-an-ai-agent)** — the MCP server and the
  four tool functions.

## Not investment advice

These methods produce negotiating anchors and sanity checks. A valuation with legal or tax standing
— a 409A, a transaction fairness opinion — needs a qualified appraiser.

---

*[openvaluation](../README.md) · MIT licensed · Last updated 2026-08-21*
