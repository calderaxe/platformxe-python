# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-19  v1.20.0  Initial: tokenise and token_key_id for fraud event intake.
# 2026-12-20  v1.20.0  A str without a hash as the type gets the ValueError, not a TypeError.
# 2026-12-27  v1.25.0 (pending)  A BVN or NIN of one repeated digit, or a run up or down (0 after 9, 9 after 0), is refused as a
#                      placeholder, as tests/token-vectors.json now says. 00000000001 is still taken. No token changes.
# =============================================================================

"""Turns an identifier into a token on your own side, for ``client.fraud.ingest_events`` and
``client.fraud.send_access``.

token = ``pxt1_`` + base64url without padding of HMAC-SHA256(key, type + NUL + normalised value). The rules are in words
in tests/token-vectors.json. They can never change: one person or account would then have two tokens. The TypeScript and
Go SDKs must give the same token for the same value and key, so a change here is a change in all three.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import unicodedata
from typing import Callable, Dict, List, Optional, Union

from ._unicode_13 import is_unicode_13

__all__ = ["TOKEN_TYPES", "tokenise", "token_key_id"]

# Every class is spelled out: \s, \d, strip() and lower() take characters the rules do not. A pattern is always used with
# fullmatch, because $ also matches before a line feed at the end.
_SPACE = "\t-\r \u00a0"
_EDGES = "\t\n\x0b\x0c\r \u00a0\ufeff"
_WHITE_SPACE = re.compile(f"[{_SPACE}]+")
_WHITE_SPACE_OR_HYPHEN = re.compile(f"[{_SPACE}-]+")
# Other spaces, invisible characters, U+FFFD and surrogates: a fixed list, not a Unicode property.
_REFUSED = re.compile(
    "[\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000"
    "\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164"
    "\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb\U000e0000-\U000e0fff\ufffd\ud800-\udfff]"
)
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f]")
_CONTROL_NOT_SPACE = re.compile("[\x00-\x08\x0e-\x1f\x7f-\x9f]")

_LOWER = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}
_UPPER = {c: c - 32 for c in range(ord("a"), ord("z") + 1)}

# Text that says there is no value. Every "N/A" would make one token, and unrelated records would look like one.
_PLACEHOLDER = re.compile(
    r"n/a|na|n\.a\.|n\.a|none|nil|null|unknown|not applicable|not available|no report|pending|tbc|tba|tbd|x|xx|xxx"
    r"|[ \-_./\\#*0]*"
)


def _is_placeholder(text: str) -> bool:
    return _PLACEHOLDER.fullmatch(_WHITE_SPACE.sub(" ", text.strip(_EDGES)).translate(_LOWER)) is not None


_PHONE_START = re.compile(f"[{_SPACE}\\-().]+")
_NIGERIAN_WITHOUT_PLUS = re.compile("234[1-9][0-9]{7,9}")
_NIGERIAN = re.compile(r"\+234[1-9][0-9]{7,9}")
_INTERNATIONAL = re.compile(r"\+[1-9][0-9]{7,14}")


def _phone(text: str) -> Optional[str]:
    start = _PHONE_START.match(text)
    n = text[start.end():] if start else text
    if n.startswith(("+", "00")):
        n = n.replace("(0)", "", 1)
    n = _PHONE_START.sub("", n)
    if n.startswith("009"):
        return None
    if n.startswith("00"):
        n = "+" + n[2:]
    elif n.startswith("0"):
        n = "+234" + n[1:]
    elif _NIGERIAN_WITHOUT_PLUS.fullmatch(n):
        n = "+" + n
    if n.startswith("+2340"):
        n = "+234" + n[5:]
    shape = _NIGERIAN if n.startswith("+234") else _INTERNATIONAL
    return n if shape.fullmatch(n) else None


_ELEVEN_DIGITS = re.compile("[0-9]{11}")


def _placeholder_id_digits(n: str) -> bool:
    """Whether a BVN's or NIN's digits (0 to 9 only) are a placeholder a core system writes where it has no number.

    Every digit the same (11111111111), each digit one more than the one before with 0 after 9 (12345678901), or each one
    less with 9 after 0 (98765432109).
    """
    steps = {(ord(b) - ord(a)) % 10 for a, b in zip(n, n[1:])}
    return len(steps) == 1 and steps <= {0, 1, 9}


def _eleven_digits(text: str) -> Optional[str]:
    n = _WHITE_SPACE_OR_HYPHEN.sub("", text)
    return n if _ELEVEN_DIGITS.fullmatch(n) and not _placeholder_id_digits(n) else None


_EMAIL = re.compile(f"[^@{_SPACE}]+@[^@{_SPACE}]+")


def _email(text: str) -> Optional[str]:
    n = text.translate(_LOWER)
    return n if _EMAIL.fullmatch(n) else None


_IBAN = re.compile("[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}")
_NIP_ACCOUNT = re.compile("(?!000000)([0-9]{6}):([0-9]{10})")
_BIC_ACCOUNT = re.compile("([A-Z]{4}(?!NG)[A-Z]{2}[A-Z0-9]{2})(?:[A-Z0-9]{3})?:([A-Z0-9]{4,34})")


def _account(text: str) -> Optional[str]:
    """``<NIP code>:<ten digits>``, an IBAN alone, or the first 8 characters of a foreign BIC and an account that is no IBAN."""
    _, colon, after = text.partition(":")
    if colon and _is_placeholder(after):
        return None
    n = _WHITE_SPACE_OR_HYPHEN.sub("", text).translate(_UPPER)
    if _IBAN.fullmatch(n):
        return None if n.startswith("NG") else n
    m = _NIP_ACCOUNT.fullmatch(n) or _BIC_ACCOUNT.fullmatch(n)
    if m is None or _is_placeholder(m.group(2)) or _IBAN.fullmatch(m.group(2)):
        return None
    return f"{m.group(1)}:{m.group(2)}"


_IPV4_PART = "(?:25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])"
_IPV4 = re.compile(rf"{_IPV4_PART}(?:\.{_IPV4_PART}){{3}}")


_IPV6_GROUP = re.compile("[0-9A-Fa-f]{1,4}")


def _ipv6_groups(text: str) -> Optional[List[str]]:
    """The eight groups of an IPv6 address, each four lower-case hex digits; None when it is not one."""
    sides = text.split("::")
    if len(sides) > 2:
        return None
    read: List[List[str]] = []
    for i, side in enumerate(sides):
        parts = side.split(":") if side else []
        groups: List[str] = []
        for j, part in enumerate(parts):
            if _IPV6_GROUP.fullmatch(part):
                groups.append(part.lower().zfill(4))
            elif i == len(sides) - 1 and j == len(parts) - 1 and _IPV4.fullmatch(part):
                # Only the end of the address may be dotted: it is two groups.
                a, b, c, d = (int(n) for n in part.split("."))
                groups += [f"{a:02x}{b:02x}", f"{c:02x}{d:02x}"]
            else:
                return None
        read.append(groups)
    missing = 8 - sum(len(groups) for groups in read)
    if len(sides) == 1:
        return read[0] if missing == 0 else None
    # "::" stands for one group or more.
    return read[0] + ["0000"] * missing + read[1] if missing >= 1 else None


def _ip(text: str) -> Optional[str]:
    """IPv4 as it is; IPv6 in full, lower case; an IPv4-mapped IPv6 address as its IPv4 address; never the unspecified one.

    The grammar of both is written out here: no runtime's parser decides a token.
    """
    n = text
    if not _IPV4.fullmatch(text):
        groups = _ipv6_groups(text)
        if groups is None:
            return None
        n = ":".join(groups)
        if n.startswith("0000:0000:0000:0000:0000:ffff:"):
            n = ".".join(str(b) for b in bytes.fromhex("".join(groups[6:])))
    return None if n in ("0.0.0.0", "0000:0000:0000:0000:0000:0000:0000:0000") else n


_NO_DEVICE = re.compile(f"[0{_SPACE}!-/:-@\\[-`{{-~]*")


def _device(text: str) -> Optional[str]:
    """An id that is nothing but zeros and punctuation is no id."""
    return None if _NO_DEVICE.fullmatch(text) else text


def _as_it_is(text: str) -> Optional[str]:
    return text


_RULES: Dict[str, Callable[[str], Optional[str]]] = {
    "account": _account,
    "phone": _phone,
    "email": _email,
    "bvn": _eleven_digits,
    "nin": _eleven_digits,
    "device": _device,
    "ip": _ip,
    "address": _as_it_is,
    "card": _as_it_is,
    "person": _as_it_is,
    "document": _as_it_is,
    "reference": _as_it_is,
}
# Their rules remove the white space among the control characters.
_DROPS_WHITE_SPACE = frozenset(("phone", "bvn", "nin", "account", "address"))

#: The types a token can have.
TOKEN_TYPES = tuple(_RULES)


def _normalise(token_type: str, value: str) -> Optional[str]:
    """The one form every spelling of a value takes; None when it is refused."""
    # First: what is left normalises to the same text in every language and runtime.
    if not is_unicode_13(value):
        return None
    text = value.strip(_EDGES)
    control = _CONTROL_NOT_SPACE if token_type in _DROPS_WHITE_SPACE else _CONTROL
    if not text or _REFUSED.search(text) or control.search(text):
        return None
    text = unicodedata.normalize("NFC", text)
    if token_type == "address":
        text = _WHITE_SPACE.sub(" ", text.translate(_LOWER))
    return None if _is_placeholder(text) else _RULES[token_type](text)


# Printable ASCII and white space. A key of nothing else is the text of a key, in hex, base64 or any other form: 32 random
# bytes are all such with a chance of about 1 in 10^13.
_TEXT_BYTES = bytes(range(0x20, 0x7F)) + b"\t\r\n"
_HOW_TO_KEY = "Make one with secrets.token_bytes(32), or decode the text you keep it as, for example with bytes.fromhex(text)"


# No message here may name what was passed: a value or a key in the wrong place would be in it.
def _check_key(key: Union[bytes, bytearray]) -> None:
    if not isinstance(key, (bytes, bytearray)):
        raise TypeError(f"a token key is the raw bytes of the key. {_HOW_TO_KEY}")
    if len(key) < 32:
        raise ValueError(f"a token key is at least 32 bytes. {_HOW_TO_KEY}")
    if not key.translate(None, _TEXT_BYTES):
        raise ValueError(f"this token key is text, not the raw bytes of a key. {_HOW_TO_KEY}")


def tokenise(token_type: str, value: str, key: Union[bytes, bytearray]) -> str:
    """The token of a value: ``pxt1_`` and 43 characters.

    Equal values give equal tokens, however they are written, for one key and type. ``token_type`` is one of
    ``TOKEN_TYPES``; ``key`` is at least 32 random bytes that only you hold. Makes no request and reads no license. A token
    is of use only to the licensed organisation whose key made it.

    Raises ValueError for a key that is too short or is text, an unknown type, and a value that is not
    one of its type, that says there is none ("N/A", "0000") or that holds a character newer than Unicode 13.0;
    TypeError for a key that is not bytes or a value that is not a str. The message never holds the value.
    """
    _check_key(key)
    # The text itself, here and below: a subclass of str (a member of a (str, Enum) is one) may say something else of itself,
    # or have no hash.
    name = str.__str__(token_type) if isinstance(token_type, str) else None
    if name not in _RULES:
        raise ValueError(f"unknown token type: use one of {', '.join(TOKEN_TYPES)}")
    if not isinstance(value, str):
        raise TypeError(f"the value to tokenise as {name} must be a str")
    normalised = _normalise(name, str.__str__(value))
    if normalised is None:
        raise ValueError(f"this value cannot be tokenised as {name}")
    digest = hmac.new(key, f"{name}\0{normalised}".encode("utf-8"), hashlib.sha256).digest()
    return "pxt1_" + base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def token_key_id(key: Union[bytes, bytearray]) -> str:
    """The id of a key, for ``tokenKeyId`` in ``ingest_events`` and ``send_access``: safe to send, and says nothing of the key."""
    _check_key(key)
    return "k_" + hmac.new(key, b"platformxe-token-key-id", hashlib.sha256).hexdigest()[:8]
