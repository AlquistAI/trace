# Equipment return check

Context: the equipment desk asks the policy when an item of Equipment comes back from a loan.

Decision: implement the Harbourlight Studios rules on the condition of returned Equipment, the reporting of
damage and the fee for a late return.

Output: `package harbourlight.equipment.returns` with `fee` (number, the late-return fee in EUR, `0` when none is
charged) and `violations` (set of the numbers of the violated clauses of the Equipment Loan Policy as strings,
e.g. `"4.1"`). An item returned damaged violates clause `"3.1"`.

Input: see the schema; all dates are calendar dates without a time of day.
