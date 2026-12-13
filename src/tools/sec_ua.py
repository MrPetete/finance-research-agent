"""SEC fair-access User-Agent, read at request time (never at import)."""
import os, re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# shortcut: placeholder list is a denylist, extend if new dummy values appear
_PLACEHOLDERS = ("example.com", "example.org", "your@email.com", "yourapp", "yourname", "test@test")


class SecUserAgentError(EnvironmentError):
    """The SEC contact information is missing or invalid."""


def sec_user_agent():
    """Return SEC_UA, or raise EnvironmentError if unset or a placeholder."""
    ua = (os.environ.get("SEC_UA") or "").strip()
    if not ua or not _EMAIL.search(ua) or any(p in ua.lower() for p in _PLACEHOLDERS):
        raise SecUserAgentError(
            'SEC_UA must be set to a real "AppName contact@yourdomain" before live SEC requests '
            "(SEC fair-access policy); unset or placeholder values are rejected."
        )
    return ua


def check_content_class(value):
    if value not in ("real", "synthetic"):
        raise ValueError(f"content_class must be 'real' or 'synthetic', got {value!r}")
