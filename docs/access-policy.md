# Meridian Expenses – Access Control & Business Rules Policy

**Author:** Rahul Giri  
**Status:** Version 0.4. Baseline runtime verification pending (see 6.3).

## 1. Purpose

This policy defines the access control permissions and business rules for the Meridian Expenses application. It establishes which users can access specific functionality and how expense claims should be handled.

The purpose is to protect financial information, prevent unauthorised access, ensure consistent claim handling, and establish clear expectations for the application's behaviour.

This policy will be used as the basis for designing custom security tests for the CA2 automated security testing pipeline.

---

## 2. Roles

| Role | Description |
|---|---|
| Anonymous | A user who is not authenticated and can access login functionality only. |
| Staff | An authenticated employee who can submit expense claims, access their own claims and manage their own preferences. |
| Finance | An authorised finance user who can review employee claims, access other users' claims, download receipts and export financial information. Finance users can also manage their own claims. |
| Admin | An administrator responsible for administrative functionality, including access to the user directory. Admin users can access their own claims but do not automatically have access to other employees' financial records. |

---

## 3. Access Control Matrix

### 3.1 Matrix

| Rule ID | Action | Anonymous | Staff | Finance | Admin |
|---|---|---|---|---|---|
| AC-01 | See own claim list | REFUSE | ALLOW | ALLOW | ALLOW |
| AC-02 | View own claim | REFUSE | ALLOW | ALLOW | ALLOW |
| AC-03 | View another user's claim | REFUSE | REFUSE | ALLOW | REFUSE |
| AC-04 | Download own receipt | REFUSE | ALLOW | ALLOW | ALLOW |
| AC-05 | Download another user's receipt | REFUSE | REFUSE | ALLOW | REFUSE |
| AC-06 | Create a claim | REFUSE | ALLOW | ALLOW | ALLOW |
| AC-07 | Export claims as CSV | REFUSE | REFUSE | ALLOW | REFUSE |
| AC-08 | Save own preferences | REFUSE | ALLOW | ALLOW | ALLOW |
| AC-09 | View user directory | REFUSE | REFUSE | REFUSE | ALLOW |

### 3.2 Reason for Each Rule

| Rule ID | Action | Reason |
|---|---|---|
| AC-01 | See own claim list | Authenticated users should be able to review their own submitted expenses. |
| AC-02 | View own claim | Users need access to the details of their own claims. |
| AC-03 | View another user's claim | Financial information belonging to another employee is restricted to authorised Finance personnel. |
| AC-04 | Download own receipt | Users should be able to access receipts associated with their own claims. |
| AC-05 | Download another user's receipt | Receipts may contain personal or financial information and are restricted to authorised Finance personnel. Finance may access receipts belonging to other users where required for financial administration. |
| AC-06 | Create a claim | Authenticated employees, including Finance and Admin users, should be able to submit their own expenses. |
| AC-07 | Export claims as CSV | Bulk financial data export is restricted to Finance due to the sensitivity of the information. |
| AC-08 | Save own preferences | Users may manage their own preferences without accessing another user's settings. |
| AC-09 | View user directory | Employee directory information is restricted to Admin users. |

### 3.3 What REFUSE Must Look Like

| Rule ID | Situation | Expected behaviour |
|---|---|---|
| AC-01 to AC-09 | Not logged in | Protected functionality must redirect the user to login. No protected claim, receipt or user-directory data should be exposed. |
| AC-03, AC-05 | Logged in, wrong owner | Return `403 Forbidden`. Do not disclose claim details, amounts, merchant names, notes, receipt filenames or receipt contents. |
| AC-03, AC-05, AC-07, AC-09 | Logged in, wrong role | Return `403 Forbidden`. Do not expose restricted financial data, receipts, exports or user-directory information. |
| AC-02 to AC-05 | Resource does not exist | Return `404 Not Found`. Do not expose stack traces, internal database details or unrelated data. |

**Policy decision – 403 versus 404:** This policy accepts the difference between `403 Forbidden` for an existing resource that the user is not authorised to access and `404 Not Found` for a nonexistent resource. This is accepted for CA2 because the responses are clear and testable. However, the application must not expose the resource's actual contents, and the potential disclosure of resource existence through differing responses is acknowledged.

---

## 4. Claim Business Rules

