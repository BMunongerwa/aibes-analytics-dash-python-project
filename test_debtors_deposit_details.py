import unittest
from datetime import date

from apps.debtors import (
    build_debtors_deposit_details_query,
    build_debtors_deposit_details_table_segments,
    build_instalments_activity_query,
    get_week_bounds,
)


class WeekBoundsTest(unittest.TestCase):
    def test_week_bounds_use_monday_to_sunday(self):
        start, end = get_week_bounds("2026-07-22")

        self.assertEqual(start, date(2026, 7, 20))
        self.assertEqual(end, date(2026, 7, 26))

    def test_build_instalments_activity_query_includes_paid_filter(self):
        query = build_instalments_activity_query(date(2026, 1, 1), date(2026, 1, 31))

        self.assertIn("WITH paid_transactions", query)
        self.assertIn("transaction_type_id = 3", query)
        self.assertIn("suspense = 1", query)
        self.assertIn("posted = 0", query)
        self.assertIn("payment_title_id = 2", query)
        self.assertIn("LEFT JOIN paid_transactions pt", query)


class DepositDetailsQueryTest(unittest.TestCase):
    def test_build_debtors_deposit_details_query_includes_project_metrics(self):
        query = build_debtors_deposit_details_query(date(2026, 1, 1), date(2026, 1, 31))

        self.assertIn("existing_deposit_count", query)
        self.assertIn("new_part_deposit_count", query)
        self.assertIn("new_full_deposit_count", query)
        self.assertIn("existing_deposit_paid_customers", query)
        self.assertIn("new_part_deposit_paid_customers", query)
        self.assertIn("new_full_deposit_paid_customers", query)
        self.assertIn("existing_deposit_value_of_invoice", query)
        self.assertIn("existing_deposit_amount", query)
        self.assertIn("new_part_deposit_value_of_invoice", query)
        self.assertIn("new_part_deposit_amount", query)
        self.assertIn("new_full_deposit_value_of_invoice", query)
        self.assertIn("new_full_deposit_amount", query)
        self.assertIn("payment_category_id IN (3, 4)", query)
        self.assertIn("payment_category_id = 2", query)
        self.assertIn("payment_category_id IN (9, 10)", query)
        self.assertIn("paid_existing_deposit_transactions", query)
        self.assertIn("paid_new_part_deposit_transactions", query)
        self.assertIn("paid_new_full_deposit_transactions", query)
        self.assertIn("filtered_transactions", query)

    def test_build_debtors_deposit_details_table_segments_groups_by_project(self):
        rows = [
            ("Alpha", 2, 1, 120.0, 90.0, 3, 2, 180.0, 140.0, 4, 3, 240.0, 200.0),
            ("Beta", 1, 0, 60.0, 0.0, 1, 1, 90.0, 90.0, 0, 0, 0.0, 0.0),
        ]

        segments = build_debtors_deposit_details_table_segments(rows)

        self.assertEqual([segment["project_name"] for segment in segments], ["Alpha", "Beta"])
        self.assertEqual([row["deposit_type"] for row in segments[0]["rows"]], [
            "Existing Deposit",
            "New Part Deposit",
            "New Full Deposit",
        ])
        self.assertEqual(segments[0]["rows"][0]["customer_count"], 2)
        self.assertEqual(segments[0]["rows"][1]["paid"], 2)
        self.assertEqual(segments[0]["rows"][0]["value_of_invoice"], 120.0)
        self.assertEqual(segments[0]["rows"][1]["amount"], 140.0)
        self.assertEqual(segments[1]["rows"][2]["customer_count"], 0)
        self.assertEqual(segments[1]["rows"][2]["amount"], 0.0)


if __name__ == "__main__":
    unittest.main()
