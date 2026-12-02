package harbourlight.equipment.returns

day_ns := ((24 * 60) * 60) * 1000000000

date_ns(date) := time.parse_ns("2006-01-02", date)

# Policy 4.1: a return after the Due date is late
days_late := (date_ns(input.returned) - date_ns(input.due)) / day_ns

# Definitions: High-Value Equipment, threshold lowered by Memo 2026/05 §2, decided at the request date (Policy 4.3)
high_value_threshold := 1500 if input.requested >= "2026-06-01"

else := 2000

# Policy 4.2 and 4.3
daily_fee := 25 if input.item_value >= high_value_threshold

else := 10

# Policy 4.2: the first day after the Due date is not charged
charged_days := days_late - 1 if days_late > 1

else := 0

# Policy 4.4: never more than the Replacement value
fee := min([charged_days * daily_fee, input.item_value])

violations contains "3.1" if input.damaged

violations contains "3.2" if {
	input.damaged
	input.damage_report_working_days > 2
}

violations contains "4.1" if days_late > 0
