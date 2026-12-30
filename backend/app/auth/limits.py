"""Stops someone who tries many passwords.

The counts are kept in memory, so they start at zero when the backend restarts. That
is fine, because the app runs as one program. With several, they must share the counts.
"""

import ipaddress
import threading
import time
from collections.abc import Callable
from math import ceil

WINDOW_SECONDS = 15 * 60
MAX_PER_ACCOUNT = 5
MAX_PER_ADDRESS = 20


class LoginLimiter:
    """Counts the wrong logins of the last 15 minutes.

    We count per internet address, never per email alone. Otherwise a stranger could
    lock you out of your own account by typing wrong passwords for it.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.lock = threading.Lock()
        self.tries: dict[tuple[str, ...], list[float]] = {}

    def start(self, email: str, address: str) -> int:
        """Count one try. Return 0, or how many seconds to wait if it is refused.

        We count before the password is checked, so that many tries at the same
        moment cannot slip through.
        """
        limits = {
            (address, email): MAX_PER_ACCOUNT,
            (address,): MAX_PER_ADDRESS,
        }
        with self.lock:
            now = self.clock()
            self._forget_old(now)
            wait = 0.0
            for key, limit in limits.items():
                tries = self.tries.get(key, [])
                if len(tries) >= limit:
                    wait = max(wait, tries[-limit] + WINDOW_SECONDS - now)
            if wait > 0:
                return ceil(wait)
            for key in limits:
                self.tries.setdefault(key, []).append(now)
            return 0

    def succeeded(self, email: str, address: str) -> None:
        """Forget the wrong tries for this account, and this one try for the address.

        The other tries of the address stay. Otherwise someone with one good account
        could log in again and again to keep guessing the password of another.
        """
        with self.lock:
            self.tries.pop((address, email), None)
            if tries := self.tries.get((address,)):
                tries.pop()

    def _forget_old(self, now: float) -> None:
        for key, tries in list(self.tries.items()):
            fresh = [moment for moment in tries if moment + WINDOW_SECONDS > now]
            if fresh:
                self.tries[key] = fresh
            else:
                del self.tries[key]


def group_address(address: str) -> str:
    """One home gets a whole block of IPv6 addresses, so count the block as one."""
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    if parsed.version == 6:
        return str(ipaddress.ip_network((parsed, 64), strict=False))
    return str(parsed)


login_limiter = LoginLimiter()
