# Changelog

## 1.0.0 - 2026-11-16

Initial release.

* Inventory audit over a WooCommerce inventory/stock CSV
  export: negative stock from overselling, zero-stock
  published products, stock tracked at the wrong level
  (variable parent or untracked variation), duplicate and
  missing SKUs, stock below the reorder point, stock status
  mismatches, unparseable quantities, and malformed rows.
* Per-product summary (id, SKU, quantity, stock status, and
  error and warning counts) and totals: total units on hand,
  products below the reorder point, products out of stock,
  and zero-stock published products.
* Findings carry a code, rule name, severity (error or warning),
  and message; errors and warnings are counted in the summary.
* Text and --json output, --out file output, overridable
  reorder point (--reorder-point, --as-of), and a --check CI
  gate that exits 1 on errors (and on warnings with --strict).
* Zero dependencies, Python 3.10 or newer.
