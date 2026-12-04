# Security Gate Policy

## 1. Purpose

This document records the security checks selected for the Meridian Expenses CI/CD pipeline and explains the decisions behind their use.

The pipeline is intended to identify security issues early, prevent known serious issues from reaching the main branch and make sure that accepted risks are recorded rather than silently ignored.

## 2. Team and responsibilities

For this project, I have assumed a small team with the following responsibilities:

| Role | Responsibility |
|---|---|
| Application developer | Fixes application vulnerabilities and maintains the Flask application |
| Security engineer | Reviews scanner findings, checks false positives and manages accepted risks |
| DevOps engineer | Maintains GitHub Actions, permissions and branch protection |
| QA engineer | Maintains regression tests and verifies application behaviour |
| Technical lead / risk owner | Approves security exceptions and decides whether remaining risks are acceptable |

In a smaller team, one person may carry more than one responsibility. However, security exceptions should still receive an explicit review and approval.

## 3. Security objectives

The pipeline has five measurable objectives:

1. Run all five security checking jobs for every pull request targeting the main branch.
2. Prevent MEDIUM/HIGH severity and MEDIUM/HIGH confidence Bandit findings from passing the Bandit job.
3. Prevent findings returned by the selected Semgrep rules from passing the Semgrep job.
4. Prevent known vulnerable runtime dependencies from passing the dependency audit.
5. Require all ordinary regression tests to pass, with only the documented OQ-04 expected failure permitted.

The longer-term target is zero confirmed secrets in Git history and zero unresolved blocking findings before a change is merged.

## 4. Tool selection and decisions

The tools were selected based on their purpose, coverage of the known CA1 weaknesses, findings from the original application and the amount of overlap or noise observed.

The figures below come from the Block 5 scan log and retained reports. Recall is measured against the nine known CA1 vulnerability categories.

### 4.1 Bandit – Keep

Bandit was retained because it detected four of the nine known CA1 weaknesses, giving 44.4% recall.

The original application produced 15 raw alerts. After reviewing them, the findings included five CA1 detection alerts representing four distinct weaknesses, four duplicates, two genuine issues outside the CA1 categories, three test-code findings and one additional hard-coded-key finding.

The remediated application produced five findings, all in the regression test script rather than the application files.

The current CI threshold blocks findings with MEDIUM/HIGH severity and MEDIUM/HIGH confidence.

For the original application and seed files, the current threshold would block seven of the twelve alerts and report five as warnings.

The threshold does have a limitation. B608 at `app.py:59`, which identifies the login SQL injection, has MEDIUM severity but LOW confidence. It is therefore a warning rather than a blocking finding. B608 at `app.py:107` is also a warning. The threshold is retained to reduce lower-confidence alerts, but it does not block every SQL injection finding.

B108 at `app.py:105` is a blocking alert under this rule. Its deployment exploitability remains unconfirmed because the required shared temporary-directory and symlink/race conditions have not been established.

### 4.2 Semgrep – Keep

Semgrep was retained because it detected three of the nine CA1 weaknesses, giving 33.3% recall.

The original scan produced eight alerts:
- Three distinct CA1 detections.
- Four duplicate alerts.
- One additional Flask debug-mode finding.

The remediated scan produced zero findings.

The CI workflow uses the `p/python` configuration against `app.py`, `seed.py` and `security_regression_tests.py`.

Every finding returned by the selected CI rules causes the job to fail. This is a deliberately strict decision: the project prefers to review and resolve findings before merging rather than silently allow them through based on severity alone.

The trade-off is that overlapping or lower-priority findings can also block the job. The original scan contained four duplicate alerts, so this approach can increase review effort.

The original JSON report does not record the exact configuration used to produce it. Therefore, the Block 5 recall figure is historical scan evidence and should not be presented as a verified recall measurement for the exact CI configuration.

Semgrep retrieves its registry rules at runtime. Pinning the Semgrep executable version does not by itself freeze the ruleset. A future improvement would be to use a reviewed and version-controlled rules configuration.

### 4.3 pip-audit – Keep

pip-audit was retained because dependency vulnerabilities are not covered by application-level SAST tools.

The requirements scan identified two vulnerability entries in Flask 3.0.3, representing one unique advisory. The full installed environment scan identified ten entries across four packages: Flask, MCP, OpenTelemetry API and wcmatch.

It detected none of the nine CA1 application-level weaknesses. This is expected because pip-audit checks third-party dependencies rather than application code.

Runtime dependency findings block the pipeline. Development dependency findings are reported as warnings, while audit execution or parsing errors fail the job.

### 4.4 Gitleaks – Keep

Gitleaks was retained to detect exposed credentials and secrets in the repository.

The original vulnerable application, remediated working folder after excluding `.venv`, and Git history all returned zero findings.

The first remediated scan produced 208 third-party dependency matches because `.venv` was included. After excluding that directory, the scan returned zero findings.

