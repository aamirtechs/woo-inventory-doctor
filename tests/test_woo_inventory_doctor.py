"""Tests for woo_inventory_doctor."""

import json
import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import woo_inventory_doctor as wid

AS_OF = date(2026, 11, 15)


def options(**overrides):
    """Audit options, with clean defaults."""
    base = {
        "reorder_point": 0,
        "as_of": AS_OF,
    }
    base.update(overrides)
    return base


def row(**overrides):
    """One product row, with clean defaults."""
    base = {"product_id": "PROD-2001",
            "sku": "WIDGET-001",
            "product_name": "Monthly Widget Box",
            "type": "simple",
            "parent_id": "",
            "status": "publish",
            "stock_quantity": "25",
            "stock_status": "instock",
            "manage_stock": "yes",
            "reorder_point": "10",
            "last_stock_change": "2026-11-10"}
    base.update(overrides)
    return base


def codes(findings, rule=None):
    """Finding rules, optionally filtered to one rule."""
    return [f.rule for f in findings
            if rule is None or f.rule == rule]


def severities(findings, rule):
    """Severities of findings for one rule."""
    return [f.severity for f in findings if f.rule == rule]


def run(rows, **overrides):
    """Audit rows and return (findings, report, summary)."""
    findings, report = wid.audit(rows, options(**overrides))
    return findings, report, wid.summarize(findings, report)


class TestParseHelpers(unittest.TestCase):
    def test_parse_int(self):
        self.assertEqual(wid.parse_int("25", "quantity"), 25)
        self.assertEqual(wid.parse_int("-3", "quantity"), -3)
        self.assertIsNone(wid.parse_int("", "quantity"))
        self.assertIsNone(wid.parse_int(None, "quantity"))
        with self.assertRaises(ValueError):
            wid.parse_int("many", "quantity")
        with self.assertRaises(ValueError):
            wid.parse_int("2.5", "quantity")

    def test_parse_manage_stock(self):
        self.assertIs(wid.parse_manage_stock("yes", "x"), True)
        self.assertIs(wid.parse_manage_stock("TRUE", "x"), True)
        self.assertIs(wid.parse_manage_stock("1", "x"), True)
        self.assertIs(wid.parse_manage_stock("no", "x"), False)
        self.assertIs(wid.parse_manage_stock("false", "x"), False)
        self.assertIs(wid.parse_manage_stock("0", "x"), False)
        self.assertIsNone(wid.parse_manage_stock("", "x"))
        self.assertIsNone(wid.parse_manage_stock(None, "x"))
        with self.assertRaises(ValueError):
            wid.parse_manage_stock("maybe", "x")

    def test_parse_date(self):
        self.assertEqual(wid.parse_date("2026-09-15", "x"),
                         date(2026, 9, 15))
        self.assertIsNone(wid.parse_date("", "x"))
        self.assertIsNone(wid.parse_date(None, "x"))
        with self.assertRaises(ValueError):
            wid.parse_date("15/09/2026", "x")

    def test_normalise_header(self):
        self.assertEqual(wid.normalise_header("Stock Quantity"),
                         "stockquantity")
        self.assertEqual(wid.normalise_header("SKU"), "sku")


class TestCleanRow(unittest.TestCase):
    def test_clean_row_has_no_findings(self):
        findings, report, summary = run([row()])
        self.assertEqual(findings, [])
        self.assertEqual(summary["products"], 1)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)

    def test_draft_zero_stock_is_clean(self):
        findings, _, _ = run([row(status="draft",
                                  stock_quantity="0",
                                  stock_status="outofstock",
                                  reorder_point="0")])
        self.assertEqual(findings, [])

    def test_untracked_zero_stock_is_clean(self):
        findings, _, _ = run([row(stock_quantity="0",
                                  manage_stock="no")])
        self.assertEqual(findings, [])

    def test_variable_without_stock_is_clean(self):
        findings, _, _ = run([row(type="variable",
                                  stock_quantity="",
                                  manage_stock="no")])
        self.assertEqual(findings, [])

    def test_quantity_at_reorder_point_is_clean(self):
        findings, _, _ = run([row(stock_quantity="10",
                                  reorder_point="10")])
        self.assertEqual(findings, [])


