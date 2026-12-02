# Equipment loan check

Context: the equipment desk asks the policy before it issues an item of Equipment on loan.

Decision: implement the Harbourlight Studios rules on the length of a loan, approval of high-value items
and the number of items an Employee may hold.

Output: `package harbourlight.equipment.loan` with `allow` (boolean, true iff there is no violation) and
`violations` (set of the numbers of the violated clauses of the Equipment Loan Policy as strings, e.g. `"2.1"`).
A loan longer than the borrower may have violates clause `"2.1"`.

Input: see the schema; `today` is the date the loan is requested.
