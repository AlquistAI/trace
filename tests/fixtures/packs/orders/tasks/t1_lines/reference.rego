package tiny.orders.lines

lines contains {"sku": item.sku, "total": item.qty * item.price} if some item in input.items

default ok := false

ok if {
	every line in lines {
		line.total <= 100
	}
}