class TestStockRules(unittest.TestCase):
    def test_negative_stock_is_error(self):
        findings, _, summary = run([row(stock_quantity="-3")])
        self.assertEqual(codes(findings), ["negative-stock",
                                           "below-reorder-point",
                                           "stock-status-mismatch"])
        self.assertEqual(severities(findings, "negative-stock"),
                         ["error"])
        self.assertEqual(summary["errors"], 1)

    def test_zero_stock_published_is_error(self):
        findings, _, _ = run([row(stock_quantity="0")])
        self.assertIn("zero-stock-published", codes(findings))
        self.assertEqual(severities(findings,
                                    "zero-stock-published"),
                         ["error"])

    def test_below_reorder_point_is_warning(self):
        findings, _, _ = run([row(stock_quantity="2",
                                  reorder_point="10")])
        self.assertEqual(codes(findings), ["below-reorder-point"])
        self.assertEqual(severities(findings,
                                    "below-reorder-point"),
                         ["warning"])

    def test_no_reorder_point_means_no_below_warning(self):
        findings, _, _ = run([row(stock_quantity="1",
                                  reorder_point="")],
                             reorder_point=0)
        self.assertEqual(findings, [])

    def test_flag_reorder_point_applies_when_row_has_none(self):
        findings, _, _ = run([row(stock_quantity="3",
                                  reorder_point="")],
                             reorder_point=5)
        self.assertEqual(codes(findings), ["below-reorder-point"])

    def test_row_reorder_point_beats_flag(self):
        findings, _, _ = run([row(stock_quantity="3",
                                  reorder_point="2")],
                             reorder_point=5)
        self.assertEqual(findings, [])

    def test_stock_status_mismatch_instock_zero(self):
        findings, _, _ = run([row(stock_quantity="0",
                                  status="draft")])
        self.assertEqual(codes(findings),
                         ["below-reorder-point",
                          "stock-status-mismatch"])

    def test_stock_status_mismatch_outofstock_positive(self):
        findings, _, _ = run([row(stock_quantity="4",
                                  stock_status="outofstock")])
        self.assertIn("stock-status-mismatch", codes(findings))

    def test_onbackorder_with_stock_is_clean(self):
        findings, _, _ = run([row(stock_status="onbackorder")])
        self.assertEqual(findings, [])


class TestLevelRules(unittest.TestCase):
    def test_stock_at_parent_level_is_error(self):
        findings, _, _ = run([row(type="variable",
                                  manage_stock="yes")])
        self.assertEqual(codes(findings), ["stock-at-parent-level"])
        self.assertEqual(severities(findings,
                                    "stock-at-parent-level"),
                         ["error"])

    def test_variation_not_tracked_is_warning(self):
        findings, _, _ = run([row(type="variation",
                                  parent_id="PROD-2000",
                                  manage_stock="no")])
        self.assertEqual(codes(findings),
                         ["variation-not-tracked"])
        self.assertEqual(severities(findings,
                                    "variation-not-tracked"),
                         ["warning"])

    def test_tracked_variation_is_clean(self):
        findings, _, _ = run([row(type="variation",
                                  parent_id="PROD-2000",
                                  manage_stock="yes")])
        self.assertEqual(findings, [])


class TestIdentityRules(unittest.TestCase):
    def test_missing_product_id_is_error(self):
        findings, _, _ = run([row(product_id="")])
        self.assertIn("missing-product-id", codes(findings))

    def test_duplicate_product_id_is_error(self):
        findings, _, _ = run([row(), row(sku="WIDGET-002")])
        self.assertEqual(codes(findings, "duplicate-product-id"),
                         ["duplicate-product-id"])

    def test_missing_sku_is_error(self):
        findings, _, _ = run([row(sku="")])
        self.assertIn("missing-sku", codes(findings))

    def test_duplicate_sku_is_error(self):
        findings, _, _ = run([row(), row(product_id="PROD-2002")])
        self.assertEqual(codes(findings, "duplicate-sku"),
                         ["duplicate-sku"])

    def test_missing_product_name_is_warning(self):
        findings, _, _ = run([row(product_name="")])
        self.assertEqual(codes(findings),
                         ["missing-product-name"])
        self.assertEqual(severities(findings,
                                    "missing-product-name"),
                         ["warning"])


