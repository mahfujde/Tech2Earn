"""
Tech2Earn v3.0 — Crypto Agent
Fetches top cryptocurrency data from CoinGecko's free API.
No API key required.
"""

from datetime import datetime
from agents.base_agent import BaseAgent


class CryptoAgent(BaseAgent):
    NAME = "CryptoAgent"
    REQUEST_DELAY = 2.0

    COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"

    def run(self):
        """Fetch top 20 crypto tokens and update prices + create news posts."""
        try:
            self._update_prices()
        except Exception as e:
            self.logger.error("Price update failed: %s", str(e))
            self.stats["errors"] += 1

        self.rate_limit()

        try:
            self._fetch_crypto_news()
        except Exception as e:
            self.logger.error("Crypto news fetch failed: %s", str(e))
            self.stats["errors"] += 1

    def _update_prices(self):
        """Fetch and update crypto token prices."""
        from extensions import db
        from models import CryptoToken

        params = {
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": 20,
            "page": 1,
            "sparkline": "false",
        }

        resp = self.human_request(self.COINGECKO_URL, params=params)
        if not resp:
            self.stats["errors"] += 1
            return

        try:
            coins = resp.json()
        except Exception:
            self.logger.error("Invalid JSON from CoinGecko")
            self.stats["errors"] += 1
            return

        self.stats["fetched"] += len(coins)

        for coin in coins:
            try:
                token = CryptoToken.query.filter_by(coin_id=coin["id"]).first()
                if not token:
                    token = CryptoToken(coin_id=coin["id"])
                    db.session.add(token)

                token.symbol = coin.get("symbol", "").upper()
                token.name = coin.get("name", "")
                token.current_price = coin.get("current_price", 0) or 0
                token.price_change_24h = coin.get("price_change_24h", 0) or 0
                token.price_change_percentage_24h = coin.get("price_change_percentage_24h", 0) or 0
                token.market_cap = coin.get("market_cap", 0) or 0
                token.volume_24h = coin.get("total_volume", 0) or 0
                token.image_url = coin.get("image", "")
                token.last_updated = datetime.utcnow()

                self.stats["new"] += 1

            except Exception as e:
                self.logger.error("Failed to update token %s: %s", coin.get("id"), str(e))
                self.stats["errors"] += 1

        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            self.logger.error("DB commit failed: %s", str(e))

    def _fetch_crypto_news(self):
        """Fetch crypto news from RSS feeds as supplementary content."""
        try:
            import feedparser
        except ImportError:
            return

        feeds = [
            ("https://decrypt.co/feed", "Decrypt"),
            ("https://cointelegraph.com/rss", "CoinTelegraph"),
        ]

        for feed_url, source_name in feeds:
            try:
                if not self.is_quota_available(feed_url):
                    continue
                resp = self.human_request(feed_url, timeout=20)
                if not resp:
                    continue

                feed = feedparser.parse(resp.content)
                entries = feed.get("entries", [])[:5]

                for entry in entries:
                    title = entry.get("title", "").strip()
                    link = entry.get("link", "")
                    if not title or not link:
                        continue

                    import re
                    summary = ""
                    if entry.get("summary"):
                        summary = re.sub(r"<[^>]+>", "", entry["summary"])[:500]

                    image_url = ""
                    media = entry.get("media_content", [])
                    if media:
                        image_url = media[0].get("url", "")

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
                        category="crypto",
                        source_name=source_name,
                        source_type="rss",
                        summary=summary,
                        image_url=image_url,
                        score=0,
                        tags=["crypto", "news"],
                        published_at=published_at,
                    )

            except Exception as e:
                self.logger.error("Crypto feed %s failed: %s", feed_url, str(e))
            self.rate_limit(domain=self.rate_limiter.get_domain(feed_url))
