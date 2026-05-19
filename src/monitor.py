"""Fetches a URL and returns a stable content hash. None means the fetch failed."""
import hashlib
import logging
from typing import Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class WebsiteMonitor:
    def __init__(self, user_agent: str, timeout: int):
        self.headers = {"User-Agent": user_agent}
        self.timeout = timeout

    def fetch_hash(self, url: str) -> Optional[str]:
        try:
            r = requests.get(url, headers=self.headers, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            logger.warning("Failed to fetch %s: %s", url, e)
            return None

        soup = BeautifulSoup(r.content, "html.parser")

        # Strip noisy tags: scripts hold preload state, meta holds tokens, etc.
        for tag in soup(["script", "style", "noscript", "meta", "link"]):
            tag.decompose()

        body = soup.body if soup.body is not None else soup
        text = body.get_text(separator=" ", strip=True)
        text = " ".join(text.split())  # collapse whitespace

        return hashlib.sha256(text.encode("utf-8")).hexdigest()