class TestValueRules(unittest.TestCase):
    def test_unparseable_quantity_is_error(self):
        findings, _, _ = run([row(stock_quantity="many")])
        self.assertEqual(codes(findings),
                         ["unparseable-quantity"])

    def test_invalid_reorder_point_is_error(self):
        findings, _, _ = run([row(reorder_point="five")])
        self.assertEqual(codes(findings),
                         ["invalid-reorder-point"])

    def test_negative_reorder_point_is_error(self):
        findings, _, _ = run([row(reorder_point="-1")])
        self.assertEqual(codes(findings),
                         ["invalid-reorder-point"])

    def test_invalid_stock_status_is_error(self):
        findings, _, _ = run([row(stock_status="available")])
        self.assertEqual(codes(findings),
                         ["invalid-stock-status"])

    def test_invalid_status_is_error(self):
        findings, _, _ = run([row(status="archived")])
        self.assertEqual(codes(findings), ["invalid-status"])

    def test_invalid_type_is_error(self):
        findings, _, _ = run([row(type="bundle")])
        self.assertEqual(codes(findings), ["invalid-type"])

    def test_invalid_manage_stock_is_error(self):
        findings, _, _ = run([row(manage_stock="maybe")])
        self.assertEqual(codes(findings),
                         ["invalid-manage-stock"])

    def test_invalid_date_is_error(self):
        findings, _, _ = run(
            [row(last_stock_change="2026-13-01")])
        self.assertEqual(codes(findings), ["invalid-date"])

    def test_future_date_is_error(self):
        findings, _, _ = run(
            [row(last_stock_change="2026-12-01")])
        self.assertEqual(codes(findings), ["future-date"])


class TestReport(unittest.TestCase):
    def test_totals(self):
        _, report, summary = run([
            row(),
            row(product_id="PROD-2002", sku="WIDGET-002",
                stock_quantity="2", reorder_point="10"),
            row(product_id="PROD-2003", sku="WIDGET-003",
                stock_quantity="0", stock_status="outofstock",
                status="draft", reorder_point="0"),
        ])
        self.assertEqual(summary["total_units"], 27)
        self.assertEqual(summary["below_reorder"], 1)
        self.assertEqual(summary["out_of_stock"], 1)
        self.assertEqual(summary["zero_stock_published"], 0)
        self.assertEqual(len(report["per_product"]), 3)

    def test_per_product_counts(self):
        _, report, _ = run([
            row(stock_quantity="-3"),
            row(product_id="PROD-2002", sku="WIDGET-002"),
        ])
        first = report["per_product"][0]
        self.assertEqual(first["product_id"], "PROD-2001")
        self.assertEqual(first["errors"], 1)
        self.assertEqual(first["warnings"], 2)
        self.assertEqual(report["per_product"][1]["errors"], 0)
        self.assertEqual(report["per_product"][1]["warnings"], 0)

    def test_duplicate_rows_share_per_product_entry(self):
        _, report, _ = run([row(), row(sku="WIDGET-002")])
        self.assertEqual(len(report["per_product"]), 1)
        self.assertEqual(report["per_product"][0]["errors"], 1)

    def test_total_units_skips_unparseable(self):
        _, _, summary = run([
            row(stock_quantity="many"),
            row(product_id="PROD-2002", sku="WIDGET-002",
                stock_quantity="5"),
        ])
        self.assertEqual(summary["total_units"], 5)


