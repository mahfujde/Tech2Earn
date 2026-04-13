"""
Tech2Earn v3.0 — Orchestrator
Sequential agent runner with auto-prune, sitemap regeneration,
and llms-full.txt regeneration. Entry point for cron jobs.
"""

import os
import sys
import logging
from datetime import datetime
from logging.handlers import RotatingFileHandler


class Orchestrator:
    """Runs all agents sequentially with full logging and error isolation."""

    def __init__(self):
        self.logger = self._setup_logging()
        self.start_time = None
        self.results = {}

    def _setup_logging(self):
        """Configure rotating file logger."""
        log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
        os.makedirs(log_dir, exist_ok=True)

        logger = logging.getLogger("tech2earn")
        logger.setLevel(logging.INFO)

        # Rotating file handler: 5 MB × 3 backups
        handler = RotatingFileHandler(
            os.path.join(log_dir, "orchestrator.log"),
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(name)s] %(levelname)s: %(message)s"
        ))
        logger.addHandler(handler)

        # Also log to stdout for cron visibility
        stdout_handler = logging.StreamHandler(sys.stdout)
        stdout_handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(name)s] %(levelname)s: %(message)s"
        ))
        logger.addHandler(stdout_handler)

        return logger

    def run(self, agent_names=None):
        """Execute agents in order, then run maintenance tasks.

        Args:
            agent_names: Optional list of agent NAME strings to run (e.g. ['NewsAgent', 'EarnAgent']).
                         If None, all agents are run.
        """
        self.start_time = datetime.utcnow()
        self.logger.info("=" * 60)
        self.logger.info("Orchestrator starting at %s", self.start_time.isoformat())
        if agent_names:
            self.logger.info("Selective run: %s", ", ".join(agent_names))
        self.logger.info("=" * 60)

        # Reset rate limiter session for fresh UA rotation
        try:
            from rate_limiter import get_rate_limiter
            limiter = get_rate_limiter()
            limiter.reset_session()
            self.logger.info("Rate limiter session reset — fresh UA rotation")
        except Exception as e:
            self.logger.warning("Rate limiter reset failed: %s", str(e))

        # Import agents
        from agents.news_agent import NewsAgent
        from agents.reddit_agent import RedditAgent
        from agents.video_agent import VideoAgent
        from agents.github_agent import GitHubAgent
        from agents.crypto_agent import CryptoAgent
        from agents.coupon_agent import CouponAgent
        from agents.social_agent import SocialAgent
        from agents.discovery_agent import DiscoveryAgent
        from agents.earn_agent import EarnAgent
        from agents.tools_agent import ToolsScraperAgent
        from agents.email_agent import EmailAgent
        from agents.youtube_trending_agent import YouTubeTrendingAgent
        from agents.facebook_agent import FacebookAgent
        from agents.linkedin_agent import LinkedInAgent
        from agents.twitter_trending_agent import TwitterTrendingAgent

        agents = [
            NewsAgent(),
            RedditAgent(),
            VideoAgent(),
            GitHubAgent(),
            CryptoAgent(),
            CouponAgent(),
            SocialAgent(),              # Social media viral — Twitter, Instagram, TikTok
            DiscoveryAgent(),           # Upcoming movies, sports, tools, earn online
            EarnAgent(),                # Earn money content — YouTube, blogs, Reddit
            ToolsScraperAgent(),        # Auto-discover tools from public directories
            YouTubeTrendingAgent(),     # YouTube Data API v3 — trending videos
            FacebookAgent(),            # Meta Graph API — tech page posts
            LinkedInAgent(),            # Company blogs & professional content
            TwitterTrendingAgent(),     # Twitter API v2 / RSS Bridge — viral tweets
            EmailAgent(),               # Must be last — uses posts from this run
        ]

        for agent in agents:
            # Skip agents not in the selective list
            if agent_names and agent.NAME not in agent_names:
                self.logger.info("Skipping %s (not selected)", agent.NAME)
                continue

            try:
                stats = agent.execute()
                self.results[agent.NAME] = stats
            except Exception as e:
                self.logger.error("Agent %s crashed: %s", agent.NAME, str(e))
                self.results[agent.NAME] = {"error": str(e)}

        # Maintenance tasks
        self._auto_prune()
        self._update_site_stats()
        self._regenerate_llms_full()
        self._ping_search_engines()

        elapsed = (datetime.utcnow() - self.start_time).total_seconds()
        self.logger.info("=" * 60)
        self.logger.info("Orchestrator completed in %.1fs", elapsed)
        for name, stats in self.results.items():
            self.logger.info("  %s: %s", name, stats)

        # Log rate limiter stats
        try:
            from rate_limiter import get_rate_limiter
            limiter = get_rate_limiter()
            rl_stats = limiter.get_stats()
            if rl_stats:
                self.logger.info("--- Rate Limiter Usage ---")
                for domain, info in sorted(rl_stats.items()):
                    self.logger.info(
                        "  %s: %d/%d requests (%.1f%% used)",
                        domain, info["requests_this_hour"],
                        info["hourly_quota"], info["usage_pct"],
                    )
        except Exception:
            pass

        self.logger.info("=" * 60)

    def _auto_prune(self):
        """Prune old aggregated posts."""
        try:
            from utils import auto_prune_posts
            from flask import current_app
            days = current_app.config.get("POST_RETENTION_DAYS", 14)
            deleted = auto_prune_posts(days)
            self.logger.info("Auto-prune: deleted %d old posts", deleted)
        except Exception as e:
            self.logger.error("Auto-prune failed: %s", str(e))

    def _update_site_stats(self):
        """Update dashboard statistics."""
        try:
            from extensions import db
            from models import Post, BlogPost, EmailSubscriber, SiteStats, EmailQueue
            from utils import get_db_size_mb

            stats = SiteStats.query.first()
            if not stats:
                stats = SiteStats()
                db.session.add(stats)

            stats.total_posts = Post.query.count()
            stats.total_blog_posts = BlogPost.query.filter_by(status="published").count()
            stats.total_subscribers = EmailSubscriber.query.filter_by(
                confirmed=True, is_active=True
            ).count()
            stats.emails_sent_total = EmailQueue.query.filter_by(status="sent").count()
            stats.total_views = db.session.query(
                db.func.coalesce(db.func.sum(Post.view_count), 0)
            ).scalar() or 0
            stats.db_size_mb = get_db_size_mb()
            stats.last_orchestrator_run = datetime.utcnow()
            stats.updated_at = datetime.utcnow()

            db.session.commit()
            self.logger.info("Site stats updated: posts=%d, blog=%d, subscribers=%d",
                           stats.total_posts, stats.total_blog_posts, stats.total_subscribers)

        except Exception as e:
            self.logger.error("Stats update failed: %s", str(e))
            try:
                db.session.rollback()
            except Exception:
                pass

    def _regenerate_llms_full(self):
        """Regenerate llms-full.txt from current content."""
        try:
            from seo import generate_llms_full_txt
            content = generate_llms_full_txt()
            filepath = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "llms-full.txt"
            )
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            self.logger.info("llms-full.txt regenerated (%d chars)", len(content))
        except Exception as e:
            self.logger.error("llms-full.txt generation failed: %s", str(e))

    def _ping_search_engines(self):
        """Ping Google and Bing with updated sitemap."""
        try:
            from flask import current_app
            from seo import ping_search_engines
            site_url = current_app.config.get("SITE_URL", "")
            if site_url and "localhost" not in site_url:
                ping_search_engines(site_url)
        except Exception as e:
            self.logger.error("Search engine ping failed: %s", str(e))


def main():
    """Entry point for cron job execution."""
    # Set up Flask app context
    project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, project_dir)

    from app import create_app
    app = create_app()

    with app.app_context():
        orchestrator = Orchestrator()
        orchestrator.run()


if __name__ == "__main__":
    main()
