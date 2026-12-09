## Eval results - parser: rules, registry: memory, notices: 30

| Metric | Score | % |
|---|---|---|
| Field accuracy | 72/115 | 62.6% |
| Task completion | 22/30 | 73.3% |
| Consistency (3 runs) | 30/30 | 100.0% |

### Misses

- `n06` status needs_review != awaiting_approval
- `n06` action_type: got None, want 'cash_dividend'
- `n06` ticker: got None, want 'MAPL'
- `n06` record_date: got None, want '2027-06-15'
- `n06` payment_date: got None, want '2027-07-02'
- `n06` amount_per_share: got None, want '0.45'
- `n07` status needs_review != awaiting_approval
- `n07` action_type: got None, want 'cash_dividend'
- `n07` ticker: got None, want 'GLCR'
- `n07` record_date: got None, want '2027-04-30'
- `n07` payment_date: got None, want '2027-05-28'
- `n07` amount_per_share: got None, want '0.30'
- `n08` status needs_review != awaiting_approval
- `n08` action_type: got None, want 'cash_dividend'
- `n08` ticker: got None, want 'PRRI'
- `n08` record_date: got None, want '2027-01-15'
- `n08` payment_date: got None, want '2027-01-31'
- `n08` amount_per_share: got None, want '0.12'
- `n09` status needs_review != awaiting_approval
- `n09` action_type: got None, want 'cash_dividend'
- `n09` ticker: got None, want 'NRTH'
- `n09` record_date: got None, want '2027-01-31'
- `n09` payment_date: got None, want '2027-02-15'
- `n09` amount_per_share: got None, want '0.21'
- `n15` status needs_review != awaiting_approval
- `n15` action_type: got None, want 'stock_split'
- `n15` ticker: got None, want 'GLCR'
- `n15` record_date: got None, want '2027-05-20'
- `n15` payment_date: got None, want '2027-06-01'
- `n15` ratio_new: got None, want 3
- `n15` ratio_old: got None, want 1
- `n16` status needs_review != awaiting_approval
- `n16` action_type: got None, want 'stock_split'
- `n16` ticker: got None, want 'NRTH'
- `n16` record_date: got None, want '2027-06-25'
- `n16` payment_date: got None, want '2027-07-02'
- `n16` ratio_new: got None, want 1
- `n16` ratio_old: got None, want 5
- `n17` payment_date: got None, want '2027-08-16'
- `n18` status needs_review != awaiting_approval
- `n18` action_type: got None, want 'stock_split'
- `n18` ticker: got None, want 'TIDE'
- `n18` record_date: got None, want '2027-08-25'
- `n18` payment_date: got None, want '2027-09-01'
- `n18` ratio_new: got None, want 1
- `n18` ratio_old: got None, want 20
- `n21` status needs_review != awaiting_approval
- `n21` action_type: got None, want 'name_change'
- `n21` ticker: got None, want 'TIDE'
- `n21` record_date: got None, want '2027-05-15'
- `n21` new_name: got None, want 'Tidewater Logistics Inc.'
