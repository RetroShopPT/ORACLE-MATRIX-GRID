"""Experimental, request-local observations for synchronous text replies.

One instance per invocation, owned by the guard. No marker access, action
or authorisation. Only bounded categories leave the observer.
"""


def classify_text(payload):
    """Conservative text-only profile for plain, decoded non-streaming JSON."""
    if type(payload) is not dict:
        return "invalid_payload"
    if "error" in payload:
        return "error"
    done = payload.get("done")
    if type(done) is not bool:
        return "unknown_done"
    if not done:
        return "unfinished"
    reason = payload.get("done_reason")
    if type(reason) is not str or reason != "stop":
        return "length" if type(reason) is str and reason == "length" else "unknown_reason"
    message = payload.get("message")
    if type(message) is not dict:
        return "invalid_message"
    role = message.get("role")
    if type(role) is not str or role != "assistant":
        return "invalid_message"
    if "tool_calls" in message:
        tools = message["tool_calls"]
        if type(tools) is not list or tools:
            return "tool_call"
    content = message.get("content", "")
    if type(content) is not str:
        return "invalid_content"
    return "empty" if not content or content.isspace() else "text_stop"


class TextReceipt:
    """Observe actual boundaries, never infer cleanup from a successful probe."""

    __slots__ = ("_reply", "_idle", "_release", "_invalid", "_finished")

    def __init__(self):
        self._reply = "unobserved"
        self._idle = "unobserved"
        self._release = self._invalid = self._finished = False

    def answered(self, payload):
        if self._finished or self._reply != "unobserved":
            self._invalid = True
            return
        self._reply = classify_text(payload)

    def checked(self, value):
        # Record the callback result without invoking its truth conversion.
        if self._finished or self._reply == "unobserved" or self._release or self._idle == "yes":
            self._invalid = True
            return
        self._idle = "yes" if value is True else "no" if value is False else "unknown"

    def released(self):
        """Call only after the owner's existing release operation succeeds."""
        if self._finished or self._idle != "yes" or self._release:
            self._invalid = True
            return
        self._release = True

    def finish(self, guard_returned):
        """Take a single snapshot after return or exception, outside the guard."""
        if self._finished or type(guard_returned) is not bool:
            self._invalid = True
        self._finished = True
        returned = guard_returned is True
        return dict(reply=self._reply, idle=self._idle,
                    release_observed=self._release, guard_returned=returned,
                    invalid_sequence=self._invalid,
                    confirmed_text=(not self._invalid and returned and self._release
                                    and self._reply == "text_stop"))
