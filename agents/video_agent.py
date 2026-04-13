"""
Tech2Earn v3.0 — Video Agent
Fetches trending tech videos from YouTube via RSS feeds (no API key).
"""

from datetime import datetime
from agents.base_agent import BaseAgent

try:
    import feedparser
except ImportError:
    feedparser = None


class VideoAgent(BaseAgent):
    NAME = "VideoAgent"
    REQUEST_DELAY = 1.5

    # YouTube channel RSS feeds (channel ID based)
    CHANNELS = {
        "UCBcRF18a7Qf58cCRy5xuWwQ": ("ai", "MKBHD"),
        "UCXuqSBlHAE6Xw-yeJA0Tunw": ("entertainment", "Linus Tech Tips"),
        "UCsBjURrPoezykLs9EqgamOA": ("entertainment", "Fireship"),
        "UC0RhatS1pyxInC00YKjjBqQ": ("ai", "Google DeepMind"),
        "UC_x5XG1OV2P6uZZ5FSM9Ttw": ("entertainment", "Google Developers"),
        "UCVHFbqXqoYvEWM1Ddxl0QDg": ("ai", "Two Minute Papers"),
        "UCnUYZLuoy1rq1aVMwx4aTzw": ("entertainment", "Google Chrome"),
        "UCclkPrurwUP4jiez_znqJzg": ("crypto", "Coin Bureau"),
    }

    def run(self):
        if feedparser is None:
            self.logger.error("feedparser not installed — skipping VideoAgent")
            return

        for channel_id, (category, source_name) in self.CHANNELS.items():
            if not self.is_quota_available("https://www.youtube.com"):
                self.logger.warning("YouTube quota exhausted — stopping early")
                break
            try:
                self._fetch_channel(channel_id, category, source_name)
            except Exception as e:
                self.logger.error("Channel %s failed: %s", channel_id, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain="www.youtube.com")

    def _fetch_channel(self, channel_id, category, source_name):
        """Fetch latest videos from a YouTube channel via RSS."""
        feed_url = "https://www.youtube.com/feeds/videos.xml?channel_id={}".format(channel_id)

        resp = self.human_request(feed_url, timeout=20)
        if not resp:
            self.stats["errors"] += 1
            return

        feed = feedparser.parse(resp.content)
        entries = feed.get("entries", [])[:5]
        self.stats["fetched"] += len(entries)

        for entry in entries:
            title = entry.get("title", "").strip()
            if not title:
                continue

            link = entry.get("link", "")
            if not link:
                continue

            # YouTube thumbnail
            video_id = ""
            if "watch?v=" in link:
                video_id = link.split("watch?v=")[-1].split("&")[0]
            elif "youtu.be/" in link:
                video_id = link.split("youtu.be/")[-1].split("?")[0]

            image_url = ""
            if video_id:
                image_url = "https://img.youtube.com/vi/{}/maxresdefault.jpg".format(video_id)

            summary = ""
            if entry.get("summary"):
                import re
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
                category="video" if category != "crypto" else category,
                source_name=source_name,
                source_type="youtube",
                summary=summary,
                image_url=image_url,
                score=0,
                tags=["video", category, source_name.lower().replace(" ", "-")],
                published_at=published_at,
            )
