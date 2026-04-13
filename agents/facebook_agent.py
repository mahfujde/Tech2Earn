"""
Tech2Earn v4.3 — Facebook / Tech Publisher Agent
Fetches trending tech content from major publishers via RSS feeds.
Covers all site categories: AI, Crypto, Cybersecurity, Earn, Entertainment, News.

Note: Meta Graph API cannot read other pages' posts without special
business permissions. This agent uses curated RSS feeds from the same
publishers that dominate Facebook tech sharing.
"""

import re
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class FacebookAgent(BaseAgent):
    NAME = "FacebookAgent"
    REQUEST_DELAY = 1.5

    # Curated RSS feeds organized by site category
    FEEDS = {
        # ── AI ──
        "https://feeds.feedburner.com/TechCrunch/": ("TechCrunch", "ai"),
        "https://venturebeat.com/category/ai/feed/": ("VentureBeat AI", "ai"),
        "https://www.artificialintelligence-news.com/feed/": ("AI News", "ai"),
        "https://syncedreview.com/feed/": ("Synced Review", "ai"),

        # ── Crypto ──
        "https://cointelegraph.com/rss": ("CoinTelegraph", "crypto"),
        "https://decrypt.co/feed": ("Decrypt", "crypto"),
        "https://bitcoinmagazine.com/.rss/full/": ("Bitcoin Magazine", "crypto"),

        # ── Cybersecurity ──
        "https://www.bleepingcomputer.com/feed/": ("BleepingComputer", "cyber"),
        "https://thehackernews.com/feeds/posts/default": ("The Hacker News", "cyber"),
        "https://krebsonsecurity.com/feed/": ("Krebs on Security", "cyber"),
        "https://www.darkreading.com/rss.xml": ("Dark Reading", "cyber"),

        # ── News (General Tech) ──
        "https://www.theverge.com/rss/index.xml": ("The Verge", "news"),
        "https://www.engadget.com/rss.xml": ("Engadget", "news"),
        "https://www.cnet.com/rss/news/": ("CNET", "news"),
        "https://mashable.com/feeds/rss/all": ("Mashable", "news"),
        "https://www.zdnet.com/news/rss.xml": ("ZDNet", "news"),

        # ── Earn / Money ──
        "https://www.sidehustlenation.com/feed/": ("Side Hustle Nation", "earn"),
        "https://www.cloudways.com/blog/feed/": ("Cloudways", "earn"),
        "https://blog.hubspot.com/marketing/rss.xml": ("HubSpot", "earn"),

        # ── Entertainment / Gaming ──
        "https://kotaku.com/rss": ("Kotaku", "entertainment"),
        "https://www.polygon.com/rss/index.xml": ("Polygon", "entertainment"),
        "https://www.ign.com/articles/feed": ("IGN", "entertainment"),

        # ── GitHub / Dev ──
        "https://dev.to/feed": ("DEV Community", "github"),
        "https://hackernoon.com/feed": ("HackerNoon", "github"),
    }

    def run(self):
        if feedparser is None:
            self.logger.error("feedparser not installed — skipping FacebookAgent")
            return

        self.logger.info("[%s] Fetching tech content from %d publisher feeds...",
                        self.NAME, len(self.FEEDS))

        for feed_url, (source_name, category) in self.FEEDS.items():
            if not self.is_quota_available(feed_url):
                continue

            try:
                self._process_feed(feed_url, source_name, category)
            except Exception as e:
                self.logger.error("Feed %s failed: %s", source_name, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))

    def _process_feed(self, feed_url, source_name, category):
        """Parse a single RSS feed and save relevant posts."""
        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:6]
        self.stats["fetched"] += len(entries)

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue

            link = entry.get("link", "")
            if not link:
                continue

            # Clean HTML entities from title
            title = title.replace("&amp;", "&").replace("&quot;", '"')
            title = title.replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
            title = re.sub(r"<[^>]+>", "", title)

            # Extract summary
            summary = ""
            for field in ("summary", "description", "content"):
                raw = entry.get(field, "")
                if isinstance(raw, list):
                    raw = raw[0].get("value", "") if raw else ""
                if raw:
                    summary = re.sub(r"<[^>]+>", "", str(raw))[:500]
                    break

            summary = summary.replace("&amp;", "&").replace("&quot;", '"')
            summary = summary.replace("&#39;", "'")

            # Image extraction (try multiple sources)
            image_url = self._extract_image(entry)

            # Published date
            published_at = self._parse_date(entry)

            # Smart auto-categorize based on content
            detected_category = self._categorize(
                "{} {}".format(title, summary), category
            )

            self.save_post(
                title=title[:500],
                content_url=link,
                category=detected_category,
                source_name=source_name,
                source_type="rss",
                summary=summary[:500],
                image_url=image_url,
                score=0,
                tags=[detected_category, source_name.lower().replace(" ", "-"), "publisher"],
                published_at=published_at,
            )

    def _extract_image(self, entry):
        """Extract best image URL from a feed entry."""
        # media_content
        media = entry.get("media_content", [])
        if media and isinstance(media, list):
            for m in media:
                url = m.get("url", "")
                if url and any(ext in url.lower() for ext in [".jpg", ".png", ".webp", ".jpeg"]):
                    return url
            if media:
                return media[0].get("url", "")

        # media_thumbnail
        thumbs = entry.get("media_thumbnail", [])
        if thumbs and isinstance(thumbs, list):
            return thumbs[0].get("url", "")

        # enclosures
        enclosures = entry.get("enclosures", [])
        for enc in enclosures:
            if enc.get("type", "").startswith("image"):
                return enc.get("href", enc.get("url", ""))

        # og:image from summary/content HTML
        for field in ("summary", "content"):
            html = entry.get(field, "")
            if isinstance(html, list):
                html = html[0].get("value", "") if html else ""
            match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', str(html))
            if match:
                return match.group(1)

        return ""

    def _parse_date(self, entry):
        """Parse published date from feed entry."""
        for field in ("published_parsed", "updated_parsed"):
            parsed = entry.get(field)
            if parsed:
                try:
                    from time import mktime
                    return datetime.utcfromtimestamp(mktime(parsed))
                except Exception:
                    pass
        return None

    def _categorize(self, text, default):
        """Auto-categorize based on content keywords."""
        t = text.lower()
        if any(kw in t for kw in [
            "ai ", "artificial intelligence", "chatgpt", "gpt-4", "gpt-5",
            "llm", "machine learning", "deep learning", "neural",
            "openai", "gemini", "claude", "copilot",
        ]):
            return "ai"
        if any(kw in t for kw in [
            "crypto", "bitcoin", "ethereum", "blockchain", "defi",
            "nft", "web3", "altcoin", "binance", "solana",
        ]):
            return "crypto"
        if any(kw in t for kw in [
            "hack", "cyber", "security", "vulnerability", "breach",
            "malware", "ransomware", "phishing", "zero-day", "cve-",
        ]):
            return "cyber"
        if any(kw in t for kw in [
            "earn", "money", "income", "freelance", "hustle",
            "passive income", "side gig", "remote work", "affiliate",
        ]):
            return "earn"
        if any(kw in t for kw in [
            "game", "gaming", "movie", "film", "series", "netflix",
            "playstation", "xbox", "nintendo", "streaming",
        ]):
            return "entertainment"
        return default
