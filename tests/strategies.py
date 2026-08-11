"""Reusable Hypothesis strategies for the auth-api test suite (PBT-07).

Domain-specific generators — not raw primitives — for emails, passwords, and
token/UUID payloads, per NFR-PBT partial enforcement (PBT-02, 03, 07, 08, 09).
"""

from __future__ import annotations

from uuid import UUID

from hypothesis import strategies as st

_LOCAL_PART_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789._-"
_DOMAINS = ("example.com", "test.org", "mail.example.co.uk", "sub.domain.io")


@st.composite
def emails(draw: st.DrawFn) -> str:
    local = draw(
        st.text(alphabet=_LOCAL_PART_ALPHABET, min_size=1, max_size=32).filter(
            lambda s: not s.startswith((".", "-")) and not s.endswith((".", "-"))
        )
    )
    domain = draw(st.sampled_from(_DOMAINS))
    return f"{local}@{domain}"


def valid_passwords() -> st.SearchStrategy[str]:
    """Passwords satisfying the 8-char minimum policy (BR-2). bcrypt truncates at 72 bytes."""
    return st.text(
        alphabet=st.characters(min_codepoint=0x21, max_codepoint=0x7E),
        min_size=8,
        max_size=72,
    )


def invalid_short_passwords() -> st.SearchStrategy[str]:
    """Passwords violating the 8-char minimum policy (BR-2)."""
    return st.text(
        alphabet=st.characters(min_codepoint=0x21, max_codepoint=0x7E),
        min_size=0,
        max_size=7,
    )


def uuids() -> st.SearchStrategy[UUID]:
    return st.uuids()
