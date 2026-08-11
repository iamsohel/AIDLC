"""Password hashing/verification (BR-3, SECURITY-12).

bcrypt via passlib. bcrypt is synchronous/CPU-bound, so both operations are
offloaded to a threadpool (asyncio.to_thread) per NFR Design Q5/Q1 (async-first
with threadpool offload for blocking operations).
"""

from __future__ import annotations

import asyncio

from passlib.context import CryptContext

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _hash_sync(plaintext: str) -> str:
    return _pwd_context.hash(plaintext)


def _verify_sync(plaintext: str, hashed: str) -> bool:
    return _pwd_context.verify(plaintext, hashed)


async def hash_password(plaintext: str) -> str:
    return await asyncio.to_thread(_hash_sync, plaintext)


async def verify_password(plaintext: str, hashed: str) -> bool:
    return await asyncio.to_thread(_verify_sync, plaintext, hashed)
