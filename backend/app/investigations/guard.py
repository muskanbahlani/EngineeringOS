"""Cleans text before the AI reads it, and after the AI has written it.

These filters catch the common cases, not all of them. What really keeps the app safe
is that the AI has no tools, and that data of other projects is never loaded.
"""

import re
from typing import Any

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Keys that people paste into tasks and documents by mistake. This finds only the
# common kinds.
SECRET = re.compile(
    r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"  # Amazon
    r"|\bgh[pousr]_\w{30,}|\bgithub_pat_\w{30,}|\bglpat-[\w-]{20,}"  # GitHub, GitLab
    r"|\bAIza[\w-]{30,}|\bGOCSPX-[\w-]{20,}"  # Google
    r"|\bATATT[\w=-]{30,}"  # Jira
    r"|\b(?:sk|rk)[-_][\w-]{20,}|\bwhsec_[\w+/=]{16,}"  # OpenAI, Stripe
    r"|\bxox[abeprs]-[\w-]{10,}|\bhooks\.slack\.com/services/[\w/]+"  # Slack
    r"|\bnpm_\w{30,}"
    r"|\beyJ[\w-]{8,}\.eyJ[\w-]{8,}\.[\w-]+"  # login tokens (JWT)
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----[^-]*(?:-----END [A-Z ]*PRIVATE KEY-----)?"
)
# The password in an address such as postgresql://user:password@server
PASSWORD_IN_ADDRESS = re.compile(r"(://[^\s:/@]*:)[^\s/@]+(?=@)")
# "password: abc123". The value must have a number in it, and must not be a
# date or a task, so that "secret: not decided yet" stays as it is.
NAMED_SECRET = re.compile(
    r"(\b(?:password|passwd|pwd|passcode|secret|api[ _-]?key|(?:access|auth)[ _-]?"
    r"(?:token|key)|secret[ _-]?key|client[ _-]?secret)[\"']?\s*(?:[:=]|\bis\b)\s*"
    r"[\"']?)(?![A-Z]+-\d+\b|\d{4}-\d\d-\d\d)(?=[^\s\"']*\d)[^\s\"',;]{6,}",
    re.IGNORECASE,
)
# Letters that no screen shows. An attacker can hide an order in them. The two marks
# that join letters in Hindi and in emoji (200C and 200D) are not in this list.
INVISIBLE = re.compile(
    "[\u00ad\u200b\u2060-\u2064\u202a-\u202e\u2066-\u2069\ufeff"
    "\U000e0000-\U000e007f\U000e0100-\U000e01ef]"
)
# Web addresses, also without "https://" if something follows the name of the site.
LINK = re.compile(
    r"(?:\b[a-z][a-z0-9+.-]*://|\bwww\.)[^\s<>\"')\]]+"
    r"|\b(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"')\]]*",
    re.IGNORECASE,
)


def hide_private(text: str) -> str:
    """Remove hidden letters, email addresses and the common kinds of secrets."""
    text = INVISIBLE.sub("", text)
    text = SECRET.sub("[key hidden]", text)
    text = PASSWORD_IN_ADDRESS.sub(r"\1[key hidden]", text)
    text = NAMED_SECRET.sub(r"\1[key hidden]", text)
    return EMAIL.sub("[email hidden]", text)


def hide_private_everywhere(data: Any) -> Any:
    """The same for every text inside lists and dictionaries."""
    if isinstance(data, str):
        return hide_private(data)
    if isinstance(data, dict):
        return {key: hide_private_everywhere(value) for key, value in data.items()}
    if isinstance(data, (list, tuple)):
        return [hide_private_everywhere(item) for item in data]
    return data


def has_link(text: str) -> bool:
    return bool(LINK.search(text))


def remove_links(text: str) -> str:
    """The AI is told to write no links. If it does, the link may come from a trick."""
    return LINK.sub("[link removed]", text)
