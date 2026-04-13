"""
Tech2Earn v3.0 — Email Agent
Processes email queue: sends confirmations, processes pending emails,
generates weekly digest. Called by orchestrator as the last step.
"""

from datetime import datetime, timedelta
from agents.base_agent import BaseAgent


class EmailAgent(BaseAgent):
    NAME = "EmailAgent"

    def run(self):
        """Main run: confirmations → pending queue → weekly digest check."""
        self._send_confirmations()
        self._process_pending_queue()
        self._check_weekly_digest()

    def run_queue_only(self):
        """Lightweight run for frequent cron (every 30 min) — queue only."""
        self.execute_queue_only()

    def execute_queue_only(self):
        """Process only the pending queue (for 30-min cron)."""
        try:
            self._process_pending_queue()
        except Exception as e:
            self.logger.error("Queue-only run failed: %s", str(e))

    def _send_confirmations(self):
        """Send confirmation emails to recent unconfirmed subscribers."""
        from extensions import db
        from models import EmailSubscriber
        from email_engine import EmailEngine

        try:
            engine = EmailEngine()
            try:
                from flask import current_app
                engine.init_app(current_app)
            except RuntimeError:
                pass

            cutoff = datetime.utcnow() - timedelta(hours=48)
            recent_cutoff = datetime.utcnow() - timedelta(hours=24)

            unconfirmed = EmailSubscriber.query.filter(
                EmailSubscriber.confirmed == False,
                EmailSubscriber.subscribed_at > cutoff,
                EmailSubscriber.is_active == True,
            ).all()

            for sub in unconfirmed:
                # Skip if already emailed in last 24h
                if sub.last_emailed_at and sub.last_emailed_at > recent_cutoff:
                    self.stats["skipped"] += 1
                    continue

                success = engine.send_confirmation(sub)
                if success:
                    sub.last_emailed_at = datetime.utcnow()
                    self.stats["new"] += 1
                else:
                    self.stats["errors"] += 1

            db.session.commit()
            self.logger.info("Confirmation emails: sent=%d", self.stats["new"])

        except Exception as e:
            self.logger.error("Confirmation send error: %s", str(e))
            try:
                db.session.rollback()
            except Exception:
                pass

    def _process_pending_queue(self):
        """Process pending emails from the queue."""
        from email_engine import EmailEngine

        try:
            engine = EmailEngine()
            try:
                from flask import current_app
                engine.init_app(current_app)
            except RuntimeError:
                pass

            result = engine.process_queue_batch()
            self.stats["fetched"] += result.get("sent", 0) + result.get("failed", 0)

        except Exception as e:
            self.logger.error("Queue processing error: %s", str(e))

    def _check_weekly_digest(self):
        """Check if it's time to send the weekly digest (Sunday 08:00 UTC)."""
        from models import EmailCampaign
        from email_engine import EmailEngine

        now = datetime.utcnow()

        # Only on Sundays between 06:00 and 10:00 UTC (flexible window for cron timing)
        if now.weekday() != 6:  # 6 = Sunday
            return

        if not (6 <= now.hour <= 10):
            return

        # Check if a digest was already sent this week
        week_ago = now - timedelta(days=7)
        existing = EmailCampaign.query.filter(
            EmailCampaign.campaign_type == "digest",
            EmailCampaign.created_at > week_ago,
        ).first()

        if existing:
            self.logger.info("Weekly digest already sent this week")
            return

        try:
            engine = EmailEngine()
            try:
                from flask import current_app
                engine.init_app(current_app)
            except RuntimeError:
                pass

            campaign = engine.create_weekly_digest()
            if campaign:
                self.logger.info("Weekly digest queued: campaign_id=%d", campaign.id)
            else:
                self.logger.info("No content for weekly digest")

        except Exception as e:
            self.logger.error("Weekly digest creation failed: %s", str(e))
