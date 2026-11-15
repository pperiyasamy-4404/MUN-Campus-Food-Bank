"""Password hashes, with argon2 (P8).

argon2 is slow on purpose and needs 64 MB of memory for every guess. Checking
one password takes about a tenth of a second. Trying millions takes far too long.
It also mixes a random salt into each hash, so two students with the same
password get different hashes.
"""

import threading
import unicodedata
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import config

# argon2id with the library's settings: 3 passes over 64 MB, 4 lanes.
_hasher = PasswordHasher()

# At most a few password checks at the same moment in each server process. In the
# load test, 300 students logging in at once made the server use over 1 GB,
# 64 MB for each check running, enough to crash a small cloud server. With a limit,
# logging in is no slower: argon2 is limited by the processor and the memory's
# speed, so 15 checks at once each take about 4 times as long.
# 2 since 14 Nov (review H5; it was 4): the planned server has 2 cores, and more
# checks than cores just share them, each taking longer, while the queue in front
# is fairer. The library's own strength settings stay: making them weaker would
# speed up 5 pm logins, but weaken every saved password.
_at_once = threading.BoundedSemaphore(config.password_checks_at_once)

# A real hash of a password no account has. When nobody has the number that was
# typed, we still check the password against this, so a wrong number takes as long
# to answer as a wrong password. The time never tells which numbers have accounts.
_NO_ACCOUNT = _hasher.hash("nobody has this password")


def tidied(password: str) -> str:
    """The password in one standard form (Unicode NFKC), as NIST 800-63B suggests.

    A letter like é can arrive as one character, or as e plus an accent, depending
    on the phone or keyboard (review X5c, 14 Nov). Without this, "café" chosen on an
    iPhone might not match "café" typed on an Android laptop. Plain English letters,
    digits and symbols don't change.
    """
    return unicodedata.normalize("NFKC", password)


def hash_password(password: str) -> str:
    """Looks like $argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>. Made from the tidied password."""
    with _at_once:
        return _hasher.hash(tidied(password))


def password_check(password_hash: str | None, password: str) -> Literal["matches", "matches, save it again"] | None:
    """Is this the password? Never raises.

    "matches, save it again": it matched as typed, not tidied, so the hash was
    made before 14 November. The caller saves a new hash from the tidied form.
    Only a password that tidying changes (one with accents, say) is checked a
    second time, and the same with no account, so the time taken still never
    tells which numbers have accounts.
    """
    candidates = [tidied(password)]
    if candidates[0] != password:
        candidates.append(password)
    for n, candidate in enumerate(candidates):
        try:
            with _at_once:
                matched = _hasher.verify(password_hash or _NO_ACCOUNT, candidate)
        except (VerificationError, InvalidHashError):
            continue
        if matched and password_hash is not None:
            return "matches" if n == 0 else "matches, save it again"
    return None


def password_matches(password_hash: str | None, password: str) -> bool:
    """True only if there is a password and this is it. Never raises."""
    return password_check(password_hash, password) is not None


def needs_new_hash(password_hash: str) -> bool:
    """True if the hash was made with older, weaker settings than we use now."""
    return _hasher.check_needs_rehash(password_hash)
