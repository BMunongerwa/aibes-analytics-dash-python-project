# Debtors List Card Implementation

## Summary
Added a new "Debtors List" card to the debtors dashboard that displays the latest records for each customer account with the following columns:

### Displayed Columns
1. **Debtor Name** - account_name
2. **Stand ID** - stand_id
3. **Account Number** - account_number
4. **Project** - project_name
5. **Amount Due** - amount_due (formatted as currency)
6. **Amount Paid** - amount_paid (formatted as currency)
7. **Deposit Paid** - deposit_paid (formatted as currency)
8. **Debtor Balance** - debtors_balance (formatted as currency)
9. **Status** - status
10. **Instalment** - instalment
11. **Months Behind** - months_behind
12. **Due Date** - due_date (formatted as YYYY-MM-DD)

## Changes Made

### 1. New Callback: `update_debtors_list_table()`
- **Location**: Lines ~1582-1696 in `apps/debtors.py`
- **Inputs**: 
  - Debtors refresh button clicks
  - Date range filters (start_date, end_date)
  - Minimum amount filter
  - Project filter
  - Balance filter
  - Preload data
- **Logic**:
  - Fetches latest debtors record per `customer_account_id` using `ROW_NUMBER()` and `due_date`
  - Filters by registration date range, minimum amount, and excludes void accounts
  - Applies project and balance filters if selected
  - Formats numeric columns as currency
  - Formats due_date as YYYY-MM-DD
  - Generates CSV download link
- **Outputs**:
  - Table columns definition
  - Table data rows
  - CSV download href

### 2. New UI Card: Debtors List
- **Location**: Lines ~653-724 in `apps/debtors.py`
- **Features**:
  - Title: "Debtors List" with list icon
  - CSV Download button
  - DataTable with:
    - Virtualization enabled for performance
    - Fixed headers with 600px max height
    - Responsive styling
    - Alternating row colors (#F8F9FA for odd rows)
    - Dark header (#0F3559 background with white text)
  - Positioned above the "Debtors Details" card

### 3. Caching Strategy
- Uses existing `cache_utils.cached_read_sql()` for performance
- Cache timeout: 40 minutes for default parameters, 10 minutes for filtered parameters
- Cache key: `debtors_list_{start_date}_{end_date}_{min_amount}`

## Integration Points
- The debtors list automatically respects all active filters from the parent dashboard:
  - Date range filters
  - Minimum amount filter
  - Project filter
  - Balance filter
- Updates trigger on:
  - Manual refresh button click
  - Filter changes
  - Data preload events

## Styling Notes
- Matches existing dashboard card styling
- Header background: #0F3559 (matches other cards)
- Uses Bootstrap utilities (fw-bold, ms-auto, etc.)
- Responsive design with full-width column (width=12)
- Button sizing: Small (sm) for consistency

## CSV Download
- Filename: `debtors_list.csv`
- Includes all 12 columns with formatted values
- Generated using `generate_csv_download()` utility function

## Performance Considerations
- Virtualization enabled for handling large datasets
- Caching with differentiated timeouts based on filter usage
- Fixed headers for better UX with scrollable content
- Sorted by `amount_due DESC` by default
