from services.github_issues import build_issue_query


def test_issue_query_adds_required_type_qualifier():
    # GitHub returns 422 "Query must include 'is:issue' or 'is:pull-request'" otherwise.
    assert build_issue_query("invoice generator") == "invoice generator is:issue"


def test_issue_query_keeps_existing_type_qualifier():
    assert build_issue_query("invoice is:pull-request") == "invoice is:pull-request"
