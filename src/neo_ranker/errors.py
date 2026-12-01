"""Single error type for untrusted-input problems; parsers never coerce silently."""


class ParseError(ValueError):
    """Raised when upstream data is malformed, out of bounds or the wrong type."""
