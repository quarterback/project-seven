# Archive: reports from vendors and banks

This folder holds work that is set aside for later. It is not part of ABRS 0.2.0 and nothing in the standard uses it.

## What it is

A vendor or a bank sends the state its own list of what it did with a company. The state compares that list with the company's reports. If the vendor lists a sale the company never reported, the state sees it.

## Why it is set aside

The standard covers what an AI company reports under a state's rules. The June 2, 2026 Delaware draft asks only the company to report. It asks nothing of vendors or banks, and states do not ask this of ordinary companies today.

## What is here

| File | What it is |
|---|---|
| statement.schema.json | The shape of a vendor's or bank's report. |
| reconcile.py | The check that compares those reports with a company's reports. |
| history.py | The simulated state desk with the two methods that take those reports. |
| demo.py | The 200 day demo with a hidden order and three outside reports. |
| demo/ | The three outside reports that demo produced. |
| cases.json | 18 test cases with the result expected for each. |
| unnamed-vendor.json | An example filing one test case uses. |

## Bringing it back

These files are a snapshot. They ran against the standard as it stood at commit `888be76`, which also had two rules in the Delaware rule sheet (`statement_roles` and `statement_signed`) and a section in the README. Check out that commit to run them as they were.
