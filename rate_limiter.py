"""
Tech2Earn v3.0 — Smart Rate Limiter
Per-domain hourly quota tracking, human-like jitter delays,
rotating User-Agent pool, and session fingerprint rotation.
Ensures all third-party requests stay well below API limits.
"""

import time
import random
import logging
import threading
from datetime import datetime, timedelta
from urllib.parse import urlparse
from collections import defaultdict

logger = logging.getLogger("tech2earn.rate_limiter")


# ---------------------------------------------------------------------------
# Rotating User-Agent pool — real browser strings
# ---------------------------------------------------------------------------
USER_AGENT_POOL = [
    # Chrome on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Chrome on Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Firefox on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    # Firefox on Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:125.0) Gecko/20100101 Firefox/125.0",
    # Safari on Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    # Edge on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    # Chrome on Linux
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Firefox on Linux
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    # Mobile - iPhone
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    # Mobile - Android
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
]

# Accept-Language rotation pool
ACCEPT_LANGUAGE_POOL = [
    "en-US,en;q=0.9",
    "en-US,en;q=0.9,es;q=0.8",
    "en-GB,en;q=0.9,en-US;q=0.8",
    "en-US,en;q=0.9,fr;q=0.8",
    "en,en-US;q=0.9",
    "en-US,en;q=0.9,de;q=0.7",
    "en-US,en;q=0.8",
]


# ---------------------------------------------------------------------------
# Per-domain hourly quotas (very conservative — well below actual limits)
# ---------------------------------------------------------------------------
DEFAULT_DOMAIN_QUOTAS = {
    # Reddit: actual ~100/min, we use 30/hr = 97% under
    "reddit.com": 30,
    "www.reddit.com": 30,
    # Nitter instances: ~300/hr, we use 20/hr = 93% under
    "nitter.net": 20,
    "nitter.privacydev.net": 20,
    "nitter.poast.org": 20,
    "xcancel.com": 20,
    # CoinGecko: actual 30/min, we use 15/hr = 99% under
    "api.coingecko.com": 15,
    # GitHub: ~100/hr scraping, we use 20/hr = 80% under
    "github.com": 20,
    # YouTube RSS: effectively unlimited, we cap at 20/hr
    "www.youtube.com": 20,
    # Instagram public: ~200/hr, we use 15/hr = 92% under
    "www.instagram.com": 15,
    "instagram.com": 15,
    # TikTok: ~100/hr, we use 10/hr = 90% under
    "www.tiktok.com": 10,
    "tiktok.com": 10,
    # RSS feeds — generous since they're designed for polling
    "techcrunch.com": 30,
    "www.theverge.com": 30,
    "www.wired.com": 30,
    "feeds.arstechnica.com": 30,
    "www.technologyreview.com": 30,
    "decrypt.co": 30,
    "cointelegraph.com": 30,
    "www.bleepingcomputer.com": 30,
    "krebsonsecurity.com": 30,
    "thehackernews.com": 30,
    "www.dealnews.com": 20,
    "slickdeals.net": 20,
}

# Default quota for unknown domains
DEFAULT_QUOTA = 25


