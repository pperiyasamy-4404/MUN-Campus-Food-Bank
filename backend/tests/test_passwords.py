"""How many password checks run at once in a server process (review H5, 14 Nov)."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.config import config
from app.security import passwords


class SlowHasher:
    """Stands in for argon2: counts how many checks are running at the same moment."""

    def __init__(self):
        self.inside = self.most = 0
        self.lock = threading.Lock()

    def verify(self, password_hash, password):
        with self.lock:
            self.inside += 1
            self.most = max(self.most, self.inside)
        time.sleep(0.02)
        with self.lock:
            self.inside -= 1
        return True


def test_no_more_password_checks_at_once_than_the_setting(monkeypatch):
    """A 2-core server runs 2 checks at full speed. More at once just share the cores,
    each taking longer, and each holding 64 MB. So 2 at a time, and the rest queue."""
    hasher = SlowHasher()
    monkeypatch.setattr(passwords, "_hasher", hasher)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: passwords.password_matches("$argon2id$hash", "password"), range(8)))

    assert config.password_checks_at_once == 2
    assert hasher.most == 2
