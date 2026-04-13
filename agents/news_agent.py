"""
Tech2Earn v3.0 — News Agent
Fetches articles from major tech news RSS feeds.
Zero API keys required.
"""

from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class NewsAgent(BaseAgent):
    NAME = "NewsAgent"
    REQUEST_DELAY = 1.5

    # RSS feeds mapped to categories
    FEEDS = {
        # ── World / General News ──
        "https://feeds.bbci.co.uk/news/technology/rss.xml": ("news", "BBC Tech"),
        "https://feeds.bbci.co.uk/news/world/rss.xml": ("news", "BBC World"),
        "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml": ("news", "NY Times Tech"),
        "https://www.theverge.com/rss/index.xml": ("news", "The Verge"),
        "https://feeds.arstechnica.com/arstechnica/index": ("news", "Ars Technica"),
        "https://techcrunch.com/feed/": ("news", "TechCrunch"),
        "https://www.wired.com/feed/rss": ("news", "Wired"),
        # ── AI ──
        "https://techcrunch.com/category/artificial-intelligence/feed/": ("ai", "TechCrunch AI"),
        "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml": ("ai", "The Verge AI"),
        "https://www.wired.com/feed/tag/ai/latest/rss": ("ai", "Wired AI"),
        "https://feeds.arstechnica.com/arstechnica/technology-lab": ("ai", "Ars Technica"),
        "https://www.technologyreview.com/feed/": ("ai", "MIT Tech Review"),
        # ── Crypto ──
        "https://decrypt.co/feed": ("crypto", "Decrypt"),
        "https://cointelegraph.com/rss": ("crypto", "CoinTelegraph"),
        # ── Cybersecurity ──
        "https://www.bleepingcomputer.com/feed/": ("cyber", "BleepingComputer"),
        "https://krebsonsecurity.com/feed/": ("cyber", "KrebsOnSecurity"),
        "https://thehackernews.com/feeds/posts/default": ("cyber", "The Hacker News"),
        # ── Entertainment — Sports ──
        "https://www.espn.com/espn/rss/news": ("entertainment", "ESPN"),
        "https://bleacherreport.com/articles/feed": ("entertainment", "Bleacher Report"),
        "https://feeds.bbci.co.uk/sport/rss.xml": ("entertainment", "BBC Sport"),
        # ── Entertainment — Movies & Series ──
        "https://variety.com/feed/": ("entertainment", "Variety"),
        "https://www.hollywoodreporter.com/feed/": ("entertainment", "Hollywood Reporter"),
        "https://deadline.com/feed/": ("entertainment", "Deadline"),
        "https://screenrant.com/feed/": ("entertainment", "Screen Rant"),
        # ── Entertainment — Celebrity & Gossip ──
        "https://www.tmz.com/rss.xml": ("entertainment", "TMZ"),
        "https://people.com/feed/": ("entertainment", "People"),
        # ── Entertainment — Gaming ──
        "https://feeds.feedburner.com/ign/all": ("entertainment", "IGN"),
        "https://www.polygon.com/rss/index.xml": ("entertainment", "Polygon"),
        "https://kotaku.com/rss": ("entertainment", "Kotaku"),
    }

    def run(self):
        if feedparser is None:
            self.logger.error("feedparser not installed — skipping NewsAgent")
            return

        for feed_url, (category, source_name) in self.FEEDS.items():
            if not self.is_quota_available(feed_url):
                self.logger.warning("Quota exhausted for %s — skipping", feed_url)
                continue
            try:
                self._process_feed(feed_url, category, source_name)
            except Exception as e:
                self.logger.error("Feed %s failed: %s", feed_url, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))

    def _process_feed(self, feed_url, category, source_name):
        """Parse an RSS feed and save new posts."""
        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:15]
        self.stats["fetched"] += len(entries)

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue

            link = entry.get("link", "")
            if not link:
                continue

            # Extract summary
            summary = ""
            if entry.get("summary"):
                import re
                summary = re.sub(r"<[^>]+>", "", entry["summary"])[:500]

            # Extract image from media or enclosure
            image_url = ""
            media = entry.get("media_content", [])
            if media:
                image_url = media[0].get("url", "")
            elif entry.get("media_thumbnail"):
                image_url = entry["media_thumbnail"][0].get("url", "")
            elif entry.get("enclosures"):
                for enc in entry["enclosures"]:
                    if enc.get("type", "").startswith("image"):
                        image_url = enc.get("href", enc.get("url", ""))
                        break

            # Parse published date
            published_at = None
            if entry.get("published_parsed"):
                try:
                    from time import mktime
                    published_at = datetime.utcfromtimestamp(mktime(entry["published_parsed"]))
                except Exception:
                    pass
            if not published_at and entry.get("updated_parsed"):
                try:
                    from time import mktime
                    published_at = datetime.utcfromtimestamp(mktime(entry["updated_parsed"]))
                except Exception:
                    pass

            # Extract tags
            tags = [category]
            if entry.get("tags"):
                for t in entry["tags"][:5]:
                    term = t.get("term", "")
                    if term:
                        tags.append(term.lower())

            self.save_post(
                title=title,
                content_url=link,
                category=category,
                source_name=source_name,
                source_type="rss",
                summary=summary,
                image_url=image_url,
                score=0,
                tags=tags,
                published_at=published_at,
            )
