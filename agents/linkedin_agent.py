"""
Tech2Earn v4.2 — LinkedIn Agent
Fetches articles from tech company blogs and professional content via
public RSS feeds. No API key required.

Sources:
  - Company engineering blogs (Google, Microsoft, Meta, etc.)
  - Tech publication RSS feeds focused on careers & professional development
  - LinkedIn Pulse equivalent via Feedspot/curated feeds
"""

import re
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class LinkedInAgent(BaseAgent):
    NAME = "LinkedInAgent"
    REQUEST_DELAY = 2.0

    # Company blogs and professional content RSS feeds
    FEEDS = {
        # ── Tech Company Engineering Blogs ──
        "https://blog.google/technology/ai/rss/": ("Google AI Blog", "ai"),
        "https://engineering.fb.com/feed/": ("Meta Engineering", "ai"),
        "https://aws.amazon.com/blogs/machine-learning/feed/": ("AWS ML Blog", "ai"),
        "https://openai.com/blog/rss.xml": ("OpenAI Blog", "ai"),
        "https://blogs.microsoft.com/ai/feed/": ("Microsoft AI", "ai"),
        "https://blog.cloudflare.com/rss/": ("Cloudflare Blog", "cyber"),
        "https://netflixtechblog.com/feed": ("Netflix Tech Blog", "entertainment"),
        "https://github.blog/feed/": ("GitHub Blog", "github"),
        "https://slack.engineering/feed/": ("Slack Engineering", "entertainment"),
        "https://engineering.linkedin.com/blog.rss": ("LinkedIn Engineering", "news"),

        # ── Professional Development & Career ──
        "https://hbr.org/topic/technology/feed": ("HBR Technology", "news"),
        "https://www.fastcompany.com/technology/rss": ("Fast Company Tech", "news"),
        "https://www.inc.com/rss/technology.xml": ("Inc Technology", "earn"),

        # ── Startup & Business ──
        "https://www.ycombinator.com/blog/rss/": ("Y Combinator Blog", "earn"),
        "https://a16z.com/feed/": ("a16z Blog", "earn"),
    }

    def run(self):
        if feedparser is None:
            self.logger.error("feedparser not installed — skipping LinkedInAgent")
            return

        self.logger.info("[%s] Fetching professional & company blog content...", self.NAME)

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
        """Parse a single RSS feed."""
        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:8]
        self.stats["fetched"] += len(entries)

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue

            link = entry.get("link", "")
            if not link:
                continue

            # Clean title
            title = title.replace("&amp;", "&").replace("&quot;", '"')
            title = title.replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")

            # Extract summary
            summary = ""
            if entry.get("summary"):
                summary = re.sub(r"<[^>]+>", "", entry["summary"])[:400]
            elif entry.get("description"):
                summary = re.sub(r"<[^>]+>", "", entry["description"])[:400]

            # Clean summary text
            summary = summary.replace("&amp;", "&").replace("&quot;", '"')
            summary = summary.replace("&#39;", "'")

            # SEO enhancement
            if summary and source_name not in summary:
                summary = "{} — via {}".format(summary.rstrip("."), source_name)

            # Extract image
            image_url = self._extract_image(entry)

            # Parse published date
            published_at = self._parse_date(entry)

            # Build tags
            tags = ["professional", category, source_name.lower().replace(" ", "-")]

            # Auto-categorize based on content
            combined = "{} {}".format(title, summary).lower()
            if any(kw in combined for kw in ["ai", "artificial intelligence", "machine learning", "llm", "gpt"]):
                category = "ai"
            elif any(kw in combined for kw in ["security", "hack", "breach", "vulnerability", "cyber"]):
                category = "cyber"
            elif any(kw in combined for kw in ["crypto", "blockchain", "bitcoin", "web3"]):
                category = "crypto"

            self.save_post(
                title=title[:500],
                content_url=link,
                category=category,
                source_name=source_name,
                source_type="rss",
                summary=summary[:500],
                image_url=image_url,
                score=0,
                tags=tags,
                published_at=published_at,
            )

    def _extract_image(self, entry):
        """Extract best image URL from a feed entry."""
        # Try media_content
        media = entry.get("media_content", [])
        if media and isinstance(media, list):
            url = media[0].get("url", "")
            if url:
                return url

        # Try media_thumbnail
        thumbs = entry.get("media_thumbnail", [])
        if thumbs and isinstance(thumbs, list):
            url = thumbs[0].get("url", "")
            if url:
                return url

        # Try enclosures
        enclosures = entry.get("enclosures", [])
        for enc in enclosures:
            if enc.get("type", "").startswith("image"):
                return enc.get("href", enc.get("url", ""))

        # Try img tag in summary
        summary = entry.get("summary", "")
        match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', summary)
        if match:
            return match.group(1)

        return ""

    def _parse_date(self, entry):
        """Parse published date from feed entry."""
        for field in ("published_parsed", "updated_parsed"):
            if entry.get(field):
                try:
                    from time import mktime
                    return datetime.utcfromtimestamp(mktime(entry[field]))
                except Exception:
                    pass
        return None
