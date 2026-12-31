"""Talks JSON with another service, with timeouts, retries and clear errors."""

import random
import time
from typing import Any

import httpx

REQUEST_SECONDS = 8  # the longest wait for one answer
TOTAL_SECONDS = 20  # the longest time for all requests of one connector
MAX_TRIES = 3
TEMPORARY_ERRORS = {429, 500, 502, 503, 504}


class SourceError(Exception):
    """A source could not be read. The message is shown to the user,
    so it must be simple and must never contain a key."""


class UnclearError(SourceError):
    """No good answer came back, but the other service may have done the work."""


class ApiClient:
    request_seconds = REQUEST_SECONDS
    total_seconds = TOTAL_SECONDS
    temporary_errors = TEMPORARY_ERRORS
    max_tries = MAX_TRIES
    first_wait = 0.5  # seconds before the second try. The next wait is twice as long.

    def __init__(
        self, name: str, max_seconds: float | None = None, **client_options: Any
    ) -> None:
        self.name = name
        self._deadline = time.monotonic() + (max_seconds or self.total_seconds)
        self._client = httpx.Client(follow_redirects=True, **client_options)

    def __enter__(self) -> "ApiClient":
        return self

    def __exit__(self, *_: object) -> None:
        self._client.close()

    def log_in(self, email: str, token: str) -> None:
        self._client.auth = (email, token)

    def get(self, url: str, params: dict[str, Any] | None = None) -> httpx.Response:
        return self._send("GET", url, params=params)

    def post_json(self, url: str, body: dict[str, Any]) -> Any:
        return self.read_json(self._send("POST", url, json=body))

    def _send(self, method: str, url: str, **options: Any) -> httpx.Response:
        for attempt in range(1, self.max_tries + 1):
            seconds_left = self._deadline - time.monotonic()
            if seconds_left <= 0:
                raise SourceError(f"{self.name} is too slow. Try again later.")
            response, kind = None, SourceError
            try:
                response = self._client.request(
                    method,
                    url,
                    timeout=min(self.request_seconds, seconds_left),
                    **options,
                )
                error = self._explain(response)
                if not 400 <= response.status_code < 500 or response.status_code == 408:
                    kind = UnclearError
            except httpx.TimeoutException as problem:
                error = f"{self.name} did not answer in time. Try again later."
                if not isinstance(problem, httpx.ConnectTimeout):
                    kind = UnclearError
            except httpx.HTTPError as problem:
                error = f"Could not connect to {self.name}. Try again later."
                if not isinstance(problem, httpx.ConnectError):
                    kind = UnclearError

            if error is None:
                return response
            if (
                response is not None
                and response.status_code not in self.temporary_errors
            ):
                raise kind(error)

            wait = self._seconds_to_wait(response, attempt)
            time_is_up = time.monotonic() + wait >= self._deadline
            if attempt == self.max_tries or time_is_up:
                raise kind(error)
            time.sleep(wait)
        raise AssertionError("not reachable")

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        return self.read_json(self.get(url, params))

    def read_json(self, response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as error:
            raise UnclearError(
                f"{self.name} sent an answer that is not JSON. Check its address."
            ) from error

    def _explain(self, response: httpx.Response) -> str | None:
        code = response.status_code
        if response.is_success:
            return None
        # GitHub can also say "too many requests" with the code 403.
        used_up = response.headers.get("x-ratelimit-remaining") == "0"
        if code == 429 or (code == 403 and used_up):
            return f"{self.name} got too many requests. Wait a while, then try again."
        if code == 401:
            return f"{self.name} refused the key. It is wrong or has expired."
        if code == 403:
            return f"The {self.name} key does not have the right permission."
        if code in (400, 404):
            return (
                f"{self.name} could not find this project. "
                "Its name is wrong, or the key may not see it."
            )
        return f"{self.name} has a problem right now (error {code}). Try again later."

    def _seconds_to_wait(self, response: httpx.Response | None, attempt: int) -> float:
        asked = response.headers.get("retry-after", "") if response is not None else ""
        # A small random part stops many requests from coming back together.
        usual = self.first_wait * 2 ** (attempt - 1) * random.uniform(0.7, 1.3)
        return max(usual, float(asked)) if asked.isdigit() else usual
