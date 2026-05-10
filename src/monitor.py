"""Fetches a URL and returns a content hash. None means the fetch failed."""
import hashlib
import logging
from typing import Optional

import requests

logger = logging.getLogger(__name__)


class WebsiteMonitor:
    def __init__(self, user_agent: str, timeout: int):
        self.headers = {"User-Agent": user_agent}
        self.timeout = timeout

    def fetch_hash(self, url: str) -> Optional[str]:
        try:
            r = requests.get(url, headers=self.headers, timeout=self.timeout)
            r.raise_for_status()
            return hashlib.sha256(r.content).hexdigest()
        except requests.RequestException as e:
            logger.warning("Failed to fetch %s: %s", url, e)
            return None
