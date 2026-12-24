"""Upgrade the notification texts of versions before 2.8 to Jinja syntax."""

import hashlib
import re

# Default messages of the versions 2.0 to 2.7. They were saved as if the user
# had edited them.
OLD_DEFAULT_MSGS = {
    "c861d16d2880ed24358d48ac3acfaba0df3319227fce22d320c604f2c7e82290",
    "5c6a8cabc83320346bba1b0ceddbeb8f09c6c9e05c79fcb9eec988b2574dcaf6",
    "648340adce1022ade635aae5ad194a994d65bc436eb711e49ce83b4c3d9aa756",
    "8f8c95c0016569745309200ae281600cc905daf6282aa36ff4ecebc4f8d758f8",
    "2930351e4eba691d9968c2d9a6e97c1dbeeef3c1d81c602222fc754192148d38",
    "415c6d0b4d4f03acd5d532bf3af0a434d056557548d55d0486be428933b55c05",
    "45df0edb45035a94e15a659e271ab20ae40d944fce0bc2ad2e703ded6e96ff7d",
    "5873d9333e35fd5aaa6a1fa1ab4d9dc467c6933d646bcc3c12c423ff5d6010ff",
}
OLD_DEFAULT_SUBJECTS = {
    "! Notification to your Assignment !",
    "! Benachrichtigung zu deiner Aufgabe !",
}

_LINE_RULE = re.compile(r"\s*\$[0-9]*:?[0-9]*\??[0-9]*$")
_TOKEN = re.compile(
    # Braces that Jinja would take for its own, also those before a variable
    r"(?P<braces>\{+(?=[%#$])|\{{2,})"
    r"|(?P<esc>\$?)\$(?P<var>(?:[nps]_[a-zA-Z0-9_]+|globalcomment)"
    r"(?![a-zA-Z0-9_]))"
)

# ============================================================================ #


def _convert_token(match: re.Match[str]) -> str:
    if match["braces"]:
        return f"{{{{ '{match['braces']}' }}}}"
    if match["esc"]:
        return f"${match['var']}"
    return f"{{{{ {match['var']} }}}}"


def convert_text(text: str) -> str:
    """Return ``text`` with '$variables' in Jinja syntax.

    '$$name' becomes the plain text '$name'.
    """
    return _TOKEN.sub(_convert_token, text)


def is_default_msg(msg: str) -> bool:
    """Return whether ``msg`` is an unchanged default of an old version."""
    text = "\n".join(line.rstrip() for line in msg.strip().splitlines())
    return hashlib.sha256(text.encode()).hexdigest() in OLD_DEFAULT_MSGS


def upgrade_subjects(subjects: dict[str, str]) -> dict[str, str]:
    """Return the converted subjects per language, without old defaults.

    The rules for line lengths, like '$79:10?2', are dropped.
    """
    return {
        lang: convert_text(_LINE_RULE.sub("", subject.rstrip()))
        for lang, subject in subjects.items()
        if subject.strip() not in OLD_DEFAULT_SUBJECTS
    }


def upgrade_msgs(msgs: dict[str, str]) -> dict[str, str]:
    """Return the converted messages per language, without old defaults."""
    return {
        lang: convert_text(msg)
        for lang, msg in msgs.items()
        if not is_default_msg(msg)
    }
