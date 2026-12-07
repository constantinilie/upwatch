"""Logging handler that posts CRITICAL log lines to a Slack channel (incoming webhook)."""
import json
import logging
import threading
import urllib.request

SLACK_TEXT_LIMIT = 3000  # keeps long tracebacks readable in Slack


class SlackHandler(logging.Handler):
    """Sends each record to SLACK_WEBHOOK_URL; does nothing when the URL is empty (dev machines)."""

    def __init__(self, webhook_url="", timeout=5, **kwargs):
        super().__init__(**kwargs)
        self.webhook_url = webhook_url
        self.timeout = timeout

    def emit(self, record):
        if not self.webhook_url:
            return
        text = f":rotating_light: *{record.levelname}* `{record.name}`\n```{self.format(record)[:SLACK_TEXT_LIMIT]}```"
        # Not a daemon thread: a process that exits right after the log line still gets the message out.
        threading.Thread(target=self._post, args=(record, text)).start()

    def _post(self, record, text):
        request = urllib.request.Request(
            self.webhook_url,
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(request, timeout=self.timeout).close()
        except Exception:
            self.handleError(record)  # prints to stderr; logging must never break the request
