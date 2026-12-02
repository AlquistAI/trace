package tiny.orders.total

total := sum([t | some item in input.items; t := item.qty * item.price])

skus := [item.sku | some item in input.items]
