# Collections vs Sales Chart - Query Reference

## Overview
The Collections vs Sales chart uses three main SQL queries to fetch data. These queries are used in two places:
1. **Rendering the chart** - `render_collections_sales_content()` callback
2. **Displaying analysis modal** - `update_collections_sales_graph_modal()` callback

---

## Query Locations in Code

### File: `apps/dashboard.py`

#### 1. **Collections vs Sales Chart Rendering** (Line ~2048)
- **Function**: `render_collections_sales_content()`
- **Purpose**: Renders the pie/bar/table chart for Collections vs Sales
- **Location**: Around line 2048-2074

#### 2. **Collections Analysis Modal** (Line ~1158)
- **Function**: `update_collections_sales_graph_modal()`
- **Purpose**: Displays detailed analysis when user clicks on the chart, including:
  - Key metrics (Total Sales, Collections, Deposits, Installments, Outstanding Balance, % Achieved)
  - Analysis and recommendations
  - **SQL Queries displayed in an expandable accordion**

---

## The Three SQL Queries

### Query 1: DEPOSITS
```sql
SELECT COALESCE(SUM(deposit_amount), 0) AS total_deposit
FROM customer_accounts
WHERE {date_condition} AND deleted = 0
```
- **Table**: `customer_accounts`
- **Fetches**: Upfront deposit payments
- **Result Column**: `total_deposit`

### Query 2: INSTALLMENTS
```sql
SELECT COALESCE(SUM(amount), 0) AS total_installment
FROM customer_account_invoices
WHERE {transaction_date_condition} AND description = 'Instalment' AND deleted = 0
```
- **Table**: `customer_account_invoices`
- **Fetches**: Installment payments
- **Result Column**: `total_installment`
- **Filter**: Only "Instalment" descriptions

### Query 3: SALES VALUE
```sql
SELECT COALESCE(SUM(ca.stand_value), 0) AS total_sales_value
FROM customer_accounts ca
WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3
```
- **Table**: `customer_accounts` (aliased as `ca`)
- **Fetches**: Total stand values sold
- **Result Column**: `total_sales_value`
- **Filter**: Excludes sale_type_id = 3 (typically deferred/special sales)

---

## Date Condition Variables

The `{date_condition}` and `{transaction_date_condition}` placeholders are replaced based on the selected time filter:

| Time Filter | `date_condition` | `transaction_date_condition` |
|---|---|---|
| **yearly** | `YEAR(registration_date) = {year}` | `YEAR(transaction_date) = {year}` |
| **weekly** | `registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)` | `transaction_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)` |
| **daily** | `DATE(registration_date) = CURDATE()` | `DATE(transaction_date) = CURDATE()` |
| **alltime** | `1=1` (no date restriction) | `1=1` (no date restriction) |

---

## Modal Features

When user **clicks on the Collections vs Sales chart**, a modal opens showing:

### Metrics Cards
- **Total Sales Value**: Sum of all stand values
- **Total Collections**: Deposits + Installments combined
- **Deposits**: Upfront payments (% of collections)
- **Installments**: Ongoing payments (% of collections)
- **Outstanding Balance**: Remaining to collect
- **Collection Achieved**: Percentage of sales collected

### Analysis & Recommendations
Dynamic recommendations based on collection performance:
- ✅ Excellent (100% collected)
- 📈 Strong (80%+)
- 💡 Moderate (50-80%)
- ⚠️ Low (<50%) with action items

### Expandable SQL Queries
Users can click to expand and view the exact SQL queries used to calculate:
1. Deposits Query
2. Installments Query
3. Sales Value Query

---

## Data Flow

```
User clicks chart → toggle_collections_sales_graph_modal() 
    ↓
Modal opens → update_collections_sales_graph_modal() executes
    ↓
Three queries fetch data from database
    ↓
Metrics calculated (total_collections, remaining_value, achieved_percent)
    ↓
Modal displays analysis + expandable SQL queries
```

---

## Key Takeaways

✅ **Queries are self-contained** - Both chart rendering and modal analysis use the same query logic
✅ **Queries are time-aware** - Automatically filter based on selected time period
✅ **Queries use COALESCE** - Safe aggregation that returns 0 instead of NULL
✅ **Modal is transparent** - Users can see and verify the exact SQL being executed
✅ **Recommendations are dynamic** - Based on collection performance metrics
