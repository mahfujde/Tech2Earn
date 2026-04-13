"""
Tech2Earn v4.2 — Twitter Trending Agent
Fetches trending tech content from Twitter/X using:
  1. Twitter API v2 Free Tier (if TWITTER_BEARER_TOKEN is set)
     - 1,500 tweets/month, read-only
  2. RSS Bridge instances (no key needed, fallback)
  3. Nitter instances (backup fallback)

Tracks curated tech accounts and trending hashtags.
"""

import os
import re
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class TwitterTrendingAgent(BaseAgent):
    NAME = "TwitterTrendingAgent"
    REQUEST_DELAY = 2.5

    # Curated tech accounts to follow
    ACCOUNTS = {
        "elonmusk": ("Elon Musk", "news"),
        "OpenAI": ("OpenAI", "ai"),
        "GoogleAI": ("Google AI", "ai"),
        "huaboreshijaponface": ("Hugging Face", "ai"),
        "ycombinator": ("Y Combinator", "earn"),
        "github": ("GitHub", "github"),
        "veraboreshijapon": ("The Verge", "news"),
        "techcrunch": ("TechCrunch", "news"),
        "CoinDesk": ("CoinDesk", "crypto"),
        "caboreshijapon_one": ("CISA", "cyber"),
        "TechtwoEarn": ("Tech2Earn", "news"),
    }

    # Search queries for Twitter API
    SEARCH_QUERIES = [
        ("AI trending -is:retweet lang:en", "ai"),
        ("crypto news -is:retweet lang:en", "crypto"),
        ("cybersecurity breach -is:retweet lang:en", "cyber"),
        ("make money online side hustle -is:retweet lang:en", "earn"),
    ]

    # RSS Bridge instances (free, no auth)
    RSS_BRIDGE_INSTANCES = [
        "https://rss-bridge.org/bridge01",
        "https://wtf.roflcopter.fr/rss-bridge",
    ]

    def run(self):
        bearer_token = os.environ.get("TWITTER_BEARER_TOKEN", "").strip()

        if bearer_token:
            self.logger.info("[%s] Using Twitter API v2 (free tier)", self.NAME)
            self._fetch_via_api(bearer_token)
        else:
            self.logger.info("[%s] No bearer token — using RSS Bridge fallback", self.NAME)
            self._fetch_via_rss_bridge()

    # ─────────────────────────────────────────────
    # Method 1: Twitter API v2 (Free Tier)
    # ─────────────────────────────────────────────
    def _fetch_via_api(self, bearer_token):
        """Fetch tweets using Twitter API v2 free tier."""
        headers = {
            "Authorization": "Bearer {}".format(bearer_token),
        }

        # 1. Fetch from curated accounts (user timeline)
        for username, (display_name, category) in self.ACCOUNTS.items():
            try:
                self._fetch_user_tweets(username, display_name, category, headers)
            except Exception as e:
                self.logger.error("Twitter user @%s failed: %s", username, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain="api.twitter.com")

        # 2. Search queries
        for query, category in self.SEARCH_QUERIES:
            try:
                self._search_tweets(query, category, headers)
            except Exception as e:
                self.logger.error("Twitter search '%s' failed: %s", query[:30], str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain="api.twitter.com")

    def _fetch_user_tweets(self, username, display_name, category, headers):
        """Fetch recent tweets from a user's timeline."""
        # First get user ID
        url = "https://api.twitter.com/2/users/by/username/{}".format(username)
        resp = self.safe_request(url, timeout=15, headers=headers)
        if not resp or resp.status_code != 200:
            return

        data = resp.json()
        user_id = data.get("data", {}).get("id")
        if not user_id:
            return

        self.rate_limit(domain="api.twitter.com")

        # Get recent tweets
        tweets_url = (
            "https://api.twitter.com/2/users/{}/tweets"
            "?max_results=5"
            "&tweet.fields=created_at,public_metrics,text"
            "&expansions=attachments.media_keys"
            "&media.fields=url,preview_image_url"
        ).format(user_id)

        resp = self.safe_request(tweets_url, timeout=15, headers=headers)
        if not resp or resp.status_code != 200:
            return

        data = resp.json()
        tweets = data.get("data", [])
        self.stats["fetched"] += len(tweets)

        # Media lookup
        media_map = {}
        for media in data.get("includes", {}).get("media", []):
            key = media.get("media_key", "")
            media_map[key] = media.get("url", "") or media.get("preview_image_url", "")

        for tweet in tweets:
            text = tweet.get("text", "").strip()
            if not text or len(text) < 30:
                continue

            # Skip retweets
            if text.startswith("RT @"):
                continue

            tweet_id = tweet.get("id", "")
            link = "https://twitter.com/{}/status/{}".format(username, tweet_id)

            # Title: first sentence or first 120 chars
            title = text.split("\n")[0][:200]
            if len(title) < 20:
                title = text[:200]
            title = re.sub(r"https?://\S+", "", title).strip()  # Remove URLs from title

            if len(title) < 15:
                continue

            summary = text[:500]

            # Get metrics
            metrics = tweet.get("public_metrics", {})
            score = metrics.get("like_count", 0) + metrics.get("retweet_count", 0) * 2

            # Published date
            published_at = None
            created_at = tweet.get("created_at", "")
            if created_at:
                try:
                    published_at = datetime.fromisoformat(
                        created_at.replace("Z", "+00:00")
                    ).replace(tzinfo=None)
                except Exception:
                    pass

            # Image from attachments
            image_url = ""
            attachments = tweet.get("attachments", {})
            for key in attachments.get("media_keys", []):
                if key in media_map:
                    image_url = media_map[key]
                    break

            self.save_post(
                title=title[:500],
                content_url=link,
                category=category,
                source_name="@{}".format(username),
                source_type="twitter",
                summary=summary,
                image_url=image_url,
                score=score,
                tags=["twitter", "viral", category],
                published_at=published_at,
            )

    def _search_tweets(self, query, category, headers):
        """Search recent tweets."""
        url = (
            "https://api.twitter.com/2/tweets/search/recent"
            "?query={}&max_results=10"
            "&tweet.fields=created_at,public_metrics,author_id"
            "&sort_order=relevancy"
        ).format(query.replace(" ", "%20"))

        resp = self.safe_request(url, timeout=15, headers=headers)
        if not resp or resp.status_code != 200:
            return

        data = resp.json()
        tweets = data.get("data", [])
        self.stats["fetched"] += len(tweets)

        for tweet in tweets:
            text = tweet.get("text", "").strip()
            if not text or len(text) < 40:
                continue

            tweet_id = tweet.get("id", "")
            author_id = tweet.get("author_id", "")
            link = "https://twitter.com/i/status/{}".format(tweet_id)

            title = re.sub(r"https?://\S+", "", text.split("\n")[0][:200]).strip()
            if len(title) < 15:
                continue

            metrics = tweet.get("public_metrics", {})
            score = metrics.get("like_count", 0) + metrics.get("retweet_count", 0) * 2

            # Only high-engagement tweets from search
            if score < 10:
                self.stats["skipped"] += 1
                continue

            published_at = None
            created_at = tweet.get("created_at", "")
            if created_at:
                try:
                    published_at = datetime.fromisoformat(
                        created_at.replace("Z", "+00:00")
                    ).replace(tzinfo=None)
                except Exception:
                    pass

            self.save_post(
                title=title[:500],
                content_url=link,
                category=category,
                source_name="Twitter Search",
                source_type="twitter",
                summary=text[:500],
                score=score,
                tags=["twitter", "viral", "trending", category],
                published_at=published_at,
            )

    # ─────────────────────────────────────────────
    # Method 2: RSS Bridge Fallback
    # ─────────────────────────────────────────────
    def _fetch_via_rss_bridge(self):
        """Fetch tweets via RSS Bridge instances (no auth needed)."""
        if feedparser is None:
            self.logger.error("feedparser not installed")
            return

        for username, (display_name, category) in list(self.ACCOUNTS.items())[:6]:
            fetched = False
            for bridge in self.RSS_BRIDGE_INSTANCES:
                if fetched:
                    break

                feed_url = (
                    "{}/?action=display&bridge=TwitterBridge"
                    "&context=By+username&u={}&norep=on&noretweet=on"
                    "&format=Atom"
                ).format(bridge, username)

                try:
                    resp = self.human_request(feed_url, timeout=20)
                    if not resp or resp.status_code != 200:
                        continue

                    feed = feedparser.parse(resp.content)
                    entries = feed.get("entries", [])[:5]
                    if not entries:
                        continue

                    fetched = True
                    self.stats["fetched"] += len(entries)

                    for entry in entries:
                        title = entry.get("title", "").strip()
                        if not title or len(title) < 15:
                            continue

                        link = entry.get("link", "")
                        summary = ""
                        if entry.get("summary"):
                            summary = re.sub(r"<[^>]+>", "", entry["summary"])[:400]

                        published_at = None
                        if entry.get("published_parsed"):
                            try:
                                from time import mktime
                                published_at = datetime.utcfromtimestamp(
                                    mktime(entry["published_parsed"])
                                )
                            except Exception:
                                pass

                        # Clean URLs from title
                        title = re.sub(r"https?://\S+", "", title).strip()[:200]
                        if len(title) < 15:
                            continue

                        self.save_post(
                            title=title[:500],
                            content_url=link,
                            category=category,
                            source_name="@{}".format(username),
                            source_type="twitter",
                            summary=summary,
                            score=0,
                            tags=["twitter", "viral", category],
                            published_at=published_at,
                        )

                except Exception as e:
                    self.logger.warning("RSS Bridge %s for @%s failed: %s", bridge, username, str(e))

                self.rate_limit(domain=self.rate_limiter.get_domain(bridge))