Gitleaks detected none of the nine CA1 application weaknesses. Its purpose is secret detection, not application vulnerability detection.

A controlled fake secret should be used in a separate isolated test to demonstrate that the secret-detection gate can detect a positive result.

### 4.5 Regression tests – Keep

The test job was retained to check whether existing security fixes continue to work after changes.

The latest local security regression run completed with 20 out of 20 checks passing. Pytest reported one passed test and one expected failure.

OQ-04 remains a strict expected failure because the current claims data model does not contain a claim date field for monthly CSV filtering.

### 4.6 CodeQL – Do not include at this stage

CodeQL was considered but not included in the current pipeline.

Bandit and Semgrep already provide static analysis for the Python files in scope. Adding CodeQL would introduce another scanning tool to configure and maintain.

No CodeQL scan was performed, so no recall or precision figure is available for comparison. This is a scope and maintenance decision, not evidence that CodeQL is less effective.

## 5. Bandit and Semgrep gate behaviour

### Bandit

A finding blocks the Bandit job when both conditions are met:

- Severity is MEDIUM or HIGH.
- Confidence is MEDIUM or HIGH.

Findings with LOW severity or LOW confidence are reported as warnings.

This means the login SQL injection finding at `app.py:59` does not block the build. The finding is still visible and must be considered during manual review.

### Semgrep

Any finding returned by the configured `p/python` rules causes the Semgrep job to fail.

This is stricter than the Bandit threshold. It was chosen to avoid allowing findings through without review, although duplicate findings can increase the amount of triage required.

## 6. Dependency decision: Flask 3.0.3

The requirements scan identified two entries for Flask 3.0.3. Both entries relate to one unique advisory:

- PYSEC-2026-2151
- CVE-2026-27205
- GHSA-68rp-wp8r-4726

The recommended fixed version identified in the scan evidence is Flask 3.1.3 or later.

The advisory concerns Flask's handling of the `Vary: Cookie` response header when the session is accessed in certain ways. The application contains the affected session-membership check.

However, the available evidence does not establish whether the actual deployment uses a caching proxy with the required behaviour or whether the relevant responses have suitable cache-control headers. The deployment exploitability is therefore conditional and unconfirmed.

The decision is to keep the runtime dependency finding blocking. It will not be suppressed simply because deployment conditions have not been verified.

Flask 3.0.3 was retained for the initial pipeline baseline to demonstrate that pip-audit could detect an existing dependency issue. That baseline test has now been completed.

The next action is to upgrade Flask to version 3.1.3 or later in a separate change, run the regression tests and verify that the dependency audit no longer reports the advisory.

**The pull request must not be merged while this runtime dependency finding remains unresolved.**

## 7. Accepted findings and suppression process

A finding must not be ignored or suppressed simply to make the pipeline pass.

If a finding is proposed for acceptance, it must be recorded in a security exception register, for example `docs/security-exceptions.md`.

Each record must contain:

- Scanner and finding identifier.
- Affected file and line or rule.
- Explanation of why the finding is accepted.
- Evidence supporting the decision.
- Risk and any compensating control.
- Named owner or responsible role.
- Approval date.
- Review or expiry date.

The technical lead or risk owner must approve the exception.

An accepted finding must be reviewed again on its review date or when the affected code, dependency or deployment changes.

An expired exception must return to normal triage. No permanent suppression is permitted without a new review.

The OQ-04 expected failure is handled separately through the documented strict XFAIL test and its existing risk record. It is not a general suppression of test failures.

## 8. Python version and reproducibility

The hosted GitHub Actions workflow uses Python 3.12. Local testing has been performed using Python 3.14.5.

These environments are not identical, so the local results alone do not prove that the hosted environment will behave in exactly the same way.

Python 3.12 is retained as the current hosted CI baseline. The workflow must be validated on GitHub Actions, and a local Python 3.12 test run should be used when checking compatibility between the two environments.

Semgrep's registry configuration is also retrieved at runtime. The executable version is pinned, but the selected rules should be reviewed and version-controlled if stronger reproducibility is required.

## 9. Additional workflow hardening

The workflow uses read-only repository content permissions and pins its GitHub Actions to specific commit SHAs.

An additional hardening improvement is to set `persist-credentials: false` on each checkout step where later steps do not need authenticated Git operations. This prevents the checkout token from being retained in the local Git configuration.

## 10. Final security gate

The final Security gate depends on five jobs:

- Regression tests.
- Bandit.
- Semgrep.
- Dependency audit.
- Gitleaks.

The gate fails if any required job fails, is cancelled or is skipped.

OQ-04 remains the only documented expected test failure. It does not create an exception for any other test.

## 11. Branch protection

The workflow provides a final Security gate result, but repository branch protection has not yet been verified.

The intended configuration is to require pull requests, require the Security gate check, block force pushes and branch deletion, and define an explicit bypass policy.

The policy must not claim that these protections are active until the GitHub repository settings have been configured and checked.