| Rule ID | Field | Rule | Reason | What happens if broken |
|---|---|---|---|---|
| BR-01 | Amount | The amount must be a positive monetary value greater than zero, using standard decimal notation. It must contain no more than two decimal places. Scientific notation, a leading plus sign, negative values, zero, non-numeric values and values with more than two decimal places are rejected. No maximum amount limit is defined. | Prevent invalid, ambiguous or non-monetary claim amounts from entering the system. | Reject the submission with a validation error. The claim must not be created or stored in the database. |
| BR-02 | Merchant | Merchant is required, must not be blank or whitespace-only, and must not exceed 120 characters. | Every claim must identify the merchant associated with the expense. | Reject the submission with a validation error. The claim must not be created or stored in the database. |
| BR-03 | Note | The note is optional and must not exceed 2,000 characters. | Notes provide supporting information without allowing excessively large input. | Reject a submission containing a note exceeding the limit. The invalid claim must not be created or stored in the database. |
| BR-04 | Owner of new claim | The owner must be automatically assigned from the authenticated user's identity. Users must not be able to assign claims to another user by manipulating submitted data. | Prevent users from creating claims on behalf of other users or manipulating ownership. | Reject or safely ignore any attempted ownership manipulation. The claim must be associated with the authenticated user only. |
| BR-05 | Status of new claim | Every newly submitted claim must have the exact stored status value `pending` (lowercase). Users must not be able to set an approval status during claim creation. | Claims must enter the workflow in a consistent initial state and must not bypass approval. | Reject or ignore a manipulated status. Any successfully created claim must have the stored status `pending`. |

### Amount Validation Clarification – BR-01

The following examples define the expected behaviour:

| Input | Expected result |
|---|---|
| `1` | ACCEPT |
| `1.0` | ACCEPT |
| `1.00` | ACCEPT |
| `5.50` | ACCEPT |
| `1000` | ACCEPT |
| `0` | REJECT |
| `-5` | REJECT |
| `+5` | REJECT |
| `1e3` | REJECT |
| `0.001` | REJECT |
| `5` with a leading and trailing space | REJECT |
| `1_000` | REJECT |
| `NaN` | REJECT |
| `Infinity` | REJECT |
| `abc` | REJECT |
| Empty input | REJECT |

No maximum claim amount is defined in this policy.

### 4.1 Additional Business and Security Rules to Investigate

These rules are candidates for investigation. They are not confirmed application features and their implementation status must be established during the code review.

| Rule ID | Rule | Expected behaviour | Status |
|---|---|---|---|
| BR-06 | Duplicate expense detection | The system should detect or prevent duplicate expense submissions. | Not identified in the reviewed implementation. |
| BR-07 | Receipt requirement | The organisation should define when a receipt must be attached to a claim. | Out of scope for CA2 because no confirmed organisational receipt threshold or requirement has been established. |
| BR-08 | Approval and status transitions | Claims should follow authorised approval and status-transition rules. Finance users should not approve their own claims. | No approval action or workflow exists in the reviewed application, so this rule cannot currently be exercised. |
| BR-09 | Audit trail | Important claim changes and approval actions should be recorded for accountability. | Audit trail implementation not identified in the reviewed application. |
| BR-10 | Login rate limiting | Repeated failed login attempts should be restricted to reduce brute-force risk. | Login rate-limiting implementation not identified in the reviewed application. |

---

## 5. Open Questions and Scope Decisions

| ID | Question | Decision / Scope | Reason |
|---|---|---|---|
| OQ-01 | Should Admin be able to view other employees' claims? | No. Admin can access their own claims only. | Admin privileges should not automatically grant access to financial records. |
| OQ-02 | Should Finance see all claims or only pending claims? | Finance can view all claims. | Historical claims are required for reconciliation and reporting. |
| OQ-03 | Can Finance approve their own claims? | No. Another authorised reviewer must approve them. No approval action exists in the current application, so this rule cannot currently be exercised. | Separation of duties. |
| OQ-04 | How should CSV export filtering work? | If a month is supplied, export only claims from that month. If no month is supplied, export all claims available to Finance. | Export filtering must be predictable and testable. |
| OQ-05 | Is there a maximum claim amount? | No maximum amount is defined. | No organisational maximum has been established for this CA2 policy. |
| OQ-06 | When is a receipt mandatory? | Receipt requirements are out of scope for CA2. | No confirmed organisational receipt threshold or requirement is available. |
| OQ-07 | Can employees edit or delete submitted claims? | Submitted claims cannot be edited or deleted by employees. Corrections must be handled through an authorised process rather than unrestricted modification or deletion. | Preserve accountability and prevent users from silently changing submitted financial records. |
| OQ-08 | What preferences can users save? | Users may save their own non-security preferences only. | Preferences must not affect security controls or other users. |
| OQ-09 | Is the application limited to EUR claims? | EUR is the assumed currency for CA2. Multi-currency handling is out of scope. | Keep test scope consistent and avoid introducing unconfirmed currency conversion requirements. |
| OQ-10 | How should duplicate claims be handled? | Duplicate submissions should be detected or flagged. | Reduce accidental or fraudulent duplicate expenses. Implementation details remain to be established. |

