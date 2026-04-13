"""
Tech2Earn v4.2 — YouTube Trending Agent
Uses YouTube Data API v3 (free tier: 10,000 units/day) to fetch:
  1. Trending tech videos (mostPopular)
  2. Search results for tech/AI/crypto/earn keywords
  3. Channel uploads from curated tech channels

Falls back to RSS feeds if API key is missing.
"""

import os
import re
from datetime import datetime
from agents.base_agent import BaseAgent


class YouTubeTrendingAgent(BaseAgent):
    NAME = "YouTubeTrendingAgent"
    REQUEST_DELAY = 1.0  # YouTube API doesn't need slow delays

    API_BASE = "https://www.googleapis.com/youtube/v3"

    # Search queries for different categories
    SEARCH_QUERIES = {
        "ai": [
            "AI news today",
            "artificial intelligence latest",
            "ChatGPT GPT-4 latest",
        ],
        "crypto": [
            "crypto news today",
            "bitcoin ethereum update",
        ],
        "earn": [
            "make money online 2026",
            "side hustle passive income",
            "earn money technology",
        ],
        "cyber": [
            "cybersecurity news today",
            "hacking data breach latest",
        ],
    }

    # Maximum API units per run (stay well under 10k daily limit)
    MAX_UNITS_PER_RUN = 500

    def run(self):
        api_key = os.environ.get("YOUTUBE_API_KEY", "")
        if not api_key:
            self.logger.warning("[%s] No YOUTUBE_API_KEY — skipping", self.NAME)
            return

        self._units_used = 0

        # 1. Trending videos (costs 1 unit per item returned)
        self._fetch_trending(api_key)

        # 2. Search for tech content (costs 100 units per search)
        self._search_tech_content(api_key)

    def _fetch_trending(self, api_key):
        """Fetch trending/popular videos in the US."""
        if self._units_used >= self.MAX_UNITS_PER_RUN:
            return

        url = "{}/videos?part=snippet,statistics&chart=mostPopular&regionCode=US&videoCategoryId=28&maxResults=10&key={}".format(
            self.API_BASE, api_key
        )

        try:
            resp = self.safe_request(url, timeout=15)
            if not resp or resp.status_code != 200:
                self.logger.error("YouTube trending API failed: %s", resp.status_code if resp else "no response")
                return

            data = resp.json()
            self._units_used += 3  # videos.list costs 1-3 units
            items = data.get("items", [])
            self.stats["fetched"] += len(items)

            for item in items:
                self._process_video(item, "entertainment", "YouTube Trending")

        except Exception as e:
            self.logger.error("Trending fetch failed: %s", str(e))
            self.stats["errors"] += 1

    def _search_tech_content(self, api_key):
        """Search YouTube for tech content across categories."""
        for category, queries in self.SEARCH_QUERIES.items():
            for query in queries:
                if self._units_used >= self.MAX_UNITS_PER_RUN:
                    self.logger.info("API unit cap reached (%d) — stopping", self._units_used)
                    return

                try:
                    self._do_search(api_key, query, category)
                except Exception as e:
                    self.logger.error("Search '%s' failed: %s", query, str(e))
                    self.stats["errors"] += 1

                self.rate_limit(domain="googleapis.com")

    def _do_search(self, api_key, query, category):
        """Execute a single YouTube search and process results."""
        url = (
            "{}/search?part=snippet&q={}&type=video&order=date"
            "&relevanceLanguage=en&maxResults=5&key={}"
        ).format(self.API_BASE, query.replace(" ", "+"), api_key)

        resp = self.safe_request(url, timeout=15)
        if not resp or resp.status_code != 200:
            self.stats["errors"] += 1
            return

        data = resp.json()
        self._units_used += 100  # search.list costs 100 units
        items = data.get("items", [])
        self.stats["fetched"] += len(items)

        for item in items:
            video_id = item.get("id", {}).get("videoId", "")
            if not video_id:
                continue

            snippet = item.get("snippet", {})
            title = snippet.get("title", "").strip()
            if not title:
                continue

            # De-HTML-escape the title
            title = title.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
            title = title.replace("&lt;", "<").replace("&gt;", ">")

            link = "https://www.youtube.com/watch?v={}".format(video_id)
            description = snippet.get("description", "")[:400]
            description = description.replace("&amp;", "&").replace("&quot;", '"')

            # Best thumbnail
            thumbs = snippet.get("thumbnails", {})
            image_url = ""
            for quality in ("maxres", "high", "medium", "default"):
                if quality in thumbs:
                    image_url = thumbs[quality].get("url", "")
                    break
            if not image_url:
                image_url = "https://img.youtube.com/vi/{}/maxresdefault.jpg".format(video_id)

            channel_name = snippet.get("channelTitle", "YouTube")
            published_at = self._parse_date(snippet.get("publishedAt", ""))

            # SEO-enhanced summary
            summary = description if description else "Watch: {} — via {} on YouTube".format(title, channel_name)

            self.save_post(
                title=title[:500],
                content_url=link,
                category=category,
                source_name=channel_name,
                source_type="youtube",
                summary=summary,
                image_url=image_url,
                score=0,
                tags=["video", category, "youtube", "trending"],
                published_at=published_at,
            )

    def _process_video(self, item, category, source_label):
        """Process a single video item from the API response."""
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        video_id = item.get("id", "")
        if isinstance(video_id, dict):
            video_id = video_id.get("videoId", "")

        title = snippet.get("title", "").strip()
        if not title:
            return

        title = title.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")

        link = "https://www.youtube.com/watch?v={}".format(video_id)
        description = snippet.get("description", "")[:400]

        # Best thumbnail
        thumbs = snippet.get("thumbnails", {})
        image_url = ""
        for quality in ("maxres", "high", "medium", "default"):
            if quality in thumbs:
                image_url = thumbs[quality].get("url", "")
                break

        channel_name = snippet.get("channelTitle", source_label)
        view_count = int(stats.get("viewCount", 0))
        published_at = self._parse_date(snippet.get("publishedAt", ""))

        # Auto-categorize based on title/description
        combined = "{} {}".format(title, description).lower()
        if any(kw in combined for kw in ["ai", "artificial intelligence", "chatgpt", "gpt", "llm", "machine learning"]):
            category = "ai"
        elif any(kw in combined for kw in ["crypto", "bitcoin", "ethereum", "defi", "web3"]):
            category = "crypto"
        elif any(kw in combined for kw in ["hack", "cyber", "security", "breach", "malware"]):
            category = "cyber"
        elif any(kw in combined for kw in ["earn", "money", "passive income", "side hustle", "freelance"]):
            category = "earn"

        summary = description if description else "Trending on YouTube: {} — {} views".format(title, view_count)

        self.save_post(
            title=title[:500],
            content_url=link,
            category=category,
            source_name=channel_name,
            source_type="youtube",
            summary=summary,
            image_url=image_url,
            score=min(view_count // 1000, 999),  # Normalize score
            tags=["video", "trending", "youtube", category],
            published_at=published_at,
        )

    def _parse_date(self, date_str):
        """Parse ISO 8601 date string from YouTube API."""
        if not date_str:
            return None
        try:
            # Format: 2026-04-12T10:30:00Z
            clean = date_str.replace("Z", "+00:00")
            return datetime.fromisoformat(clean).replace(tzinfo=None)
        except Exception:
            return None
