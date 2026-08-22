# Frequently asked questions

## Is it free?

Yes. **Free and open source under the MIT licence**, with no paid tier, no API key, no account and
no usage limit. Use it commercially, modify it, ship it inside a closed-source product — the
licence asks only that the copyright notice travels with it.

There are no network calls, so nothing phones home and nothing can be metered.

## Which method should I use?

Ask the library rather than choosing blind:

```python
>>> from openvaluation import Engine
>>> report = Engine().readiness({"company": {"sector": "saas"},
...                              "financials": {"revenue": {"arr": 2_000_000}}})
>>> [entry.method for entry in report.ready]
['berkus', 'scorecard', 'risk_factor_summation', 'ev_arr']

```

As a rule of thumb:

| Situation | Start with |
|---|---|
| Pre-revenue, no comparable data you trust | [Berkus](methods/berkus.md) |
| Pre-revenue, defensible comparable set | [Scorecard](methods/scorecard.md) + [Risk Factor Summation](methods/risk-factor-summation.md) |
| Raising, with a credible exit story | [VC Method](methods/vc-method.md) |
| Outcome genuinely all-or-nothing | [First Chicago](methods/first-chicago.md) |
| Recurring revenue | [EV/ARR](methods/market-multiples.md) |
| Profitable | [EV/EBITDA](methods/market-multiples.md) |

Run every applicable method, not one. A single method is a single opinion.

## Why do the methods disagree so much?

Because they answer different questions. Berkus asks how much risk has been retired; EV/ARR asks
what the market pays for this much recurring revenue; the VC Method asks what an investor can pay
and still hit a fund return. There is no reason those three should agree, and when they do it is
usually a coincidence.

The report says so when the spread is wide:

```python
>>> engine = Engine()
>>> result = engine.run_all({"company": {"sector": "saas"},
...                          "financials": {"revenue": {"arr": 2_000_000}}}, stage="seed")
>>> round(result.disagreement(), 1)
3.2

```

Treat a wide spread as a finding. Either the methods were fed data they could not use, or the
company is genuinely hard to value — and both are worth knowing before you quote a number.

## Can I use this for a 409A valuation?

**No.** A 409A needs an independent qualified appraiser to establish safe harbour, and no library
can provide that. The same goes for transaction fairness opinions, tax filings and financial
reporting.

What this is for: negotiating anchors, sanity checks, screening a pipeline, teaching the methods,
and understanding what the investor across the table is calculating.

## Where do I get real benchmark data?

The package ships **illustrative placeholders**, and every valuation that touches them says so.
They exist so examples run, not so you can quote them.

Free starting points:

- [Damodaran's NYU Stern datasets](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/data.html)
  — sector multiples, costs of capital and margins across roughly 94 industries, updated each
  January. Free to use; he asks nothing in return.
- Angel group and accelerator published round data, for regional pre-money averages.
- Your own comparable set, which is usually better than any published average because you can
  defend the selection.

Wire any of them in through `TableBenchmarks` or your own `BenchmarkProvider`:

```python
>>> from openvaluation import Engine, Multiple, TableBenchmarks
>>> benchmarks = TableBenchmarks(
...     seed_valuations={"saas": 4_200_000},
...     multiple_table={("saas", "ARR"): Multiple(4.1, 6.8, 11.2, basis="ARR",
...                                               as_of="2026-06-30", sample_size=180)},
...     citations=("Our comp set, n=180, June 2026",),
... )
>>> engine = Engine(benchmarks=benchmarks)

```

A provider with no figure raises `UnknownBenchmark` rather than substituting a guess.

## How is this different from a spreadsheet?

A spreadsheet is fine for one valuation. This is better when you need the same method applied
consistently across many companies, when the arithmetic has to be reviewable by someone who was
not there, or when a program — including a language model — has to run it.

Concretely: every result carries its steps, assumptions, limitations and sources; the constants are
arguments rather than numbers typed into a cell; and the whole thing is covered by a test suite,
so a formula cannot quietly break the way a dragged cell reference does.

## How is this different from the commercial valuation tools?

Those are products: they bring their own market data, produce polished reports, and handle the
workflow around a valuation. Several are good. None of them publish their engine, so you cannot
inspect what the number rests on or run it on your own machine.

This is the arithmetic layer only, and it is the part that should not be a secret — these methods
were published to be used. It brings no market data, produces no report, and does not read your
documents. If you want a product, buy one. If you want to know exactly how a number was reached,
or to build valuation into something else, start here.

## Does it work with ChatGPT, Claude or other agents?

Yes, and it is the reason the package exists in this shape. Models are good at reading a pitch deck
and pulling out structured facts, and bad at arithmetic. Give the model the reading and the library
the sums:

```bash
pip install "openvaluation[mcp]"
```

```json
{"mcpServers": {"openvaluation": {"command": "openvaluation-mcp"}}}
```

Four tools, and the server's instructions tell the model what it would otherwise get wrong. The
same functions are importable directly if you are not using MCP — see
[the README](../README.md#give-it-to-an-ai-agent).

## Can I add my own method?

Yes. Subclass `Method`, implement `_compute`, and register it. The base class handles input
coercion, missing-input reporting and readiness; you write the arithmetic and the limitations.

A method that cites a published source and comes with a worked example from the literature is the
most useful kind of contribution.

## Why does a method report zero instead of failing?

Because zero is sometimes the honest answer. Berkus with nothing scored is a genuine floor — no
risk has been demonstrated as retired — and the result says so in its limitations rather than
pretending the company is worthless.

A method that genuinely *cannot* run raises `MissingInput` naming the fields, and `run_all` collects
those into `failures` rather than letting one gap stop the rest.

## What currencies does it handle?

Whatever you tell it. The engine carries a currency label and does no conversion:

```python
>>> from openvaluation import CalcContext, Engine
>>> engine = Engine(ctx=CalcContext(currency="EUR"))

```

Keep your benchmark data in the same currency as the company's figures. The package will not catch
a mismatch, because it cannot tell the difference between €2M and $2M.

## Is it stable? Will the numbers change under me?

The arithmetic is deterministic — same input, same output, no model in the loop, no network. Where a
method needs today's date it reads `CalcContext.as_of` instead of the clock, so a valuation can be
reproduced months later.

Behaviour changes go in the [changelog](../CHANGELOG.md). The default benchmark figures are the one
thing that should change, and any result touching them is labelled.

---

*[openvaluation](../README.md) · MIT licensed · Last updated 2026-08-21*
