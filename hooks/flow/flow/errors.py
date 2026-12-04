"""The one error flow reports."""


class FlowError(Exception):
    """A step of the workflow failed; the message is shown on the card."""
