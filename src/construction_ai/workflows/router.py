def route_request(text: str) -> str:
    """Route a Slack request to an MVP construction workflow."""

    text = text.strip()

    if not text:
        return get_help_message()

    parts = text.split(maxsplit=1)
    command = parts[0].lower()
    payload = parts[1] if len(parts) > 1 else ""

    if command == "ask":
        return (
            "📚 Document Q&A workflow selected.\n"
            f"Request: {payload or 'No question provided.'}"
        )

    if command == "rfi":
        return (
            "📝 RFI drafting workflow selected.\n"
            f"Request: {payload or 'No RFI topic provided.'}"
        )

    if command == "report":
        return (
            "📊 Report summarization workflow selected.\n"
            f"Request: {payload or 'No report provided.'}"
        )

    if command == "draft":
        return (
            "✉️ Letter / memo drafting workflow selected.\n"
            f"Request: {payload or 'No drafting request provided.'}"
        )

    if command == "help":
        return get_help_message()

    return (
        f"Unknown workflow: `{command}`\n\n"
        + get_help_message()
    )


def get_help_message() -> str:
    return (
        "*Construction AI Assistant — MVP workflows*\n"
        "`ask` — ask a question about project documents\n"
        "`rfi` — draft an RFI\n"
        "`report` — summarize a project/site report\n"
        "`draft` — draft a formal letter or memo"
    )