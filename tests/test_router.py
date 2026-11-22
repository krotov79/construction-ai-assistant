from construction_ai.workflows.router import route_request


def test_help():
    response = route_request("help")

    assert "Construction AI Assistant" in response
    assert "ask" in response
    assert "rfi" in response
    assert "report" in response
    assert "draft" in response


def test_ask_route():
    response = route_request(
        "ask What does the contract say about testing?"
    )

    assert "Document Q&A workflow selected" in response
    assert "What does the contract say about testing?" in response


def test_rfi_route():
    response = route_request(
        "rfi Conflict between drawing M-101 and specification"
    )

    assert "RFI drafting workflow selected" in response
    assert "Conflict between drawing M-101" in response


def test_report_route():
    response = route_request(
        "report Summarize today's site report"
    )

    assert "Report summarization workflow selected" in response


def test_draft_route():
    response = route_request(
        "draft Prepare a formal letter regarding delayed works"
    )

    assert "Letter / memo drafting workflow selected" in response


def test_unknown_route():
    response = route_request("cost analyse package M-01")

    assert "Unknown workflow" in response
    assert "cost" in response


def test_empty_request_returns_help():
    response = route_request("")

    assert "Construction AI Assistant" in response