class SmartRateLimiter:
    """
    Thread-safe, per-domain rate limiter with human-like timing.

    Features:
    - Per-domain hourly request counters
    - Human-like random jitter between requests
    - Rotating User-Agent and Accept-Language headers
    - Pre-request quota checking to prevent over-fetching
    - Gaussian noise on delays to avoid fixed-interval bot patterns
    """

    def __init__(self, domain_quotas=None):
        self._lock = threading.Lock()
        self._domain_counters = defaultdict(list)  # domain -> [timestamp, ...]
        self._domain_quotas = dict(DEFAULT_DOMAIN_QUOTAS)
        if domain_quotas:
            self._domain_quotas.update(domain_quotas)
        self._last_request_time = defaultdict(float)  # domain -> last_request_epoch
        self._session_ua = {}  # domain -> current UA for this session

    def get_domain(self, url):
        """Extract domain from URL."""
        try:
            parsed = urlparse(url)
            return parsed.netloc.lower()
        except Exception:
            return "unknown"

    def get_hourly_quota(self, domain):
        """Get the hourly quota for a domain."""
        return self._domain_quotas.get(domain, DEFAULT_QUOTA)

    def get_request_count(self, domain):
        """Get the number of requests made to a domain in the current hour."""
        with self._lock:
            cutoff = datetime.utcnow() - timedelta(hours=1)
            self._domain_counters[domain] = [
                t for t in self._domain_counters[domain]
                if t > cutoff
            ]
            return len(self._domain_counters[domain])

    def can_request(self, url):
        """
        Check if we can make another request to this domain.
        Returns True if under hourly quota, False otherwise.
        """
        domain = self.get_domain(url) if "://" in url else url
        quota = self.get_hourly_quota(domain)
        count = self.get_request_count(domain)

        if count >= quota:
            logger.warning(
                "Rate limit reached for %s: %d/%d requests this hour",
                domain, count, quota,
            )
            return False
        return True

    def record_request(self, url):
        """Record that a request was made to this URL's domain."""
        domain = self.get_domain(url) if "://" in url else url
        with self._lock:
            self._domain_counters[domain].append(datetime.utcnow())
            self._last_request_time[domain] = time.time()

    def smart_delay(self, base_delay=1.5, domain=None):
        """
        Human-like delay with gaussian jitter.
        Actual delay = base_delay * random(0.8, 2.5) + gaussian_noise(0, 0.3)

        This creates variable, non-deterministic timing that doesn't
        look like automated bot traffic.
        """
        # Base multiplier with wide random range
        multiplier = random.uniform(0.8, 2.5)
        delay = base_delay * multiplier

        # Add gaussian noise (bell curve centered at 0, std=0.3)
        noise = random.gauss(0, 0.3)
        delay = max(0.5, delay + noise)

        # If we know the domain, add extra delay if we've been hitting it frequently
        if domain:
            count = self.get_request_count(domain)
            quota = self.get_hourly_quota(domain)
            usage_ratio = count / max(quota, 1)

            # As we approach the quota, slow down progressively
            if usage_ratio > 0.5:
                delay *= (1 + usage_ratio)
            if usage_ratio > 0.8:
                delay *= 2.0  # Double delay when near limit

        # Cap at reasonable maximum
        delay = min(delay, 15.0)

        logger.debug("Smart delay: %.2fs (base=%.1f, domain=%s)", delay, base_delay, domain)
        time.sleep(delay)
        return delay

    def get_human_headers(self, url=None):
        """
        Generate human-like HTTP headers with rotating User-Agent
        and Accept-Language.

        Per-domain session stickiness: same UA for a domain within
        a single orchestrator run (humans don't change browsers mid-session).
        """
        domain = self.get_domain(url) if url else "default"

        # Sticky UA per domain per session
        if domain not in self._session_ua:
            self._session_ua[domain] = random.choice(USER_AGENT_POOL)

        ua = self._session_ua[domain]
        accept_lang = random.choice(ACCEPT_LANGUAGE_POOL)

        headers = {
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": accept_lang,
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        }

        return headers

    def get_stats(self):
        """Return current rate limiter stats for logging/dashboard."""
        stats = {}
        with self._lock:
            cutoff = datetime.utcnow() - timedelta(hours=1)
            for domain, timestamps in self._domain_counters.items():
                active = [t for t in timestamps if t > cutoff]
                quota = self.get_hourly_quota(domain)
                stats[domain] = {
                    "requests_this_hour": len(active),
                    "hourly_quota": quota,
                    "usage_pct": round(len(active) / max(quota, 1) * 100, 1),
                }
        return stats

    def reset_session(self):
        """Reset session UA stickiness (call at start of each orchestrator run)."""
        self._session_ua.clear()


# ---------------------------------------------------------------------------
# Singleton instance (shared across all agents in an orchestrator run)
# ---------------------------------------------------------------------------
_limiter_instance = None
_limiter_lock = threading.Lock()


def get_rate_limiter():
    """Get or create the global rate limiter singleton."""
    global _limiter_instance
    if _limiter_instance is None:
        with _limiter_lock:
            if _limiter_instance is None:
                _limiter_instance = SmartRateLimiter()
                logger.info("SmartRateLimiter initialized with %d domain quotas",
                          len(DEFAULT_DOMAIN_QUOTAS))
    return _limiter_instance
