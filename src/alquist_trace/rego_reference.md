# Rego v1 reference card

OPA 1.x reads Rego v1 by default; no `import rego.v1` or `future.keywords` is needed.

## Rules

- Constant: `max_size := 10`. Boolean rule: `too_big if input.size > max_size` (value `true`, else undefined).
- Value with a condition: `price := 120 if { input.tier == "gold" }`. A body of one expression may drop the braces.
- `if` is required before every body; `p { ... }` is a syntax error in v1.
- `default permitted := false` gives a value when no definition of the rule applies. The default value must be a
  constant, not a reference or a variable.
- Else chain, first match wins: `level := "high" if input.score > 80 else := "low"`. The last `else` without
  `if` is the fallback.
- Multi-value set: `errors contains "size" if too_big`. A set with no matching definition is empty.
- Object: `limits[kind] := days if { some kind, days in table }`.
- Function: `discounted(price, pct) := price * (100 - pct) / 100`, called as `discounted(input.price, 10)`.
- Several definitions of one rule are joined by OR. A complete rule (`:=`) that ends up with two different values
  is an `eval_conflict_error`: make the conditions exclusive or use `else`.

## Truth and undefined

- A body that does not hold leaves the rule undefined, not false. Use `default` or `else` for a value that must
  always exist.
- Every expression in a body must hold (AND). A body means "for some binding", not "for all": use `every`.
- `not expr` is true when `expr` is false or undefined. Variables in a negated expression must be bound elsewhere.
- Comparing with a missing input field is undefined, so `input.missing != 1` does not hold either.

## Operators and iteration

- `:=` declares a local (once per rule, no reuse before it); `==` compares; `=` unifies (avoid it).
- `x in coll` is a membership test; `some x in coll`, `some i, x in arr` and `some k, v in obj` iterate.
- `every x in coll { x > 0 }` holds for an empty collection; it binds nothing outside its block.
- Comprehensions, never undefined: `[x | some x in xs; x > 1]`, `{x | ...}`, `{k: v | ...}`.
- `<`, `>`, `<=`, `>=` also order strings, so ISO dates compare as text: `input.date >= "2025-01-01"`.
- `/` gives a decimal when needed (`7 / 2` is `3.5`, `6 / 2` is `3`); `%` is the remainder.

## Built-ins you are likely to need

- Collections: `count`, `sum`, `max`, `min`, `sort`, `product`, `union(sets)`, `intersection(sets)`,
  `array.concat(a, b)`, `object.get(obj, key, fallback)`, `numbers.range(a, b)` (both ends included).
- Numbers: `abs`, `round` (`round(2.5)` is `3`), `ceil`, `floor`.
- Strings: `concat(sep, xs)`, `sprintf(fmt, [args])`, `startswith(s, prefix)`, `endswith`, `contains(s, part)`,
  `lower`, `upper`, `split`, `substring(s, offset, length)`.
- Time: `time.parse_ns("2006-01-02", "2025-01-31")` (nanoseconds), `time.date(ns)` (`[year, month, day]`),
  `time.add_date(ns, years, months, days)`, `time.diff(ns1, ns2)`, `time.weekday(ns)`. Whole days between two
  dates: the difference of their `time.parse_ns` values divided by `86400000000000`.

## Pitfalls

- `input` and `data` cannot be rule or variable names, and a rule named like a built-in shadows it (a rule `div`
  breaks every `/` in the module).
- A built-in that fails (for example `time.parse_ns` on a malformed date) makes its expression undefined.
- Sets come back from OPA as JSON arrays; their order carries no meaning.
- Removed in v1: `any`, `all`, `re_match`, `set_diff`, `net.cidr_overlap` and the `cast_*` built-ins.
