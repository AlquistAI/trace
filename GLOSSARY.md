# Alquist Trace

Turns written corporate norms into OPA Rego policies whose every rule can be traced back to the norm text it implements.

## Language

**Norm pack**:
A set of norm documents of one organisation (policies, definitions, annexes, amendments) that together govern its decisions.
_Avoid_: Corpus, dataset, inputs

**Norm document**:
One file of a norm pack, addressed by its file name and 1-based line numbers.
_Avoid_: Source file, attachment

**Task**:
A request to implement one decision the norm pack governs, given as a statement, an input schema, public examples and an output contract.
_Avoid_: Job, question, prompt

**Case**:
One input, shaped by the task's input schema, that a policy decides. Public examples and hidden tests are cases with a known expected result.
_Avoid_: Sample, instance, request

**Policy**:
The Rego module produced for one task.
_Avoid_: Output, report, result

**Rule**:
One Rego rule inside a policy; the unit that carries a citation.
_Avoid_: Statement, line

**Citation**:
A reference from a rule to a line range of a norm document, with the quoted text it relies on.
_Avoid_: Source, reference, link
