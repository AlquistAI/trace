package harbourlight.equipment.loan

default allow := false

allow if count(violations) == 0

# Definitions: Permanent Employee
permanent if {
	input.contract == "indefinite"
	input.months_employed >= 3
}

# Policy 2.1 and its exception 2.2
max_days := 30 if permanent

else := 14

# Definitions: High-Value Equipment, threshold lowered by Memo 2026/05 §2
high_value_threshold := 1500 if input.today >= "2026-06-01"

else := 2000

violations contains "2.1" if input.days > max_days

violations contains "2.3" if {
	input.item_value >= high_value_threshold
	not input.manager_approved
}

violations contains "2.4" if input.items_held + 1 > 3
