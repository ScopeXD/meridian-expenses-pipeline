# Security Gate Policy

## 1. Purpose

This document explains the security checks used in the Meridian Expenses pipeline and the reasons for the decisions made when setting their thresholds.

The aim is to identify security issues during development and make sure that important findings are not overlooked.

## 2. Security Checks

### 2.1 Bandit

Bandit scans the Python application for common security issues.

- HIGH severity findings fail the job.
- LOW and MEDIUM severity findings are reported as warnings.

This allows serious findings to block the pipeline while lower-severity findings remain visible for review.

### 2.2 Semgrep

Semgrep runs the `p/python` rules against `app.py`, `seed.py` and `security_regression_tests.py`.

Any finding from the selected rules causes the job to fail. Semgrep is used alongside Bandit because the tools can identify different patterns, although some findings may overlap.

### 2.3 pip-audit

pip-audit checks project dependencies for known vulnerabilities.

- Vulnerabilities in runtime dependencies fail the job.
- Vulnerabilities in development dependencies generate warnings.
- An audit or parsing error also fails the dependency job.

Runtime dependencies are important because they are used by the application. Development dependencies are checked as well, but their findings are reported separately.

The Flask 3.0.3 advisory identified during the earlier assessment remains in the initial baseline. It has not been silently excluded from the scan.

### 2.4 Gitleaks

Gitleaks scans the repository history for exposed credentials and secrets.

Any detected secret fails the job. This is important because credentials accidentally committed to a repository could allow unauthorised access to systems or data.

### 2.5 Regression Tests

The test job runs pytest and the existing security regression test script.

Normal test failures block the job. The OQ-04 test is the one documented exception.

Under Section 6.2 of the Access Control & Business Rules Policy, OQ-04 is an accepted known gap because the current claims data model does not contain a date field for monthly CSV export filtering.

The test remains visible as an expected failure using `pytest.mark.xfail(strict=True)`.

This means:
- An expected failure is reported as XFAIL and does not fail pytest.
- If the test unexpectedly passes, it is reported as XPASS(strict) and pytest exits with a failure.
- Any other ordinary test failure continues to block the job.

No other test failures are excluded under this exception.

## 3. Final Security Gate

The final Security gate collects the results of the five checking jobs:

- Regression tests
- Bandit
- Semgrep
- Dependency audit
- Gitleaks

The final gate fails if any required job fails, is cancelled or is skipped.

The OQ-04 expected failure is handled within pytest as described above. It does not create a general exception for other test failures.

## 4. Workflow Triggers and Permissions

The workflow runs in the following situations:

- When a pull request is opened or updated.
- When changes are pushed to the `main` branch.
- On a weekly schedule.
- When the workflow is started manually.

The weekly schedule runs the full workflow, including the tests and security scans.

The workflow uses read-only repository content permissions. The third-party GitHub Actions are pinned to specific commit SHAs.

## 5. CodeQL Decision

CodeQL was considered during the pipeline design but was not included in the final six-job workflow.

Bandit and Semgrep already provide static analysis for the Python application. The other jobs cover dependency vulnerabilities, secret detection and regression testing.

For this project, the selected tools were considered sufficient for the intended checks without adding another scanning tool to maintain.

## 6. Branch Protection

The workflow has a final Security gate that provides one overall result for the five checking jobs.

Repository branch protection settings have not been verified. Therefore, this document does not claim that GitHub currently prevents direct pushes or blocks merges when the Security gate fails.