import time
from types import TracebackType
from urllib.robotparser import RobotFileParser

import httpx


class RobotsDisallowedError(Exception):
    pass


class PoliteClient:
    """HTTP client that honours robots.txt (RFC 9309) and keeps a per-host delay between requests."""

    def __init__(self, user_agent: str, delay_s: float, timeout_s: float = 20.0) -> None:
        self.user_agent = user_agent
        self.delay_s = delay_s
        self.requests_made = 0
        self._http = httpx.Client(
            headers={"User-Agent": user_agent}, timeout=timeout_s, follow_redirects=True
        )
        self._robots: dict[str, RobotFileParser] = {}
        self._last_request: dict[str, float] = {}

    def __enter__(self) -> "PoliteClient":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._http.close()

    def get(self, url: str, params: dict | None = None) -> httpx.Response:
        full_url = httpx.URL(url, params=params)
        origin = f"{full_url.scheme}://{full_url.netloc.decode()}"
        robots = self._robots_for(origin)
        if not robots.can_fetch(self.user_agent, str(full_url)):
            raise RobotsDisallowedError(str(full_url))

        delay = max(self.delay_s, float(robots.crawl_delay(self.user_agent) or 0))
        self._wait(origin, delay)
        response = self._http.get(full_url)
        self._mark(origin)
        response.raise_for_status()
        return response

    def _robots_for(self, origin: str) -> RobotFileParser:
        if origin in self._robots:
            return self._robots[origin]

        parser = RobotFileParser()
        try:
            response = self._http.get(f"{origin}/robots.txt")
        except httpx.HTTPError:
            parser.disallow_all = True
        else:
            # RFC 9309 §2.3.1: 4xx means no restrictions, 5xx/unreachable means full disallow.
            if response.status_code >= 500:
                parser.disallow_all = True
            elif response.status_code >= 400:
                parser.allow_all = True
            else:
                parser.parse(response.text.splitlines())
        self._mark(origin)
        self._robots[origin] = parser
        return parser

    def _wait(self, origin: str, delay: float) -> None:
        remaining = self._last_request.get(origin, 0.0) + delay - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)

    def _mark(self, origin: str) -> None:
        self._last_request[origin] = time.monotonic()
        self.requests_made += 1
