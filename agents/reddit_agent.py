"""
Tech2Earn v3.0 — Reddit Agent
Scrapes Reddit via public JSON endpoints (no API key needed).
Fetches top posts from tech-related subreddits.
"""

import re
from datetime import datetime
from agents.base_agent import BaseAgent


class RedditAgent(BaseAgent):
    NAME = "RedditAgent"
    REQUEST_DELAY = 2.0  # Reddit rate limits heavily

    SUBREDDITS = {
        "artificial": "ai",
        "MachineLearning": "ai",
        "LocalLLaMA": "ai",
        "ChatGPT": "ai",
        "CryptoCurrency": "crypto",
        "Bitcoin": "crypto",
        "ethereum": "crypto",
        "netsec": "cyber",
        "cybersecurity": "cyber",
        "technology": "entertainment",
        "gadgets": "entertainment",
        "programming": "github",
    }

    def run(self):
        for subreddit, category in self.SUBREDDITS.items():
            # Check quota before each subreddit
            if not self.is_quota_available("https://www.reddit.com"):
                self.logger.warning("Reddit quota exhausted — stopping early")
                break
            try:
                self._fetch_subreddit(subreddit, category)
            except Exception as e:
                self.logger.error("Subreddit r/%s failed: %s", subreddit, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain="www.reddit.com")

    def _fetch_subreddit(self, subreddit, category):
        """Fetch top posts from a subreddit using Reddit's JSON API."""
        url = "https://www.reddit.com/r/{}/hot.json?limit=10".format(subreddit)

        resp = self.human_request(url)
        if not resp:
            self.stats["errors"] += 1
            return

        try:
            data = resp.json()
        except Exception:
            self.logger.error("Invalid JSON from r/%s", subreddit)
            self.stats["errors"] += 1
            return

        children = data.get("data", {}).get("children", [])
        self.stats["fetched"] += len(children)

        for child in children:
            post_data = child.get("data", {})
            title = post_data.get("title", "").strip()
            if not title or post_data.get("stickied"):
                continue

            # Get the actual content URL
            content_url = post_data.get("url", "")
            permalink = "https://www.reddit.com{}".format(post_data.get("permalink", ""))

            # Use external URL if available, otherwise use Reddit permalink
            if not content_url or content_url == permalink or "reddit.com" in content_url:
                content_url = permalink

            # Get image
            image_url = ""
            preview = post_data.get("preview", {})
            if preview:
                images = preview.get("images", [])
                if images:
                    image_url = images[0].get("source", {}).get("url", "")
                    image_url = image_url.replace("&amp;", "&")

            # Thumbnail as fallback
            if not image_url:
                thumb = post_data.get("thumbnail", "")
                if thumb and thumb.startswith("http"):
                    image_url = thumb

            summary = (post_data.get("selftext", "") or "")[:500]
            score = post_data.get("score", 0)
            created_utc = post_data.get("created_utc", 0)
            published_at = datetime.utcfromtimestamp(created_utc) if created_utc else None

            self.save_post(
                title=title,
                content_url=content_url,
                category=category,
                source_name="r/{}".format(subreddit),
                source_type="reddit",
                summary=summary,
                image_url=image_url,
                score=score,
                tags=[subreddit, category],
                published_at=published_at,
            )
