"""
Tech2Earn v3.0 — Social Media Viral Agent
Fetches viral/trending content about Twitter/X, Instagram, TikTok and
social media culture from reliable RSS news sources, Reddit communities,
and Hacker News. All using publicly available, stable endpoints.
"""

import re
import random
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


class SocialAgent(BaseAgent):
    NAME = "SocialAgent"
    REQUEST_DELAY = 3.0  # Higher base delay for conservative scraping

    # -------------------------------------------------------------------
    # Source 1: RSS feeds from sites that COVER social media news/viral
    # These are stable, reliable RSS feeds — not social platforms themselves
    # -------------------------------------------------------------------
    SOCIAL_NEWS_FEEDS = {
        # Mashable Social Media — viral content and platform news
        "https://mashable.com/feeds/rss/social-media": ("social", "Mashable Social"),
        # The Verge — platform news often covers viral moments
        "https://www.theverge.com/rss/twitter/index.xml": ("social", "The Verge/Twitter"),
        "https://www.theverge.com/rss/tiktok/index.xml": ("social", "The Verge/TikTok"),
        "https://www.theverge.com/rss/instagram/index.xml": ("social", "The Verge/Instagram"),
        # TechCrunch Social
        "https://techcrunch.com/category/social/feed/": ("social", "TechCrunch Social"),
        # Engadget
        "https://www.engadget.com/rss.xml": ("social", "Engadget"),
        # Hacker News — high-signal viral tech discussion
        "https://hnrss.org/frontpage?points=100": ("social", "Hacker News"),
    }

    # Social media keywords to filter relevant posts from general feeds
    SOCIAL_KEYWORDS = [
        "twitter", "x.com", "elon musk", "tweet", "viral",
        "instagram", "reels", "influencer", "meta",
        "tiktok", "tik tok", "short video", "bytedance",
        "social media", "trending", "threads", "bluesky",
        "mastodon", "fediverse", "youtube shorts",
        "content creator", "algorithm", "platform",
        "engagement", "followers", "likes", "shares",
        "meme", "go viral", "went viral", "breaking",
    ]

    # -------------------------------------------------------------------
    # Source 2: Reddit communities about social media & viral content
    # Reddit .json API — stable and public (with proper User-Agent)
    # -------------------------------------------------------------------
    SOCIAL_SUBREDDITS = {
        "socialmedia": "social",
        "TikTokCringe": "social",       # Viral TikTok content
        "twitter": "social",             # Twitter/X news
        "Instagram": "social",           # Instagram news
        "OutOfTheLoop": "social",        # Viral trends explained
        "InternetIsBeautiful": "social", # Viral web finds
    }

    # -------------------------------------------------------------------
    # Source 3: Nitter RSS mirrors for Twitter/X (best-effort fallback)
    # -------------------------------------------------------------------
    NITTER_INSTANCES = [
        "https://nitter.privacydev.net",
        "https://nitter.poast.org",
        "https://xcancel.com",
    ]

    TWITTER_ACCOUNTS = {
        "OpenAI": ("ai", "OpenAI"),
        "elonmusk": ("social", "Elon Musk"),
        "MKBHD": ("social", "MKBHD"),
        "VitalikButerin": ("crypto", "Vitalik Buterin"),
        "veraborge": ("social", "The Verge"),
    }

    def run(self):
        """Run all social media sub-fetchers sequentially."""
        self.logger.info("[%s] Fetching social media viral content...", self.NAME)

        # 1. RSS news feeds (most reliable — always try first)
        self._fetch_social_news_feeds()

        # 2. Reddit social communities
        self._fetch_reddit_social()

        # 3. Nitter/Twitter fallback (best-effort — may be down)
        self._fetch_twitter_fallback()

    # ===================================================================
    # RSS News Feeds — MOST RELIABLE SOURCE
    # ===================================================================
    def _fetch_social_news_feeds(self):
        """Fetch social media news from established RSS feeds."""
        if feedparser is None:
            self.logger.error("feedparser not installed — skipping RSS feeds")
            return

        for feed_url, (category, source_name) in self.SOCIAL_NEWS_FEEDS.items():
            if not self.is_quota_available(feed_url):
                self.logger.warning("Quota exhausted for %s — skipping", feed_url)
                continue

            try:
                self._process_social_feed(feed_url, category, source_name)
            except Exception as e:
                self.logger.error("Social feed %s failed: %s", feed_url, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))

    def _process_social_feed(self, feed_url, category, source_name):
        """Parse an RSS feed and save social-media-relevant posts."""
        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:10]

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue

            link = entry.get("link", "")
            if not link:
                continue

            summary = ""
            if entry.get("summary"):
                summary = re.sub(r"<[^>]+>", "", entry["summary"])[:500]

            # For general feeds (like Engadget, HN), filter to social topics
            if source_name in ("Engadget", "Hacker News"):
                combined_text = "{} {}".format(title, summary).lower()
                if not any(kw in combined_text for kw in self.SOCIAL_KEYWORDS):
                    continue

            # Extract image
            image_url = ""
            if entry.get("media_content"):
                media = entry["media_content"]
                if media and isinstance(media, list):
                    image_url = media[0].get("url", "")
            if not image_url and entry.get("media_thumbnail"):
                thumbs = entry["media_thumbnail"]
                if thumbs and isinstance(thumbs, list):
                    image_url = thumbs[0].get("url", "")
            if not image_url:
                # Try to extract from summary HTML
                img_match = re.search(
                    r'<img[^>]+src=["\']([^"\']+)["\']', entry.get("summary", "")
                )
                if img_match:
                    image_url = img_match.group(1)

            # Parse date
            published_at = None
            if entry.get("published_parsed"):
                try:
                    from time import mktime
                    published_at = datetime.utcfromtimestamp(
                        mktime(entry["published_parsed"])
                    )
                except Exception:
                    pass

            # Determine source_type tag from content
            source_type = self._detect_platform(title, summary)

            # Build tags
            tags = ["social", "viral", source_type]
            if "ai" in title.lower() or "artificial intelligence" in title.lower():
                tags.append("ai")
            if "crypto" in title.lower() or "bitcoin" in title.lower():
                tags.append("crypto")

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

        self.stats["fetched"] += len(entries)

    def _detect_platform(self, title, summary):
        """Detect which social platform a post is about."""
        text = "{} {}".format(title, summary).lower()

        if any(kw in text for kw in ["twitter", "x.com", "tweet", "elon musk x "]):
            return "twitter"
        if any(kw in text for kw in ["instagram", "reels", "ig "]):
            return "instagram"
        if any(kw in text for kw in ["tiktok", "tik tok", "bytedance"]):
            return "tiktok"
        if any(kw in text for kw in ["threads", "meta threads"]):
            return "threads"
        if any(kw in text for kw in ["bluesky", "bsky"]):
            return "bluesky"
        if any(kw in text for kw in ["mastodon", "fediverse"]):
            return "mastodon"
        if any(kw in text for kw in ["youtube", "shorts"]):
            return "youtube"

        return "social"

    # ===================================================================
    # Reddit Social Communities
    # ===================================================================
    def _fetch_reddit_social(self):
        """Fetch trending posts from social-media-related subreddits."""
        for subreddit, category in self.SOCIAL_SUBREDDITS.items():
            if not self.is_quota_available("https://www.reddit.com"):
                self.logger.warning("Reddit quota exhausted — stopping social Reddit")
                break

            try:
                self._fetch_social_subreddit(subreddit, category)
            except Exception as e:
                self.logger.error("Reddit r/%s failed: %s", subreddit, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain="www.reddit.com")

    def _fetch_social_subreddit(self, subreddit, category):
        """Fetch top posts from a social-media subreddit."""
        url = "https://www.reddit.com/r/{}/hot.json?limit=5".format(subreddit)

        resp = self.human_request(url)
        if not resp:
            self.stats["errors"] += 1
            return

        try:
            data = resp.json()
        except Exception:
            self.stats["errors"] += 1
            return

        posts = data.get("data", {}).get("children", [])
        self.stats["fetched"] += len(posts)

        for item in posts:
            post = item.get("data", {})
            title = post.get("title", "").strip()

            if not title or post.get("stickied"):
                continue

            score = post.get("score", 0)
            if score < 10:
                continue  # Skip low-engagement posts

            permalink = post.get("permalink", "")
            content_url = "https://www.reddit.com{}".format(permalink)

            summary = post.get("selftext", "")[:500] if post.get("selftext") else ""

            image_url = ""
            if post.get("thumbnail") and post["thumbnail"].startswith("http"):
                image_url = post["thumbnail"]
            if not image_url and post.get("url", "").endswith(
                (".jpg", ".jpeg", ".png", ".gif", ".webp")
            ):
                image_url = post["url"]

            # Parse created timestamp
            published_at = None
            created = post.get("created_utc")
            if created:
                try:
                    published_at = datetime.utcfromtimestamp(created)
                except Exception:
                    pass

            # Detect platform from post content
            source_type = self._detect_platform(title, summary)

            self.save_post(
                title=title[:500],
                content_url=content_url,
                category=category,
                source_name="Reddit/r/{}".format(subreddit),
                source_type=source_type,
                summary=summary,
                image_url=image_url,
                score=score,
                tags=["social", "reddit", "viral", subreddit.lower()],
                published_at=published_at,
            )

    # ===================================================================
    # Twitter/X via Nitter (best-effort fallback)
    # ===================================================================
    def _fetch_twitter_fallback(self):
        """Best-effort: try Nitter RSS mirrors for Twitter content."""
        if feedparser is None:
            return

        working_instance = self._find_working_nitter()
        if not working_instance:
            self.logger.info("No working Nitter instance — Twitter fallback skipped")
            return

        self.logger.info("Using Nitter instance: %s", working_instance)

        for account, (category, display_name) in self.TWITTER_ACCOUNTS.items():
            if not self.is_quota_available(working_instance):
                break

            try:
                self._fetch_nitter_feed(working_instance, account, display_name)
            except Exception as e:
                self.logger.error("Nitter @%s failed: %s", account, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain=self.rate_limiter.get_domain(working_instance))

    def _find_working_nitter(self):
        """Test Nitter instances — return first working one or None."""
        instances = list(self.NITTER_INSTANCES)
        random.shuffle(instances)

        for instance in instances:
            if not self.is_quota_available(instance):
                continue
            try:
                resp = self.human_request(
                    "{}/OpenAI/rss".format(instance), timeout=8
                )
                if resp and resp.status_code == 200:
                    return instance
            except Exception:
                continue
            self.rate_limit(domain=self.rate_limiter.get_domain(instance))

        return None

    def _fetch_nitter_feed(self, instance, account, display_name):
        """Fetch an account RSS feed from a Nitter instance."""
        url = "{}/{}/rss".format(instance, account)

        resp = self.human_request(url, timeout=15)
        if not resp:
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:5]
        self.stats["fetched"] += len(entries)

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue
            if len(title) > 200:
                title = title[:197] + "..."

            link = entry.get("link", "")
            if not link:
                continue
            if instance in link:
                link = link.replace(instance, "https://x.com")

            summary = ""
            if entry.get("summary"):
                summary = re.sub(r"<[^>]+>", "", entry["summary"])[:500]

            published_at = None
            if entry.get("published_parsed"):
                try:
                    from time import mktime
                    published_at = datetime.utcfromtimestamp(
                        mktime(entry["published_parsed"])
                    )
                except Exception:
                    pass

            self.save_post(
                title=title,
                content_url=link,
                category="social",
                source_name="Twitter/{}".format(display_name),
                source_type="twitter",
                summary=summary,
                score=0,
                tags=["social", "twitter", "viral", account.lower()],
                published_at=published_at,
            )
