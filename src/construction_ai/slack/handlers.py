import re

from ..workflows.router import route_request


MENTION_PATTERN = re.compile(r"<@[^>]+>\s*")


def register_handlers(app):
    """Register Slack event handlers."""

    @app.event("app_mention")
    def handle_app_mention(event, say):
        raw_text = event.get("text", "")

        clean_text = MENTION_PATTERN.sub(
            "",
            raw_text,
            count=1,
        ).strip()

        response = route_request(clean_text)

        say(
            text=response,
            thread_ts=event["ts"],
        )