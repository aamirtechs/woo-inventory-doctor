# woo-inventory-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/woo-inventory-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/woo-inventory-doctor/issues)

A zero-dependency Python CLI that audits a WooCommerce
inventory/stock CSV export for the mistakes that quietly cost
sales: stock gone negative from overselling, stock tracked at
the wrong level (on the variable parent instead of its
variations, or not tracked on a variation at all), duplicate
SKUs, missing SKUs, products published with zero stock, stock
below the reorder point, unparseable quantities, and malformed
rows.

Overselling is the expensive one: WooCommerce lets an order
through when stock is wrong, and the store finds out from an
angry customer instead of from the dashboard. A refund that
never restocks the item is the quiet version of the same
problem: the shelf looks empty, the product looks dead, and
nobody notices for weeks. The usual fixes are one product at
a time in the dashboard. This tool is the offline audit: it
reads the exported CSV, flags every problem with a rule name
and a severity, prints a per-product summary and totals, and
never touches your store.

## Install

Requires Python 3.10 or newer. No dependencies beyond the standard
library.

```bash
pip install woo-inventory-doctor
```

Or run it straight from the source checkout:

```bash
python3 woo_inventory_doctor.py examples/inventory.csv
```

## Input format

A CSV export with a header row. Columns used:
`product_id`, `sku`, `product_name`, `type`, `parent_id`,
`status`, `stock_quantity`, `stock_status`, `manage_stock`,
`reorder_point`, `last_stock_change`. WooCommerce aliases
work too (`Product ID`, `SKU`, `Stock Quantity`, `Stock
Status`, `Manage Stock`, `Reorder Point`), and snake_case
headers. Extra columns are ignored, so a full export works
as-is. A UTF-8 BOM header is handled. Quantities are whole
numbers; a quantity like `many` or `2.5` is an error, not a
guess.

```csv
product_id,sku,product_name,type,parent_id,status,stock_quantity,stock_status,manage_stock,reorder_point,last_stock_change
PROD-101,WIDGET-001,Monthly Widget Box,simple,,publish,25,instock,yes,10,2026-11-10
PROD-102,WIDGET-002,Monthly Widget Box Large,simple,,publish,-3,instock,yes,5,2026-11-12
PROD-103,GADGET-001,Annual Pro Plan Gadget,simple,,publish,0,instock,yes,5,2026-11-01
```

## What it checks

Errors, the ones that break selling or the data:

* `negative-stock`: a stock quantity below zero, usually from
  overselling.
* `zero-stock-published`: a published product with zero stock,
  so customers can find a product they cannot buy.
* `stock-at-parent-level`: a variable product tracking stock
  itself, when stock belongs on its variations.
* `duplicate-sku`: the same SKU used by more than one product.
* `missing-sku`: a product with no SKU, so it cannot be
  matched to orders or supplier lists.
* `duplicate-product-id`, `missing-product-id`: products
  listed twice, or rows that cannot be identified.
* `unparseable-quantity`: a stock quantity that is not a
  whole number.
* `invalid-reorder-point`: a reorder point that is not a whole
  number, or is below zero.
* `invalid-stock-status`: a stock status that is not instock,
  outofstock, or onbackorder.
* `invalid-status`, `invalid-type`, `invalid-manage-stock`: a
  status, product type, or manage-stock flag outside the
  accepted values.
* `invalid-date`, `future-date`: an unparseable last stock
  change date, or one in the future.

Warnings, patterns worth investigating:

* `below-reorder-point`: stock quantity below the reorder
  point, so the product is about to run out.
* `stock-status-mismatch`: stock status instock with zero or
  negative stock, or outofstock with stock on hand.
* `variation-not-tracked`: a variation that does not track
  stock, so its quantity is meaningless.
* `missing-product-name`: a product with no name, so nobody
  can tell what it is.

The report also prints a per-product summary (id, SKU,
quantity, stock status, and error and warning counts) and
totals: total units on hand, products below the reorder
point, products out of stock, and zero-stock published
products.

## Usage

```bash
python3 woo_inventory_doctor.py examples/inventory.csv --as-of 2026-11-15
```

Captured output:

