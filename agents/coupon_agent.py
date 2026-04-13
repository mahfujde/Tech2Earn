"""
Tech2Earn v3.0 — Coupon/Deals Agent
Aggregates tech deals from RSS feeds and deal sites.
Zero API keys required.
"""

from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class CouponAgent(BaseAgent):
    NAME = "CouponAgent"
    REQUEST_DELAY = 2.0

    DEAL_FEEDS = [
        ("https://www.dealnews.com/c142/rss.xml", "DealNews Tech"),
        ("https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1", "SlickDeals"),
        ("https://www.techbargains.com/rss.xml", "TechBargains"),
        ("https://feeds.feedburner.com/WirecutterDeals", "Wirecutter Deals"),
        ("https://www.tomshardware.com/feeds/all", "Tom's Hardware"),
    ]

    # Reddit deal subs (JSON endpoints)
    REDDIT_DEALS = [
        "buildapcsales",
        "deals",
    ]

    def run(self):
        if feedparser is None:
            self.logger.error("feedparser not installed — skipping CouponAgent")
            return

        for feed_url, source_name in self.DEAL_FEEDS:
            if not self.is_quota_available(feed_url):
                self.logger.warning("Quota exhausted for %s — skipping", feed_url)
                continue
            try:
                self._process_feed(feed_url, source_name)
            except Exception as e:
                self.logger.error("Deal feed %s failed: %s", feed_url, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))

        # Reddit deal subs
        for sub in self.REDDIT_DEALS:
            try:
                self._fetch_reddit_deals(sub)
            except Exception as e:
                self.logger.error("Reddit r/%s deals failed: %s", sub, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain="reddit.com")

    def _process_feed(self, feed_url, source_name):
        """Parse a deal RSS feed."""
        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:15]
        self.stats["fetched"] += len(entries)

        # Sources that are already tech-focused — skip keyword filter
        always_tech_sources = ["TechBargains", "Tom's Hardware", "Wirecutter Deals"]
        skip_filter = source_name in always_tech_sources

        tech_keywords = [
            "laptop", "phone", "tablet", "headphone", "monitor", "gpu",
            "ssd", "ram", "keyboard", "mouse", "charger", "cable",
            "smart", "watch", "camera", "drone", "speaker", "earbuds",
            "tv", "gaming", "console", "computer", "pc", "mac",
            "iphone", "ipad", "samsung", "pixel", "nvidia", "amd",
            "intel", "dell", "hp", "lenovo", "asus", "acer",
            "software", "vpn", "cloud", "storage", "router", "wifi",
            "usb", "bluetooth", "wireless", "apple", "google",
            "amazon", "deal", "sale", "discount", "off", "save",
            "coupon", "promo", "free", "refurbished", "renewed",
        ]

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue

            # Filter for tech-related deals (skip for always-tech sources)
            if not skip_filter:
                title_lower = title.lower()
                is_tech = any(kw in title_lower for kw in tech_keywords)
                if not is_tech:
                    self.stats["skipped"] += 1
                    continue

            link = entry.get("link", "")
            if not link:
                continue

            import re
            summary = ""
            if entry.get("summary"):
                summary = re.sub(r"<[^>]+>", "", entry["summary"])[:500]

            published_at = None
            if entry.get("published_parsed"):
                try:
                    from time import mktime
                    published_at = datetime.utcfromtimestamp(mktime(entry["published_parsed"]))
                except Exception:
                    pass

            self.save_post(
                title=title,
                content_url=link,
                category="deals",
                source_name=source_name,
                source_type="rss",
                summary=summary,
                score=0,
                tags=["deals", "tech"],
                published_at=published_at,
            )

    def _fetch_reddit_deals(self, subreddit):
        """Fetch deal posts from Reddit subreddits."""
        url = "https://www.reddit.com/r/{}/hot.json?limit=10".format(subreddit)

        if not self.is_quota_available(url):
            return

        resp = self.human_request(url, timeout=20)
        if not resp or resp.status_code != 200:
            return

        data = resp.json()
        posts = data.get("data", {}).get("children", [])
        self.stats["fetched"] += len(posts)

        for post_data in posts:
            post = post_data.get("data", {})
            title = post.get("title", "").strip()
            if not title or post.get("stickied"):
                continue

            score = post.get("score", 0)
            if score < 10:
                continue

            permalink = "https://www.reddit.com{}".format(post.get("permalink", ""))

            summary = post.get("selftext", "")[:300]
            if not summary:
                summary = "Deal from r/{} — {} upvotes".format(subreddit, score)

            self.save_post(
                title=title[:500],
                content_url=permalink,
                category="deals",
                source_name="r/{}".format(subreddit),
                source_type="reddit",
                summary=summary,
                score=score,
                tags=["deals", "reddit"],
            )