---

## 6. Policy Versus Code

The review identified several discrepancies between the defined security policy and the application's implementation. Although several access control and business rules are enforced correctly, gaps were identified in administrator permissions, claim amount validation and CSV export behaviour.

The access control review found that the application uses a shared privilege check for Finance and Admin roles. Consequently, Admin users can view other users' claims, download their receipts and export claims. This conflicts with the policy, which restricts these permissions to Finance while allowing Admin access to the user directory and their own claims.

The business-rule review identified a potential discrepancy in claim amount validation. Code inspection identified that the application validates amounts as finite and greater than zero, but the complete policy requirements for decimal precision and prohibited input formats require runtime verification. Merchant validation, note length validation and automatic assignment of claim ownership to the authenticated user appear consistent with the defined policy. Newly submitted claims are stored with the status `pending`, which matches BR-05 after the policy was aligned with the implementation in version 0.2 (see the change log).

The CSV export function validates the requested month but does not apply it as a filter to the database query. Instead, all claims are exported, with the selected month used only in the download filename. The claims database schema also does not contain a date field to support monthly filtering. Furthermore, duplicate-claim detection, an approval workflow, an audit trail and login rate limiting were not identified in the reviewed implementation.

Overall, the review indicates that while the application implements several security controls, certain requirements are not enforced consistently with the documented policy. The identified discrepancies will be used to develop custom security tests, demonstrate the existing gaps and verify the effectiveness of subsequent remediation.

### 6.1 Policy-to-Code Traceability

| Rule ID | Policy requirement | Code behaviour identified | Verification method | Decision |
|---|---|---|---|---|
| AC-03 | Admin must not view other users' claims; Finance may. | Shared privilege helper permits Finance and Admin to access claims belonging to other users. | Code inspection; runtime verification pending. | Baseline test; remediate if confirmed. |
| AC-05 | Admin must not download other users' receipts; Finance may. | Receipt route uses the shared privilege helper, permitting Finance and Admin. | Code inspection; runtime verification pending. | Baseline test; remediate if confirmed. |
| AC-07 | CSV export restricted to Finance. | Export privilege check permits both Finance and Admin. | Code inspection; runtime verification pending. | Baseline test; remediate if confirmed. |
| BR-01 | Positive standard decimal amount, maximum two decimal places; reject prohibited formats. | Amount validation implementation identified during code review; actual acceptance/rejection behaviour not yet confirmed. | Manual exploratory testing as documented in Section 6.3. | Pending baseline runtime verification; remediation or acceptance decision will be made based on test results. |
| BR-05 | New claims must have status `pending`. | New claim is inserted with `pending`. | Code inspection; policy aligned with implementation. | Policy changed in version 0.2. No code change. |
| OQ-04 | Monthly export must filter claims by selected month. | Month is validated and used in filename, but the query exports all claims; no claim date field is available. | Code inspection; automated baseline test comparing exports for two different months. | Accepted known gap; expected failure is non-blocking as recorded in 6.2. |
| AC-01 | Authenticated users see their own claim list only. | Index route requires login and selects claims by the session user ID. | Code inspection; runtime verification pending. | Consistent; no change. |
| AC-02 | Authenticated users may view their own claim. | Claim route requires login and permits the claim owner. | Code inspection; runtime verification pending. | Consistent; no change. |
| AC-04 | Authenticated users may download their own receipt. | Receipt route requires login and permits the owner of the matching claim. | Code inspection; runtime verification pending. | Consistent; no change. |
| AC-06 | Any authenticated user may create a claim. | New-claim route requires login and applies no role restriction. | Code inspection; runtime verification pending. | Consistent; no change. |
| AC-08 | Authenticated users may save their own preferences. | Preferences route requires login and stores preferences in the user's own session. | Code inspection; runtime verification pending. | Consistent; no change. |
| AC-09 | User directory restricted to Admin. | User-directory route requires login and the `admin` role. | Code inspection; runtime verification pending. | Consistent; no change. |
| BR-02 | Merchant required, not blank, maximum 120 characters. | Merchant is trimmed, then rejected if empty or longer than 120 characters. | Code inspection; runtime verification pending. | Consistent; no change. |
| BR-03 | Note optional, maximum 2,000 characters. | Note longer than 2,000 characters is rejected. | Code inspection; runtime verification pending. | Consistent; no change. |
| BR-04 | Owner assigned from the authenticated user. | Owner is taken from the session user ID, not from submitted data. | Code inspection; runtime verification pending. | Consistent; no change. |

