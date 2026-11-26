# Good first issues

Seeded issues for new contributors. File each one on GitHub with the
`good first issue` and `help wanted` labels.

## 1. Flag products whose stock has not moved in 90 days

Title: Warn on stale stock for published products

Description: The tool flags a last stock change date in the
future, but it never notices stock that has not moved for
months. Add a warning when a published, stock-managed
product has a last_stock_change date more than 90 days before
--as-of, so a store can spot dead stock and slow movers
instead of discovering them during a manual stocktake.

Difficulty: Easy

Acceptance criteria: a sample file with a product last changed
120 days ago gets the new warning; a product changed 10 days
ago stays clean; a product with no last_stock_change date is
skipped, not flagged; a test covers all three cases; README
documents the rule.

## 2. Add a stock value estimate to the totals

Title: Show total stock value in the report

Description: The report prints total units on hand, but a
store owner wants one number for the money sitting on the
shelf. Add an optional --price-file flag that takes a CSV of
product_id and price, and print a total stock value line:
the sum of quantity times price over the products with a
parseable quantity and a known price. Products with no price
are listed as unpriced, not silently dropped.

Difficulty: Medium

Acceptance criteria: the sample file values at the sum of
quantity times price over the priced products, with a test
that checks the total against a small example price file; a
product with no price is listed as unpriced; a missing price
file exits 2 with a clear error; a test checks the value;
README documents the flag.

## 3. Cross-check stock against a refunds file

Title: Flag products with refunds that never restocked

Description: Stock drift often starts with a refund that
never restocked the item. Add an optional --refunds-file flag
that takes a CSV of refunded product SKUs and quantities.
Flag any product whose refunded quantity exceeds its current
stock by more than the reorder point, with the refunded
quantity in the message, so a store can tell a real
shortage from a restock that never happened.

Difficulty: Medium

Acceptance criteria: a refunds file flags the sample product
with 12 refunded units against 2 on hand; a product with no
refunds stays clean; a missing refunds file exits 2 with a
clear error; a test covers both cases; README documents the
flag.

## 4. Add a reorder list to the output

Title: Print a plain-text reorder list for products below the point

Description: The report flags products below the reorder
point one by one, but a buyer needs a single list to work
through. Add an optional --reorder-list flag that prints a
compact list of the products below the reorder point (SKU,
product name, quantity on hand, reorder point), sorted by
quantity ascending, so the buyer can start with the emptiest
shelf first.

Difficulty: Medium

Acceptance criteria: the sample file lists the 5 products
below the reorder point, starting with the -3 stock product;
a file with nothing below the point prints an empty list
note; a test checks the ordering with two below-point rows;
README documents the flag.