```
ERROR [negative-stock] PROD-102: stock quantity -3 is below zero, usually from overselling
WARNING [below-reorder-point] PROD-102: stock quantity -3 is below the reorder point 5
WARNING [stock-status-mismatch] PROD-102: stock status is instock but the quantity is -3
ERROR [zero-stock-published] PROD-103: product is published with zero stock, so customers can find a product they cannot buy
WARNING [below-reorder-point] PROD-103: stock quantity 0 is below the reorder point 5
WARNING [stock-status-mismatch] PROD-103: stock status is instock but the quantity is 0
ERROR [stock-at-parent-level] PROD-104: variable product tracks stock itself, but stock belongs on its variations
WARNING [variation-not-tracked] PROD-105: variation does not track stock, so its quantity is meaningless
ERROR [duplicate-sku] PROD-106: SKU WIDGET-001 is used by more than one product
ERROR [missing-sku] PROD-107: product has no SKU, so it cannot be matched to orders or supplier lists
WARNING [below-reorder-point] PROD-108: stock quantity 2 is below the reorder point 10
ERROR [unparseable-quantity] PROD-110: stock quantity is not a whole number: 'many'
ERROR [invalid-reorder-point] PROD-111: reorder point is not a whole number: 'five'
ERROR [invalid-stock-status] PROD-112: stock status 'available' is not instock, outofstock, or onbackorder
WARNING [below-reorder-point] PROD-113: stock quantity 4 is below the reorder point 5
WARNING [stock-status-mismatch] PROD-113: stock status is outofstock but the quantity is 4
WARNING [missing-product-name] PROD-114: product has no name, so nobody can tell what it is
ERROR [invalid-date] PROD-115: last stock change is not a YYYY-MM-DD date: '2026-13-01'
WARNING [below-reorder-point] PROD-115: stock quantity 3 is below the reorder point 5
ERROR [future-date] PROD-116: last stock change 2026-12-01 is in the future
ERROR [duplicate-product-id] PROD-101: product id PROD-101 is listed more than once
ERROR [missing-product-id] (no id): row has no product id, so the product cannot be identified

Products:
  PROD-101     WIDGET-001     qty 25    instock     1 error
  PROD-102     WIDGET-002     qty -3    instock     1 error, 2 warnings
  PROD-103     GADGET-001     qty 0     instock     1 error, 2 warnings
  PROD-104     GADGET-002     qty 40    instock     1 error
  PROD-105     GADGET-002-A   qty 12    instock     1 warning
  PROD-106     WIDGET-001     qty 8     instock     1 error
  PROD-107                    qty 5     instock     1 error
  PROD-108     CRATE-001      qty 2     instock     1 warning
  PROD-109     CRATE-002      qty 0     outofstock  clean
  PROD-110     SNACK-001      qty ?     instock     1 error
  PROD-111     SNACK-002      qty 6     instock     1 error
  PROD-112     SNACK-003      qty 9     available   1 error
  PROD-113     SNACK-004      qty 4     outofstock  2 warnings
  PROD-114     TOOL-000       qty 7     instock     1 warning
  PROD-115     TOOL-001       qty 3     instock     1 error, 1 warning
  PROD-116     TOOL-002       qty 5     instock     1 error
  (no id)      ORPHAN-001     qty 5     instock     1 error

Total units on hand: 138
Products below reorder point: 5
Products out of stock: 2
Zero-stock published products: 1

Products: 18, findings: 22, errors: 12, warnings: 10
```

The sample has 18 products and 22 findings. The story it
tells: one product is at -3 stock from overselling, one is
published with zero stock, one variable product tracks stock
at the parent level, one SKU is used twice, one product has
no SKU at all, and five products sit below their reorder
point.

Use it as a CI gate: `--check` exits 1 when any error is found,
and 0 otherwise. On the sample above it exits 1:

```bash
python3 woo_inventory_doctor.py examples/inventory.csv --as-of 2026-11-15 --check
```

On `examples/clean.csv`, five clean products, it exits 0:

```

Products:
  PROD-201     WIDGET-101     qty 25    instock     clean
  PROD-202     GADGET-101     qty 40    instock     clean
  PROD-203     CRATE-101      qty 12    instock     clean
  PROD-204     CRATE-102      qty 0     outofstock  clean
  PROD-205     GADGET-102     qty ?     instock     clean

Total units on hand: 77
Products below reorder point: 0
Products out of stock: 1
Zero-stock published products: 0

Products: 5, findings: 0, errors: 0, warnings: 0
All products clean.
```

With `--strict`, `--check` also fails on warnings: a file with
warnings only (two products below the reorder point, an
untracked variation, and a status mismatch) exits 0 under
`--check` and 1 under `--check --strict`. `--json` emits the
summary, the per-product list, and findings as JSON, and
`--out` writes the report to a file.

Tune the reorder point to your purchasing process: a row with
no reorder point of its own uses `--reorder-point`. Blanking
the reorder point on one sample row drops the findings from
22 to 21, and `--reorder-point 10` raises them to 23, because
two more rows fall below 10.

## Options

| Flag | Meaning |
| --- | --- |
| `--reorder-point` | Reorder point used when a row has none of its own (default: 0) |
| `--as-of` | Reference date YYYY-MM-DD for future-date checks (default: today) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A quantity exactly at the reorder point is not flagged; it
  must be strictly below the reorder point.
* A quantity of zero on a draft product is clean; only
  published products are flagged for zero stock.
* Stock checks (zero-stock-published, below-reorder-point,
  stock-status-mismatch) only apply when the product manages
  stock. A product with manage stock off has no meaningful
  quantity, so those rules stay quiet.
* A negative quantity is always an error, even when the
  product does not manage stock, because a negative number
  is bad data either way.
* The per-product summary merges duplicate product ids into
  one line, with the error and warning counts summed across
  both rows.
* Total units on hand sums every parseable quantity,
  including negative ones, so a -3 from overselling lowers
  the total. Unparseable quantities are skipped.
* A row with no product id is reported as `(no id)` and still
  gets its other findings.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

50 tests, all passing: every rule, error and warning severities,
header aliases and BOM handling, reorder point flag behaviour
and boundaries, per-product summary and totals, summary
counts, JSON output shape, `--check` and `--strict` exit
codes, and the three sample files with their exact finding
counts.

## License

MIT. See [LICENSE](LICENSE).