**BR-06 to BR-10:** These are documented future requirements; their implementation was not identified in code review and they are not included in the CA2 remediation scope.

### 6.2 Known Gap and Accepted Risk (OQ-04)

Monthly export filtering remains a policy requirement but is not currently supported by the application's data model because claims do not contain a claim date field.

An automated baseline test will compare exports requested for two different months. The test is expected to fail because the month parameter does not filter the exported claims. The expected failure will remain visible in the test report and will not be silently skipped or treated as a passing test.

The pipeline gate blocks on all custom test failures except this explicitly approved OQ-04 expected failure, which is non-blocking. Any other custom test failure will block the pipeline.

Implementing monthly filtering would require an appropriate claim date field and corresponding query logic, outside the current remediation scope unless subsequently agreed.

**Accepted-risk record:**

- **Pipeline treatment:** OQ-04 expected failure is visible but non-blocking.
- **Reason:** Claims currently have no date field to support monthly filtering.
- **Owner:** Rahul Giri.
- **Accepted on:** 1 December 2026.
- **Review date:** 1 March 2027, three months after acceptance, or earlier if the reassessment trigger occurs.
- **Reassessment trigger:** Introduction of a claim date field or monthly filtering functionality.

### 6.3 Baseline Verification Plan

The table below records the planned baseline checks for identified policy discrepancies and the current OQ-04 verification status.

| Rule ID | Baseline verification | Expected evidence | Status |
|---|---|---|---|
| AC-03 | Test whether Admin can access claims belonging to other users. | Test result and HTTP response evidence. | Pending |
| AC-05 | Test whether Admin can download receipts belonging to other users. | Test result and HTTP response evidence. | Pending |
| AC-07 | Test whether Admin can access CSV export functionality. | Test result and HTTP response evidence. | Pending |
| BR-01 | Manually test amount inputs: `1e3`, `+5`, `0.001`, ` 5 `, `1_000`, `NaN`, `Infinity`, `-5`, `0`, `5`, and `5.25`. Record whether each input is accepted or rejected. | Input/output results and claim creation outcome. | Pending |
| OQ-04 | Compare CSV exports generated for two different months to determine whether the selected month affects the exported claims. | CSV outputs and automated test result. Expected known-gap failure. | XFAIL (`1 passed, 1 xfailed in 2.39s`) |

The OQ-04 check is implemented in `tests/test_oq04_export_month_filtering.py` as `test_oq04_monthly_export_filters_claims`. It logs in as Finance, obtains CSV exports for September and October 2026, and compares their claim rows. Pytest reported the test as XFAIL because the current export does not filter claims by month. The full local pytest result was `1 passed, 1 xfailed in 2.39s`.

The test uses `pytest.mark.xfail(strict=True)`. A temporary control test confirmed that an unexpected pass with this setting is reported as `XPASS(strict)` and exits pytest with status 1; the control test was removed after the check. Other tests remain ordinary blocking tests.

The results of the remaining baseline checks will be recorded using actual observed behaviour. Screenshots, test outputs and exported files will be retained as baseline evidence for comparison with the remediated application.

---

## 7. Change Log

| Date | Version | Change |
|---|---|---|
| 1 December 2026 | 0.1 | Original policy draft created before the code cross-reference review. |
| 1 December 2026 | 0.2 | Changes made after the code cross-reference review: |
| | | BR-05: stored status value changed from `Pending` to `pending`. The policy was aligned with the implementation because no part of the application depends on the casing of the status value; it is stored and displayed only. |
| | | BR-01: two examples added to the clarification table (`5` with a leading and trailing space, and `1_000`), both REJECT. |
| | | AC-04 and AC-05: reason wording clarified. No change to ALLOW or REFUSE values. |
| | | 4.1: status of BR-06, BR-08, BR-09 and BR-10 updated from "to be verified" to the result of the code review. |
| | | OQ-03: note added that no approval action exists in the application. |
| | | Section 6 added: policy versus code review, traceability table, known gap and verification plan. |
| | | 3.1: table formatting corrected. No change to content. |
| 1 December 2026 | 0.3 | Updated policy-to-code traceability in Section 6.1; clarified baseline verification methods for AC-03, AC-05, AC-07 and BR-01; expanded BR-01 exploratory test inputs; documented OQ-04 expected failure, pipeline gate exception, accepted-risk ownership and review date; aligned Sections 6.1, 6.2 and 6.3. |
| 1 December 2026 | 0.4 | Fixed matrix table separator so it renders, closed a missing backtick in 6.3, added `NaN` and `Infinity` to the BR-01 examples table to match 6.3, added the reason for the BR-05 change, set the OQ-04 review date to 1 March 2027. 
