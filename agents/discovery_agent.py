"""
Tech2Earn v4.0 — Discovery Agent
Searches for upcoming and trending content people actively seek:
- Upcoming movies & TV series release dates
- Sports events, matches, and schedules
- Tech tools and product launches
- How to earn money online (side hustles, freelancing)
- Tech conferences and events

All from free RSS/public endpoints — zero API keys required.
"""

import re
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class DiscoveryAgent(BaseAgent):
    NAME = "DiscoveryAgent"
    REQUEST_DELAY = 2.5

    # -------------------------------------------------------------------
    # Source Config — Maps feed URLs to (category, source_name, tags[])
    # -------------------------------------------------------------------

    # Upcoming Movies, TV Shows, Streaming
    ENTERTAINMENT_FEEDS = {
        "https://www.rottentomatoes.com/feeds/opening-this-week": (
            "entertainment", "Rotten Tomatoes", ["movies", "upcoming", "releases"]
        ),
        "https://www.whats-on-netflix.com/feed/": (
            "entertainment", "What's on Netflix", ["netflix", "streaming", "series"]
        ),
        "https://collider.com/feed/": (
            "entertainment", "Collider", ["movies", "series", "reviews"]
        ),
        "https://www.ign.com/articles/feed/movies": (
            "entertainment", "IGN Movies", ["movies", "upcoming", "trailers"]
        ),
        "https://www.cinemablend.com/rss/topic/news/movies": (
            "entertainment", "CinemaBlend", ["movies", "news", "upcoming"]
        ),
    }

    # Sports Events, Matches, Schedules
    SPORTS_FEEDS = {
        "https://www.espn.com/espn/rss/soccer/news": (
            "entertainment", "ESPN Soccer", ["sports", "soccer", "football", "matches"]
        ),
        "https://www.espn.com/espn/rss/nba/news": (
            "entertainment", "ESPN NBA", ["sports", "basketball", "nba"]
        ),
        "https://www.espn.com/espn/rss/nfl/news": (
            "entertainment", "ESPN NFL", ["sports", "football", "nfl"]
        ),
        "https://www.skysports.com/rss/12040": (
            "entertainment", "Sky Sports Football", ["sports", "football", "premier-league"]
        ),
        "https://www.skysports.com/rss/12118": (
            "entertainment", "Sky Sports F1", ["sports", "formula1", "racing"]
        ),
        "https://www.bbc.co.uk/sport/football/rss.xml": (
            "entertainment", "BBC Football", ["sports", "football", "schedule"]
        ),
    }

    # Tech Tools, Product Launches, Product Hunt
    TOOLS_FEEDS = {
        "https://www.producthunt.com/feed": (
            "entertainment", "Product Hunt", ["tools", "products", "startups", "launch"]
        ),
        "https://alternativeto.net/news/feed/": (
            "entertainment", "AlternativeTo", ["tools", "alternatives", "software"]
        ),
        "https://techcrunch.com/category/startups/feed/": (
            "entertainment", "TechCrunch Startups", ["startups", "tools", "funding"]
        ),
    }

    # Earn Money Online, Side Hustles, Freelancing
    EARN_FEEDS = {
        "https://www.sidehustlenation.com/feed/": (
            "entertainment", "Side Hustle Nation", ["earn-online", "side-hustle", "money"]
        ),
        "https://blog.hubstaff.com/feed/": (
            "entertainment", "Hubstaff Blog", ["freelance", "remote-work", "earn-online"]
        ),
        "https://www.cloudways.com/blog/feed/": (
            "entertainment", "Cloudways", ["earn-online", "web-business", "hosting"]
        ),
    }

    # Upcoming events keywords for filtering general feeds
    EVENT_KEYWORDS = [
        "upcoming", "release date", "premiere", "launch",
        "schedule", "fixture", "match", "vs", "versus",
        "free stream", "where to watch", "how to watch",
        "free trial", "premiere date", "trailer",
        "season", "episode", "new season", "returns",
        "conference", "keynote", "event",
        "side hustle", "earn", "make money", "freelance",
        "passive income", "online business",
    ]

    def run(self):
        """Run all discovery sub-fetchers."""
        self.logger.info("[%s] Discovering upcoming content...", self.NAME)

        if feedparser is None:
            self.logger.error("feedparser not installed — skipping DiscoveryAgent")
            return

        all_feeds = {}
        all_feeds.update(self.ENTERTAINMENT_FEEDS)
        all_feeds.update(self.SPORTS_FEEDS)
        all_feeds.update(self.TOOLS_FEEDS)
        all_feeds.update(self.EARN_FEEDS)

        for feed_url, (category, source_name, tags) in all_feeds.items():
            if not self.is_quota_available(feed_url):
                self.logger.warning("Quota exhausted for %s — skipping", feed_url)
                continue

            try:
                self._process_discovery_feed(feed_url, category, source_name, tags)
            except Exception as e:
                self.logger.error("Discovery feed %s failed: %s", feed_url, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))

    def _process_discovery_feed(self, feed_url, category, source_name, extra_tags):
        """Parse an RSS feed and save content posts."""
        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:12]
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
                summary = re.sub(r"<[^>]+>", "", entry["summary"])[:500]

            # Extract image
            image_url = self._extract_image(entry)

            # Parse published date
            published_at = self._parse_date(entry)

            # Build tags from extra_tags + entry tags
            tags = list(extra_tags)
            tags.append(category)
            if entry.get("tags"):
                for t in entry["tags"][:5]:
                    term = t.get("term", "")
                    if term:
                        tags.append(term.lower())

            # Auto-detect content type for smart tagging
            combined = "{} {}".format(title, summary).lower()
            if any(kw in combined for kw in ["free stream", "free watch", "free trial"]):
                tags.append("free-streaming")
            if any(kw in combined for kw in ["paid", "subscription", "premium", "subscribe"]):
                tags.append("paid-streaming")
            if any(kw in combined for kw in ["upcoming", "release date", "premiere"]):
                tags.append("upcoming")
            if any(kw in combined for kw in ["schedule", "fixture", "match day"]):
                tags.append("schedule")

            # Determine source_type from content
            source_type = "rss"
            if any(kw in combined for kw in ["match", "vs", "score", "goal", "league"]):
                source_type = "sports"
            elif any(kw in combined for kw in ["movie", "film", "trailer", "box office"]):
                source_type = "movies"
            elif any(kw in combined for kw in ["series", "season", "episode", "show"]):
                source_type = "series"
            elif any(kw in combined for kw in ["earn", "money", "hustle", "freelance", "income"]):
                source_type = "earn"
            elif any(kw in combined for kw in ["tool", "app", "product", "launch", "startup"]):
                source_type = "tools"

            # De-duplicate tags
            tags = list(dict.fromkeys(tags))

            self.save_post(
                title=title[:500],
                content_url=link,
                category=category,
                source_name=source_name,
                source_type=source_type,
                summary=summary,
                image_url=image_url,
                score=0,
                tags=tags,
                published_at=published_at,
            )

    def _extract_image(self, entry):
        """Extract the best image URL from a feed entry."""
        image_url = ""
        media = entry.get("media_content", [])
        if media and isinstance(media, list):
            image_url = media[0].get("url", "")
        if not image_url and entry.get("media_thumbnail"):
            thumbs = entry["media_thumbnail"]
            if thumbs and isinstance(thumbs, list):
                image_url = thumbs[0].get("url", "")
        if not image_url and entry.get("enclosures"):
            for enc in entry["enclosures"]:
                if enc.get("type", "").startswith("image"):
                    image_url = enc.get("href", enc.get("url", ""))
                    break
        if not image_url:
            img_match = re.search(
                r'<img[^>]+src=["\']([^"\']+)["\']', entry.get("summary", "")
            )
            if img_match:
                image_url = img_match.group(1)
        return image_url

    def _parse_date(self, entry):
        """Parse the published date from a feed entry."""
        for field in ("published_parsed", "updated_parsed"):
            if entry.get(field):
                try:
                    from time import mktime
                    return datetime.utcfromtimestamp(mktime(entry[field]))
                except Exception:
                    pass
        return None
