"""
Tech2Earn v3.0 — GitHub Agent
Scrapes GitHub Trending page for popular repos (no API key).
"""

import re
from datetime import datetime
from agents.base_agent import BaseAgent

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


class GitHubAgent(BaseAgent):
    NAME = "GitHubAgent"
    REQUEST_DELAY = 2.0

    TRENDING_URLS = [
        ("https://github.com/trending?since=daily", "daily"),
        ("https://github.com/trending/python?since=daily", "python"),
        ("https://github.com/trending/javascript?since=daily", "javascript"),
        ("https://github.com/trending/rust?since=daily", "rust"),
    ]

    def run(self):
        if BeautifulSoup is None:
            self.logger.error("beautifulsoup4 not installed — skipping GitHubAgent")
            return

        for url, tag in self.TRENDING_URLS:
            if not self.is_quota_available(url):
                self.logger.warning("GitHub quota exhausted — stopping early")
                break
            try:
                self._scrape_trending(url, tag)
            except Exception as e:
                self.logger.error("GitHub trending (%s) failed: %s", tag, str(e))
                self.stats["errors"] += 1
            self.rate_limit(domain="github.com")

    def _scrape_trending(self, url, lang_tag):
        """Scrape GitHub Trending page."""
        resp = self.human_request(url)
        if not resp:
            self.stats["errors"] += 1
            return

        soup = BeautifulSoup(resp.text, "lxml")
        articles = soup.select("article.Box-row")[:10]
        self.stats["fetched"] += len(articles)

        for article in articles:
            try:
                # Repo name and URL
                h2 = article.select_one("h2 a")
                if not h2:
                    continue

                repo_path = h2.get("href", "").strip()
                if not repo_path:
                    continue

                repo_url = "https://github.com{}".format(repo_path)
                repo_name = repo_path.strip("/")

                # Description
                desc_elem = article.select_one("p")
                description = desc_elem.get_text(strip=True) if desc_elem else ""

                # Stars
                stars = 0
                star_links = article.select("a.Link--muted")
                for sl in star_links:
                    text = sl.get_text(strip=True).replace(",", "")
                    try:
                        stars = int(text)
                        break
                    except ValueError:
                        continue

                # Stars today
                stars_today = 0
                today_span = article.select_one("span.d-inline-block.float-sm-right")
                if today_span:
                    today_text = today_span.get_text(strip=True).replace(",", "")
                    match = re.search(r"(\d+)", today_text)
                    if match:
                        stars_today = int(match.group(1))

                # Language
                lang_span = article.select_one("span[itemprop='programmingLanguage']")
                language = lang_span.get_text(strip=True) if lang_span else ""

                title = "{} — {}".format(repo_name, description[:100]) if description else repo_name
                summary = description
                if language:
                    summary = "[{}] {}".format(language, summary)
                if stars_today:
                    summary += " ({} stars today)".format(stars_today)

                self.save_post(
                    title=title,
                    content_url=repo_url,
                    category="github",
                    source_name="GitHub Trending",
                    source_type="scraped",
                    summary=summary[:500],
                    image_url="https://opengraph.githubassets.com/1/{}".format(repo_name),
                    score=stars,
                    tags=["github", lang_tag, language.lower()] if language else ["github", lang_tag],
                    published_at=datetime.utcnow(),
                )

            except Exception as e:
                self.logger.error("Failed to parse repo: %s", str(e))
                self.stats["errors"] += 1