class TestOutput(unittest.TestCase):
    def test_format_text_sample_counts(self):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        path = os.path.join(base, "examples", "inventory.csv")
        rows = wid.read_csv(path)
        findings, report = wid.audit(rows, options())
        summary = wid.summarize(findings, report)
        self.assertEqual(summary["products"], 18)
        self.assertEqual(summary["findings"], 22)
        self.assertEqual(summary["errors"], 12)
        self.assertEqual(summary["warnings"], 10)
        self.assertEqual(summary["total_units"], 138)
        self.assertEqual(summary["below_reorder"], 5)
        self.assertEqual(summary["out_of_stock"], 2)
        self.assertEqual(summary["zero_stock_published"], 1)
        text = wid.format_text(findings, report, summary)
        self.assertIn("Products: 18, findings: 22, errors: 12, "
                      "warnings: 10", text)
        self.assertIn("Total units on hand: 138", text)

    def test_format_json_shape(self):
        findings, report, summary = run([row(stock_quantity="-3")])
        payload = json.loads(wid.format_json(findings, report,
                                             summary))
        self.assertEqual(payload["summary"]["errors"], 1)
        self.assertEqual(len(payload["findings"]), 3)
        self.assertEqual(payload["findings"][0]["rule"],
                         "negative-stock")
        self.assertEqual(payload["per_product"][0]["product_id"],
                         "PROD-2001")

    def test_clean_sample_is_clean(self):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        path = os.path.join(base, "examples", "clean.csv")
        rows = wid.read_csv(path)
        findings, report = wid.audit(rows, options())
        summary = wid.summarize(findings, report)
        self.assertEqual(summary["products"], 5)
        self.assertEqual(summary["findings"], 0)
        self.assertIn("All products clean.",
                      wid.format_text(findings, report, summary))

    def test_warnings_sample_counts(self):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        path = os.path.join(base, "examples", "warnings.csv")
        rows = wid.read_csv(path)
        findings, report = wid.audit(rows, options())
        summary = wid.summarize(findings, report)
        self.assertEqual(summary["products"], 4)
        self.assertEqual(summary["findings"], 4)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 4)


class TestReadCsv(unittest.TestCase):
    def test_header_aliases_and_bom(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False,
                encoding="utf-8") as handle:
            handle.write("\ufeffProduct ID,SKU,Product Name,Type,"
                         "Status,Stock Quantity,Stock Status,"
                         "Manage Stock,Reorder Point,"
                         "Last Stock Change\n")
            handle.write("PROD-9,SKU-9,Box,simple,publish,4,"
                         "instock,yes,2,2026-11-01\n")
            path = handle.name
        try:
            rows = wid.read_csv(path)
        finally:
            os.unlink(path)
        self.assertEqual(rows[0]["product_id"], "PROD-9")
        self.assertEqual(rows[0]["stock_quantity"], "4")
        findings, _, _ = run(rows)
        self.assertEqual(findings, [])

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            wid.read_csv("/nonexistent/inventory.csv")


class TestMain(unittest.TestCase):
    def test_main_check_exit_codes(self):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        sample = os.path.join(base, "examples", "inventory.csv")
        clean = os.path.join(base, "examples", "clean.csv")
        warnings_file = os.path.join(base, "examples",
                                     "warnings.csv")
        self.assertEqual(wid.main([sample, "--as-of",
                                   "2026-11-15", "--check"]), 1)
        self.assertEqual(wid.main([clean, "--as-of",
                                   "2026-11-15", "--check"]), 0)
        self.assertEqual(wid.main([warnings_file, "--as-of",
                                   "2026-11-15", "--check"]), 0)
        self.assertEqual(wid.main([warnings_file, "--as-of",
                                   "2026-11-15", "--check",
                                   "--strict"]), 1)

    def test_main_missing_file_exits_2(self):
        self.assertEqual(wid.main(["/nonexistent/x.csv"]), 2)

    def test_main_bad_as_of_exits_2(self):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        clean = os.path.join(base, "examples", "clean.csv")
        self.assertEqual(wid.main([clean, "--as-of",
                                   "15-11-2026"]), 2)

    def test_main_missing_product_id_column_exits_2(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False) as handle:
            handle.write("sku,name\nSKU-1,Box\n")
            path = handle.name
        try:
            self.assertEqual(wid.main([path]), 2)
        finally:
            os.unlink(path)

    def test_main_json_and_out(self):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        clean = os.path.join(base, "examples", "clean.csv")
        with tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False) as handle:
            out_path = handle.name
        try:
            code = wid.main([clean, "--as-of", "2026-11-15",
                             "--json", "--out", out_path])
            self.assertEqual(code, 0)
            with open(out_path, encoding="utf-8") as handle:
                payload = json.load(handle)
            self.assertEqual(payload["summary"]["findings"], 0)
        finally:
            os.unlink(out_path)


if __name__ == "__main__":
    unittest.main()
