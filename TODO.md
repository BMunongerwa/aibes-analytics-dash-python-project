# TODO

- [x] Update LEENGATE Mortgage Protection Submission Schedules DOB logic
  - [x] Modify SQL in `apps/debtors.py:update_leengate_mortgage_schedules` to:
    - [x] When `customers.customer_type_id = 2`, use `customer_additional.dob` for the corresponding `customer_id`
    - [x] If multiple `customer_additional.dob` rows exist per `customer_id`, concatenate them with commas
    - [x] Otherwise use `customers.dob`
  - [x] Ensure output column is still named `dob` and formatting step remains compatible

- [ ] Validate manually by running the app and checking sample customers with `customer_type_id=2`.
