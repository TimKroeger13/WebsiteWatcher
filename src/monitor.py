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
        content_type = r.headers.get("Content-Type", "").lower()
        if "html" in content_type:
            return self.hash_html(r.content)
        return hashlib.sha256(r.content).hexdigest()

    @staticmethod
    def hash_html(body: bytes) -> str:
        """Hash the visible text of an HTML page, insensitive to ordering
        and duplication.

        Raw-body hashing fires on every fetch for sites that shuffle content
        blocks per request, rotate CSRF tokens or embed per-request inline
        styles. Instead we extract the visible text, normalize whitespace and
        hash the sorted *set* of text lines: reordering blocks or repeating an
        existing line elsewhere (e.g. a hero section quoting random comments
        that already exist further down) leaves the hash unchanged, while any
        added, removed or edited text still changes it.
        """
        soup = BeautifulSoup(body, "html.parser")
        for tag in soup(["script", "style", "noscript", "template"]):
            tag.decompose()
        lines = {
            " ".join(chunk.split())
            for chunk in soup.get_text("\n").splitlines()
            if chunk.strip()
        }
        normalized = "\n".join(sorted(lines))
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
