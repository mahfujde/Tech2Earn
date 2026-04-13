"""
Tech2Earn v4.1 — Earn Money Agent
Finds blog posts, YouTube videos, Reels, and public content about
earning money using technology, side hustles, freelancing, and passive income.

Sources:
- YouTube channels (via RSS feeds)
- Blog RSS feeds (Smart Passive Income, Side Hustle Nation, Penny Hoarder, etc.)
- Reddit communities (r/beermoney, r/WorkOnline, r/sidehustle, r/freelance)
- Freelance platform blogs (Upwork, Fiverr)
- Crypto earning (Coinbase Learn, Binance Academy)

All from free RSS/public endpoints — zero API keys required.
"""

import re
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class EarnAgent(BaseAgent):
    NAME = "EarnAgent"
    REQUEST_DELAY = 2.5

    # -------------------------------------------------------------------
    # YouTube channels about earning money (via RSS)
    # -------------------------------------------------------------------
    YOUTUBE_CHANNELS = {
        # Graham Stephan — investing, passive income
        "UCa-h6n-6MfMfSasBvu6mxGg": ("Graham Stephan", ["investing", "passive-income", "youtube"]),
        # Andrei Jikh — crypto earning, investing
        "UCGy7SkBjcIAgTiwkXEtPnYg": ("Andrei Jikh", ["crypto-earn", "investing", "finance"]),
        # Ali Abdaal — productivity, side hustles
        "UCoOae5nYA7VqaXzerajD0lg": ("Ali Abdaal", ["side-hustle", "productivity", "youtube"]),
        # Pat Flynn — Smart Passive Income
        "UCGk1LbV-4KGmMsEhPGcQi_w": ("Pat Flynn", ["passive-income", "online-business"]),
        # Matt Par — make money on YouTube
        "UCkvK_5D4dm6dB1G1Z4NlHag": ("Matt Par", ["youtube-money", "side-hustle"]),
        # Charlie Chang — online business, investing
        "UCN5PmzSq2oGMraRnPpC_LZw": ("Charlie Chang", ["online-business", "investing"]),
    }

    # -------------------------------------------------------------------
    # Blog RSS feeds about earning
    # -------------------------------------------------------------------
    BLOG_FEEDS = {
        "https://www.smartpassiveincome.com/feed/": (
            "Smart Passive Income", ["passive-income", "online-business", "blogging"]
        ),
        "https://www.sidehustlenation.com/feed/": (
            "Side Hustle Nation", ["side-hustle", "freelance", "earn-online"]
        ),
        "https://www.thepennyhoarder.com/feed/": (
            "The Penny Hoarder", ["money-saving", "earn-online", "side-hustle"]
        ),
        "https://www.bankrate.com/feed/": (
            "Bankrate", ["finance", "investing", "earn-money"]
        ),
        "https://blog.hubstaff.com/feed/": (
            "Hubstaff Blog", ["freelance", "remote-work", "earn-online"]
        ),
        "https://www.cloudways.com/blog/feed/": (
            "Cloudways", ["web-business", "hosting", "earn-online"]
        ),
        "https://blog.fiverr.com/feed/": (
            "Fiverr Blog", ["freelance", "gig-economy", "side-hustle"]
        ),
    }

    # -------------------------------------------------------------------
    # Reddit communities
    # -------------------------------------------------------------------
    REDDIT_SUBS = [
        "beermoney",
        "WorkOnline",
        "sidehustle",
        "freelance",
        "passive_income",
        "MoneyMaking",
    ]

    # -------------------------------------------------------------------
    # SEO power words for title enhancement
    # -------------------------------------------------------------------
    SEO_POWER_WORDS = [
        "proven", "step-by-step", "ultimate guide", "how to",
        "best ways", "top methods", "easy", "fast",
    ]

    def run(self):
        """Run all earn-money sub-fetchers."""
        self.logger.info("[%s] Finding earning opportunities...", self.NAME)

        if feedparser is None:
            self.logger.error("feedparser not installed — skipping EarnAgent")
            return

        # 1. YouTube channels
        self._fetch_youtube_channels()

        # 2. Blog RSS feeds
        self._fetch_blog_feeds()

        # 3. Reddit communities
        self._fetch_reddit()

    def _fetch_youtube_channels(self):
        """Fetch latest videos from YouTube earning channels via RSS."""
        for channel_id, (channel_name, extra_tags) in self.YOUTUBE_CHANNELS.items():
            feed_url = "https://www.youtube.com/feeds/videos.xml?channel_id={}".format(channel_id)

            if not self.is_quota_available(feed_url):
                continue

            try:
                resp = self.human_request(feed_url, timeout=20)
                if not resp:
                    continue

                feed = feedparser.parse(resp.content)
                entries = feed.get("entries", [])[:5]
                self.stats["fetched"] += len(entries)

                for entry in entries:
                    title = entry.get("title", "").strip()
                    link = entry.get("link", "")
                    if not title or not link:
                        continue

                    # Extract video thumbnail
                    image_url = ""
                    media = entry.get("media_thumbnail", [])
                    if media and isinstance(media, list):
                        image_url = media[0].get("url", "")
                    if not image_url:
                        # YouTube default thumbnail
                        video_id = link.split("v=")[-1].split("&")[0] if "v=" in link else ""
                        if video_id:
                            image_url = "https://i.ytimg.com/vi/{}/maxresdefault.jpg".format(video_id)

                    # Summary from description
                    summary = ""
                    if entry.get("summary"):
                        summary = re.sub(r"<[^>]+>", "", entry["summary"])[:400]
                    if not summary:
                        summary = "Watch {} by {} — learn how to earn money using technology.".format(
                            title, channel_name
                        )

                    # SEO-enhanced summary
                    summary = self._enhance_summary(summary, channel_name)

                    # Parse published date
                    published_at = self._parse_date(entry)

                    tags = ["earn-online", "video"] + extra_tags
                    tags = list(dict.fromkeys(tags))

                    self.save_post(
                        title=title[:500],
                        content_url=link,
                        category="earn",
                        source_name=channel_name,
                        source_type="youtube",
                        summary=summary,
                        image_url=image_url,
                        score=0,
                        tags=tags,
                        published_at=published_at,
                    )

            except Exception as e:
                self.logger.error("YouTube channel %s failed: %s", channel_name, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain="youtube.com")

    def _fetch_blog_feeds(self):
        """Fetch from earning-focused blog RSS feeds."""
        for feed_url, (source_name, extra_tags) in self.BLOG_FEEDS.items():
            if not self.is_quota_available(feed_url):
                continue

            try:
                resp = self.human_request(feed_url, timeout=20)
                if not resp:
                    continue

                feed = feedparser.parse(resp.content)
                entries = feed.get("entries", [])[:8]
                self.stats["fetched"] += len(entries)

                for entry in entries:
                    title = entry.get("title", "").strip()
                    link = entry.get("link", "")
                    if not title or not link:
                        continue

                    summary = ""
                    if entry.get("summary"):
                        summary = re.sub(r"<[^>]+>", "", entry["summary"])[:400]

                    summary = self._enhance_summary(summary, source_name)

                    image_url = self._extract_image(entry)
                    published_at = self._parse_date(entry)

                    tags = ["earn-online"] + extra_tags
                    # Auto-detect content type
                    combined = "{} {}".format(title, summary).lower()
                    if any(kw in combined for kw in ["freelance", "gig", "upwork", "fiverr"]):
                        tags.append("freelance")
                    if any(kw in combined for kw in ["passive", "recurring", "dividend"]):
                        tags.append("passive-income")
                    if any(kw in combined for kw in ["crypto", "bitcoin", "defi", "stake"]):
                        tags.append("crypto-earn")
                    if any(kw in combined for kw in ["youtube", "tiktok", "creator", "content"]):
                        tags.append("creator-economy")

                    tags = list(dict.fromkeys(tags))

                    self.save_post(
                        title=title[:500],
                        content_url=link,
                        category="earn",
                        source_name=source_name,
                        source_type="rss",
                        summary=summary,
                        image_url=image_url,
                        score=0,
                        tags=tags,
                        published_at=published_at,
                    )

            except Exception as e:
                self.logger.error("Blog feed %s failed: %s", source_name, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))

    def _fetch_reddit(self):
        """Fetch top posts from earning-related subreddits."""
        for sub in self.REDDIT_SUBS:
            url = "https://www.reddit.com/r/{}/hot.json?limit=8".format(sub)

            if not self.is_quota_available(url):
                continue

            try:
                resp = self.human_request(url, timeout=20)
                if not resp or resp.status_code != 200:
                    continue

                data = resp.json()
                posts = data.get("data", {}).get("children", [])
                self.stats["fetched"] += len(posts)

                for post_data in posts:
                    post = post_data.get("data", {})
                    title = post.get("title", "").strip()
                    if not title or post.get("stickied"):
                        continue

                    permalink = "https://www.reddit.com{}".format(post.get("permalink", ""))
                    url_dest = post.get("url", permalink)
                    score = post.get("score", 0)

                    # Skip very low-score posts
                    if score < 5:
                        continue

                    summary = post.get("selftext", "")[:300]
                    if not summary:
                        summary = "Popular post from r/{} about earning money — {} upvotes. Read more at Reddit.".format(
                            sub, score
                        )

                    summary = self._enhance_summary(summary, "r/{}".format(sub))

                    image_url = ""
                    if post.get("thumbnail") and post["thumbnail"].startswith("http"):
                        image_url = post["thumbnail"]
                    elif post.get("preview", {}).get("images"):
                        try:
                            image_url = post["preview"]["images"][0]["source"]["url"].replace("&amp;", "&")
                        except (KeyError, IndexError):
                            pass

                    tags = ["earn-online", "reddit", "r/{}".format(sub)]
                    tags = list(dict.fromkeys(tags))

                    self.save_post(
                        title=title[:500],
                        content_url=permalink,
                        category="earn",
                        source_name="r/{}".format(sub),
                        source_type="reddit",
                        summary=summary,
                        image_url=image_url,
                        score=score,
                        tags=tags,
                    )

            except Exception as e:
                self.logger.error("Reddit r/%s failed: %s", sub, str(e))
                self.stats["errors"] += 1

            self.rate_limit(domain="reddit.com")

    def _enhance_summary(self, summary, source_name):
        """Add SEO-friendly suffix and clean up summary."""
        summary = summary.strip()
        if not summary:
            return ""

        # Clean HTML entities
        summary = summary.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        summary = summary.replace("&quot;", '"').replace("&#39;", "'")

        # Truncate to optimal SEO length
        if len(summary) > 280:
            summary = summary[:277] + "..."

        # Add source attribution
        if source_name and "Read more" not in summary:
            summary = "{} — Read more at {}".format(summary.rstrip("."), source_name)

        return summary[:500]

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
