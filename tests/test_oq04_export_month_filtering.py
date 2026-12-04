
import csv
from io import StringIO

import pytest


@pytest.fixture
def finance_export_rows_by_month(client):
    login_response = client.post(
        "/login",
        data={"username": "achen", "password": "Summer2026"},
    )

    if login_response.status_code != 302:
        pytest.fail(
            "OQ-04 test precondition failed: Finance login did not succeed."
        )

    rows_by_month = {}

    for month in ("2026-09", "2026-10"):
        response = client.get("/export", query_string={"month": month})

        if response.status_code != 200 or response.mimetype != "text/csv":
            pytest.fail(
                f"OQ-04 test precondition failed: {month} export was not a CSV response."
            )

        rows = list(csv.reader(StringIO(response.get_data(as_text=True))))

        if len(rows) < 2:
            pytest.fail(
                f"OQ-04 test precondition failed: {month} export has no seeded claim rows."
            )

        rows_by_month[month] = rows[1:]

    return rows_by_month


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "OQ-04: selecting a month must filter exported claims, but the current "
        "claims data model has no claim-date field."
    ),
)
def test_oq04_monthly_export_filters_claims(finance_export_rows_by_month):
    assert finance_export_rows_by_month["2026-09"] != finance_export_rows_by_month["2026-10"], (
        "OQ-04: changing the selected month should change the exported claim rows."
    )
