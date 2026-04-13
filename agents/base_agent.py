"""
Tech2Earn v3.0 — Base Agent
Abstract base class with smart rate limiting, human-like request
patterns, rotating headers, and error isolation.
Every agent inherits from this and implements run().
"""

import time
import logging
from abc import ABC, abstractmethod
from datetime import datetime


class BaseAgent(ABC):
    """Base class for all content agents."""

    NAME = "BaseAgent"
    MAX_RETRIES = 3
    BACKOFF_FACTOR = 2
    REQUEST_DELAY = 1.5  # base seconds between requests (actual varies with jitter)

    def __init__(self):
        self.logger = logging.getLogger("tech2earn.agents.{}".format(self.NAME))
        self.stats = {"fetched": 0, "new": 0, "errors": 0, "skipped": 0}
        self.start_time = None
        self._rate_limiter = None

    @property
    def rate_limiter(self):
        """Lazy-load the global rate limiter singleton."""
        if self._rate_limiter is None:
            from rate_limiter import get_rate_limiter
            self._rate_limiter = get_rate_limiter()
        return self._rate_limiter

    def execute(self):
        """Run the agent with full error isolation. Never raises."""
        self.start_time = datetime.utcnow()
        self.stats = {"fetched": 0, "new": 0, "errors": 0, "skipped": 0}

        try:
            self.logger.info("[%s] Starting...", self.NAME)
            self.run()
            elapsed = (datetime.utcnow() - self.start_time).total_seconds()
            self.logger.info(
                "[%s] Completed in %.1fs — fetched=%d, new=%d, errors=%d, skipped=%d",
                self.NAME, elapsed,
                self.stats["fetched"], self.stats["new"],
                self.stats["errors"], self.stats["skipped"],
            )
        except Exception as e:
            self.logger.error("[%s] Fatal error: %s", self.NAME, str(e), exc_info=True)
            self.stats["errors"] += 1

        return self.stats

    @abstractmethod
    def run(self):
        """Implement the agent's main logic. Called by execute()."""
        pass

    def safe_request(self, url, method="GET", timeout=15, **kwargs):
        """Make an HTTP request with retries and backoff."""
        from utils import safe_request
        return safe_request(url, method=method, timeout=timeout,
                          retries=self.MAX_RETRIES, backoff_factor=self.BACKOFF_FACTOR,
                          **kwargs)

    def human_request(self, url, method="GET", timeout=15, **kwargs):
        """
        Make a request with full human-like behavior:
        - Check rate limit quota before requesting
        - Use rotating User-Agent + Accept-Language headers
        - Record the request for quota tracking
        - Returns response or None if quota exhausted / request failed
        """
        # Check quota before requesting
        if not self.rate_limiter.can_request(url):
            self.logger.warning(
                "[%s] Quota exhausted for %s — skipping",
                self.NAME, self.rate_limiter.get_domain(url),
            )
            self.stats["skipped"] += 1
            return None

        # Get human-like headers
        human_headers = self.rate_limiter.get_human_headers(url)

        # Merge with any user-provided headers (user headers take priority)
        provided_headers = kwargs.pop("headers", {})
        merged_headers = {**human_headers, **provided_headers}

        # Make the request
        response = self.safe_request(url, method=method, timeout=timeout,
                                    headers=merged_headers, **kwargs)

        # Record the request regardless of success/failure
        self.rate_limiter.record_request(url)

        return response

    def rate_limit(self, domain=None):
        """
        Smart rate limiting with human-like jitter delays.
        Uses the global rate limiter for gaussian-distributed timing.
        """
        self.rate_limiter.smart_delay(
            base_delay=self.REQUEST_DELAY,
            domain=domain,
        )

    def is_quota_available(self, url):
        """Check if we still have quota to request this URL's domain."""
        return self.rate_limiter.can_request(url)

    def save_post(self, title, content_url, category, source_name, source_type,
                  summary="", image_url="", score=0, tags=None, published_at=None):
        """
        Save a new post to the database. Handles dedup by URL.
        Returns True if new post saved, False if duplicate.
        """
        from extensions import db
        from models import Post
        from utils import generate_slug, make_unique_slug, process_image

        try:
            # Dedup by content_url
            existing = Post.query.filter_by(content_url=content_url).first()
            if existing:
                self.stats["skipped"] += 1
                return False

            # Process image
            local_image, image_hash = None, ""
            if image_url:
                local_image, image_hash = process_image(image_url)

            # Generate unique slug
            slug = generate_slug(title)
            slug = make_unique_slug(slug, Post)

            post = Post(
                title=title[:500],
                slug=slug,
                summary=(summary or "")[:500],
                content_url=content_url,
                local_image_path=local_image or "",
                image_hash=image_hash or "",
                category=category,
                source_name=source_name,
                source_type=source_type,
                score=score,
                published_at=published_at or datetime.utcnow(),
                tags=tags or [],
            )

            # Extract entities
            from blog_utils import extract_entities
            entities = extract_entities("{} {}".format(title, summary or ""))
            post.entity_mentions = entities

            db.session.add(post)
            db.session.commit()
            self.stats["new"] += 1
            return True

        except Exception as e:
            self.logger.error("Failed to save post '%s': %s", title[:50], str(e))
            try:
                db.session.rollback()
            except Exception:
                pass
            self.stats["errors"] += 1
            return False
