Here is the policy for the equipment loan check. The memo lowers the high-value threshold for loans requested
from 1 June 2026, and a Permanent Employee may borrow for 30 days instead of 14.

```rego
package harbourlight.equipment.loan

default allow := false

allow if count(violations) == 0

# [[02_definitions.md:7-8]] "Permanent Employee means an Employee on an indefinite contract who has completed at least 3 months of employment."
permanent if {
	input.contract == "indefinite"
	input.months_employed >= 3
}

# [[01_equipment_policy.md:17-17]] "As an exception to 2.1, a Permanent Employee may borrow Equipment for up to 30 calendar days."
max_days := 30 if permanent

else := 14

# [[02_definitions.md:12-12]] "High-Value Equipment means an item of Equipment whose replacement value is 2,000 EUR or more."
# [[03_memo_2026_05.md:7-8]] "With effect from 1 June 2026, the threshold in the definition of High-Value Equipment is lowered from 2,000 EUR to 1,500 EUR."
high_value_threshold := 1500 if input.today >= "2026-06-01"

else := 2000

# [[01_equipment_policy.md:14-14]] "A loan of Equipment shall not exceed 14 calendar days."
violations contains "2.1" if input.days > max_days

# [[01_equipment_policy.md:19-19]] "High-value items always need a manager's sign-off."
violations contains "2.3" if {
	input.item_value >= high_value_threshold
	not input.manager_approved
}

# [[01_equipment_policy.md:21-22]] "An Employee shall not hold more than 3 items of Equipment on loan at the same time, counting the item requested."
violations contains "2.4" if input.items_held + 1 > 3
```
