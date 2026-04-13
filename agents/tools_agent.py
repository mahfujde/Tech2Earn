"""
Tech2Earn v4.2 — Tools Scraper Agent
Discovers new tools from public directories, GitHub awesome lists,
and curated tool sites. Saves as inactive for admin review.
"""

import re
import json
import logging
from datetime import datetime

from agents.base_agent import BaseAgent

logger = logging.getLogger("tech2earn.agents.tools_scraper")


class ToolsScraperAgent(BaseAgent):
    """Scrape tools from public directories and GitHub awesome lists."""

    NAME = "ToolsScraperAgent"

    # GitHub awesome-list repos (raw README URLs)
    AWESOME_LISTS = [
        # AI Tools
        {
            "url": "https://raw.githubusercontent.com/f/awesome-chatgpt-prompts/main/README.md",
            "category": "ai",
            "source_label": "Awesome ChatGPT",
        },
        {
            "url": "https://raw.githubusercontent.com/ikaijua/Awesome-AITools/main/README.md",
            "category": "ai",
            "source_label": "Awesome AI Tools",
        },
        # Cybersecurity
        {
            "url": "https://raw.githubusercontent.com/enaqx/awesome-pentest/master/README.md",
            "category": "cyber",
            "source_label": "Awesome Pentest",
        },
        {
            "url": "https://raw.githubusercontent.com/sbilly/awesome-security/master/README.md",
            "category": "cyber",
            "source_label": "Awesome Security",
        },
        # Developer Tools
        {
            "url": "https://raw.githubusercontent.com/awesome-selfhosted/awesome-selfhosted/master/README.md",
            "category": "dev",
            "source_label": "Awesome Self-Hosted",
        },
        # Crypto
        {
            "url": "https://raw.githubusercontent.com/OffcierCia/DeFi-Developer-Road-Map/main/README.md",
            "category": "crypto",
            "source_label": "DeFi Developer Roadmap",
        },
        # Productivity
        {
            "url": "https://raw.githubusercontent.com/cjbarber/ToolsOfTheTrade/master/README.md",
            "category": "productivity",
            "source_label": "Tools of the Trade",
        },
    ]

    # AlternativeTo RSS/sitemap categories
    ALTERNATIVETO_CATEGORIES = [
        {"url": "https://alternativeto.net/category/developer-tools/?sort=likes", "category": "dev"},
        {"url": "https://alternativeto.net/category/security-and-privacy/?sort=likes", "category": "cyber"},
        {"url": "https://alternativeto.net/category/productivity/?sort=likes", "category": "productivity"},
    ]

    def run(self):
        """Execute the tools scraper pipeline."""
        from app import create_app
        app = create_app()

        with app.app_context():
            from models import ToolItem
            from extensions import db

            existing_urls = set(
                row[0].lower().rstrip("/")
                for row in db.session.query(ToolItem.url).all()
            )
            existing_names = set(
                row[0].lower()
                for row in db.session.query(ToolItem.name).all()
            )

            new_tools = []

            # --- GitHub Awesome Lists ---
            for source in self.AWESOME_LISTS:
                try:
                    tools = self._parse_awesome_list(source["url"], source["category"])
                    for t in tools:
                        url_key = t["url"].lower().rstrip("/")
                        name_key = t["name"].lower()
                        if url_key not in existing_urls and name_key not in existing_names:
                            new_tools.append(t)
                            existing_urls.add(url_key)
                            existing_names.add(name_key)
                    self.stats["fetched"] += 1
                except Exception as e:
                    self.logger.warning("Failed to parse %s: %s", source["source_label"], e)
                    self.stats["errors"] += 1

                self._smart_delay()

            # --- Save new tools ---
            for t in new_tools[:50]:  # Cap at 50 per run
                try:
                    tool = ToolItem(
                        name=t["name"][:200],
                        icon=t.get("icon", "🔧"),
                        tool_type=t.get("type", "Tool"),
                        description=t.get("desc", "")[:500],
                        url=t["url"],
                        price=t.get("price", "Free"),
                        category=t["category"],
                        tags=t.get("tags", []),
                        is_active=False,  # Admin must review
                        source="scraped",
                    )
                    db.session.add(tool)
                    self.stats["new"] += 1
                except Exception as e:
                    self.logger.warning("Failed to save tool %s: %s", t.get("name"), e)
                    self.stats["errors"] += 1

            if self.stats["new"] > 0:
                db.session.commit()
                self.logger.info("Saved %d new scraped tools for admin review", self.stats["new"])

    def _parse_awesome_list(self, url, category):
        """Parse a GitHub awesome list README for tool entries."""
        import requests

        headers = self.rate_limiter.get_headers(url) if hasattr(self, 'rate_limiter') and self.rate_limiter else {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "text/plain",
        }

        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        content = resp.text

        tools = []
        # Pattern: - [Name](URL) - Description
        # Also matches: - **[Name](URL)** - Description
        pattern = re.compile(
            r'^\s*[-*]\s+\*{0,2}\[([^\]]{2,80})\]\((https?://[^\)]+)\)\*{0,2}\s*[-–—:]\s*(.+)',
            re.MULTILINE
        )

        category_icons = {
            "ai": "🤖", "cyber": "🛡", "dev": "👨‍💻",
            "crypto": "₿", "productivity": "⚡",
        }

        for match in pattern.finditer(content):
            name = match.group(1).strip()
            tool_url = match.group(2).strip()
            desc = match.group(3).strip()

            # Skip non-tool links
            if any(skip in tool_url.lower() for skip in [
                "github.com/topics", "shields.io", "img.shields",
                "#", "wikipedia.org", "twitter.com", "arxiv.org",
            ]):
                continue

            # Skip if name too short or description too short
            if len(name) < 2 or len(desc) < 10:
                continue

            # Clean description
            desc = re.sub(r'\[.*?\]\(.*?\)', '', desc)  # Remove markdown links
            desc = re.sub(r'[`*]', '', desc)  # Remove formatting
            desc = desc.strip()[:500]

            # Generate tags from description
            tags = self._extract_tags(name, desc, category)

            tools.append({
                "name": name,
                "url": tool_url,
                "desc": desc,
                "category": category,
                "icon": category_icons.get(category, "🔧"),
                "type": "Tool",
                "price": "Free" if "open" in desc.lower() or "free" in desc.lower() else "Free+",
                "tags": tags[:3],
            })

        return tools

    def _extract_tags(self, name, desc, category):
        """Extract relevant tags from tool name and description."""
        text = (name + " " + desc).lower()
        tag_keywords = {
            "ai": ["ai", "machine-learning", "deep-learning", "nlp", "chatbot", "llm", "neural", "gpt"],
            "cyber": ["security", "pentest", "vulnerability", "firewall", "encryption", "scanner", "forensics"],
            "dev": ["api", "database", "docker", "kubernetes", "ci/cd", "git", "testing", "framework"],
            "crypto": ["blockchain", "defi", "wallet", "ethereum", "bitcoin", "nft", "smart-contract"],
            "productivity": ["notes", "project", "collaboration", "automation", "workflow", "design"],
        }
        matched = []
        for kw in tag_keywords.get(category, []):
            if kw in text:
                matched.append(kw)
        if not matched:
            matched = [category]
        return matched

    def _smart_delay(self):
        """Rate-limited delay between requests."""
        import time
        import random
        delay = random.uniform(2.0, 4.0)
        time.sleep(delay)
