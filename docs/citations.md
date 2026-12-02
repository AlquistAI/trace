# Citations: linking a policy to source lines

A citation ties a rule of the policy to the lines of a norm document it implements. Trace checks each one after
the run; the web makes it clickable.

## Syntax

A citation is a Rego comment directly above the rule it supports:

```
# [[<document file name>:<from>-<to>]] "<quoted text>"
```

Line numbers are 1-based lines of the norm document, and a single line is written `12-12`. Several citation lines
may precede one rule, and a long quote may continue on further comment lines. Citations are comments, so the
policy stays valid Rego. Rules without a citation (defaults, helpers) are allowed and reported as *uncited*.

## The prompt snippet

Every prompt asks for citations with this text (from `src/alquist_trace/prompt.py`):

````
Directly above each rule that implements a norm, put one comment line per clause it relies on:

# [[<document file name>:<from>-<to>]] "<quoted text>"

The document is the file name of a norm document, the line numbers are those shown in front of its lines (write
one line as `12-12`), and the quoted text is copied word for word from those lines. When a rule relies on a
definition, an amendment or an exception, cite that too. Defaults and helper rules need no citation.
````

The norm documents in the prompt are shown with their line numbers, so the model can cite them.

## Worked example

From `examples/t1_loan_answer.md`, for the demo pack:

```rego
# [[02_definitions.md:12-12]] "High-Value Equipment means an item of Equipment whose replacement value is 2,000 EUR or more."
# [[03_memo_2026_05.md:7-8]] "With effect from 1 June 2026, the threshold in the definition of High-Value Equipment is lowered from 2,000 EUR to 1,500 EUR."
high_value_threshold := 1500 if input.today >= "2026-06-01"

else := 2000

# [[01_equipment_policy.md:14-14]] "A loan of Equipment shall not exceed 14 calendar days."
violations contains "2.1" if input.days > max_days
```

Both citations of `high_value_threshold` are *valid*: each quote is found on the cited lines. The quote may be near
verbatim, so differences in whitespace and Markdown are tolerated. The citation of the `"2.1"` rule cites line 14,
but the quote is on line 15. Trace finds the quote and *repairs* the citation to `15-15`.

## Invalid citations

A citation is *invalid* when it:

- is malformed;
- names a document that is not in the norm pack;
- has no quote, or a quote that is not in the document;
- has a quote that changes a number of the source.

An invalid citation is a warning and never fails a run. In the web it shows as plain text with a warning marker,
and the rule appears in the list of rules with warnings. In `citations.json` it has `status: invalid` and a
`reason`. A rule's status is the worst of its citations'. `trace eval` counts a cited rule as valid when all of
its citations are valid or repaired.
