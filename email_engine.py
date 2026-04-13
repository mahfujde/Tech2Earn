"""
Tech2Earn v3.0 — Email Engine
SMTP send, template rendering, queue processing, weekly digest,
confirmation emails, UTM injection, and open tracking.
Zero external dependencies — uses stdlib smtplib + email.
"""

import re
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formatdate, make_msgid
from datetime import datetime, timedelta
from html.parser import HTMLParser

logger = logging.getLogger("tech2earn.email_engine")


class _HTMLStripper(HTMLParser):
    """Strip HTML tags to produce plain text fallback."""

    def __init__(self):
        super().__init__()
        self.text = []

    def handle_data(self, data):
        self.text.append(data)

    def get_text(self):
        return " ".join("".join(self.text).split())


def strip_html(html):
    """Convert HTML to plain text."""
    stripper = _HTMLStripper()
    stripper.feed(html or "")
    return stripper.get_text()


class EmailEngine:
    """
    Handles all email operations: sending, templating, queue processing.
    Uses Python's smtplib — zero external services.
    """

    def __init__(self, app=None):
        self.app = app
        self._smtp_host = ""
        self._smtp_port = 587
        self._smtp_username = ""
        self._smtp_password = ""
        self._from_name = "Tech2Earn"
        self._from_email = ""
        self._site_url = "http://localhost:5000"
        self._batch_size = 20
        self._max_attempts = 3
        self._configured = False

        if app:
            self.init_app(app)

    def init_app(self, app):
        """Load SMTP config from Flask app."""
        self.app = app
        self._smtp_host = app.config.get("SMTP_HOST", "")
        self._smtp_port = app.config.get("SMTP_PORT", 587)
        self._smtp_username = app.config.get("SMTP_USERNAME", "")
        self._smtp_password = app.config.get("SMTP_PASSWORD", "")
        self._from_name = app.config.get("SMTP_FROM_NAME", "Tech2Earn")
        self._from_email = app.config.get("SMTP_FROM_EMAIL", "")
        self._site_url = app.config.get("SITE_URL", "http://localhost:5000")
        self._batch_size = app.config.get("EMAIL_BATCH_SIZE", 20)
        self._max_attempts = app.config.get("EMAIL_RETRY_MAX_ATTEMPTS", 3)
        self._configured = bool(self._smtp_host and self._smtp_username and self._smtp_password)

    def send(self, to_email, to_name, subject, html_body, text_body, unsubscribe_url=""):
        """
        Send a single email via SMTP.
        Returns True on success, False on failure (never raises).
        """
        if not self._configured:
            logger.info("[DEV MODE] Would send email to %s: %s", to_email, subject)
            return True

        try:
            msg = MIMEMultipart("alternative")
            msg["From"] = "{} <{}>".format(self._from_name, self._from_email)
            msg["To"] = "{} <{}>".format(to_name or to_email, to_email)
            msg["Subject"] = subject
            msg["Date"] = formatdate(localtime=True)
            msg["Message-ID"] = make_msgid(domain=self._from_email.split("@")[-1] if "@" in self._from_email else "tech2earn.com")

            # CAN-SPAM: List-Unsubscribe header
            if unsubscribe_url:
                msg["List-Unsubscribe"] = "<{}>".format(unsubscribe_url)
                msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"

            # Attach plain text and HTML parts
            msg.attach(MIMEText(text_body or strip_html(html_body), "plain", "utf-8"))
            msg.attach(MIMEText(html_body, "html", "utf-8"))

            # Connect and send
            if self._smtp_port == 465:
                server = smtplib.SMTP_SSL(self._smtp_host, self._smtp_port, timeout=30)
            else:
                server = smtplib.SMTP(self._smtp_host, self._smtp_port, timeout=30)
                server.ehlo()
                server.starttls()
                server.ehlo()

            server.login(self._smtp_username, self._smtp_password)
            server.sendmail(self._from_email, [to_email], msg.as_string())
            server.quit()

            logger.info("Email sent to %s: %s", to_email, subject)
            return True

        except Exception as e:
            logger.error("Email send failed to %s: %s", to_email, str(e))
            return False

    def render_template(self, template_name, **context):
        """
        Render a Jinja2 email template.
        Returns (html, plain_text) tuple.
        """
        from flask import render_template_string
        from jinja2 import Environment, FileSystemLoader
        import os

        try:
            template_dir = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "templates", "email"
            )
            env = Environment(loader=FileSystemLoader(template_dir))
            template = env.get_template(template_name)
            html = template.render(**context)
            text = strip_html(html)
            return html, text
        except Exception as e:
            logger.error("Template render failed for %s: %s", template_name, str(e))
            return "", ""

    def send_confirmation(self, subscriber):
        """Send double opt-in confirmation email."""
        confirm_url = "{}/subscribe/confirm/{}".format(
            self._site_url.rstrip("/"), subscriber.confirmation_token
        )
        unsubscribe_url = "{}/unsubscribe/{}".format(
            self._site_url.rstrip("/"), subscriber.unsubscribe_token
        )

        html = """
        <!DOCTYPE html>
        <html>
        <body style="font-family: -apple-system, Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; color: #333;">
            <div style="text-align: center; padding: 20px 0; border-bottom: 2px solid #6366f1;">
                <h1 style="color: #6366f1; margin: 0;">Tech2Earn</h1>
            </div>
            <div style="padding: 30px 0;">
                <h2>Confirm Your Subscription</h2>
                <p>Hi{name},</p>
                <p>Thanks for subscribing to Tech2Earn! Please confirm your email address by clicking the button below:</p>
                <div style="text-align: center; padding: 20px 0;">
                    <a href="{confirm_url}" style="background: #6366f1; color: white; padding: 14px 32px; border-radius: 8px; text-decoration: none; font-weight: 600; display: inline-block;">
                        Confirm Subscription
                    </a>
                </div>
                <p style="color: #666; font-size: 14px;">This link expires in 48 hours. If you didn't subscribe, you can safely ignore this email.</p>
            </div>
            <div style="border-top: 1px solid #eee; padding-top: 15px; font-size: 12px; color: #999; text-align: center;">
                <p>Tech2Earn &mdash; AI, Crypto, Cybersecurity &amp; Tech News</p>
                <p><a href="{unsubscribe_url}" style="color: #999;">Unsubscribe</a></p>
            </div>
        </body>
        </html>
        """.format(
            name=" " + subscriber.name if subscriber.name else "",
            confirm_url=confirm_url,
            unsubscribe_url=unsubscribe_url,
        )

        text = (
            "Confirm your Tech2Earn subscription.\n\n"
            "Click this link to confirm: {}\n\n"
            "This link expires in 48 hours.\n\n"
            "Unsubscribe: {}"
        ).format(confirm_url, unsubscribe_url)

        return self.send(
            to_email=subscriber.email,
            to_name=subscriber.name or "",
            subject="Confirm your Tech2Earn subscription",
            html_body=html,
            text_body=text,
            unsubscribe_url=unsubscribe_url,
        )

    def send_test(self, campaign, to_email):
        """Send a test campaign email to a specific address."""
        unsubscribe_url = "{}/unsubscribe/test".format(self._site_url.rstrip("/"))
        return self.send(
            to_email=to_email,
            to_name="Test Recipient",
            subject="[TEST] {}".format(campaign.subject),
            html_body=campaign.body_html,
            text_body=campaign.body_text or strip_html(campaign.body_html),
            unsubscribe_url=unsubscribe_url,
        )

    def process_queue_batch(self, batch_size=None):
        """
        Process pending emails from the queue.
        Returns {"sent": int, "failed": int, "skipped": int}.
        """
        from extensions import db
        from models import EmailQueue, EmailSubscriber, EmailCampaign

        if batch_size is None:
            batch_size = self._batch_size

        stats = {"sent": 0, "failed": 0, "skipped": 0}

        try:
            pending = (
                EmailQueue.query
                .filter_by(status="pending")
                .filter(EmailQueue.attempts < self._max_attempts)
                .order_by(EmailQueue.created_at.asc())
                .limit(batch_size)
                .all()
            )

            for item in pending:
                try:
                    subscriber = EmailSubscriber.query.get(item.subscriber_id)
                    campaign = EmailCampaign.query.get(item.campaign_id)

                    if not subscriber or not subscriber.is_active or not subscriber.confirmed:
                        item.status = "skipped"
                        stats["skipped"] += 1
                        continue

                    if not campaign:
                        item.status = "failed"
                        item.error_message = "Campaign not found"
                        stats["failed"] += 1
                        continue

                    # Personalize email
                    html = campaign.body_html or ""
                    html = html.replace("{name}", subscriber.name or "there")
                    html = html.replace("{email}", subscriber.email)

                    # Add UTM parameters
                    html = self.add_utm_params(html, campaign.id, campaign.campaign_type)

                    unsubscribe_url = "{}/unsubscribe/{}".format(
                        self._site_url.rstrip("/"), subscriber.unsubscribe_token
                    )

                    text = campaign.body_text or strip_html(html)

                    success = self.send(
                        to_email=subscriber.email,
                        to_name=subscriber.name or "",
                        subject=campaign.subject,
                        html_body=html,
                        text_body=text,
                        unsubscribe_url=unsubscribe_url,
                    )

                    item.attempts += 1
                    item.last_attempt_at = datetime.utcnow()

                    if success:
                        item.status = "sent"
                        subscriber.last_emailed_at = datetime.utcnow()
                        stats["sent"] += 1
                    else:
                        if item.attempts >= self._max_attempts:
                            item.status = "failed"
                        item.error_message = "Send failed after attempt {}".format(item.attempts)
                        stats["failed"] += 1

                except Exception as e:
                    item.attempts += 1
                    item.last_attempt_at = datetime.utcnow()
                    item.error_message = str(e)[:500]
                    if item.attempts >= self._max_attempts:
                        item.status = "failed"
                    stats["failed"] += 1
                    logger.error("Queue item %d failed: %s", item.id, str(e))

            db.session.commit()

        except Exception as e:
            logger.error("Queue processing error: %s", str(e))
            try:
                db.session.rollback()
            except Exception:
                pass

        logger.info(
            "Email queue processed: sent=%d, failed=%d, skipped=%d",
            stats["sent"], stats["failed"], stats["skipped"],
        )
        return stats

    def create_weekly_digest(self):
        """
        Build a weekly digest from last 7 days of top posts.
        Returns EmailCampaign object or None if no content.
        """
        from extensions import db
        from models import Post, BlogPost, EmailCampaign, EmailQueue, EmailSubscriber

        week_ago = datetime.utcnow() - timedelta(days=7)

        ai_posts = Post.query.filter(
            Post.category == "ai", Post.published_at >= week_ago
        ).order_by(Post.score.desc()).limit(3).all()

        crypto_posts = Post.query.filter(
            Post.category == "crypto", Post.published_at >= week_ago
        ).order_by(Post.score.desc()).limit(3).all()

        cyber_posts = Post.query.filter(
            Post.category == "cyber", Post.published_at >= week_ago
        ).order_by(Post.score.desc()).limit(2).all()

        github_posts = Post.query.filter(
            Post.category == "github", Post.published_at >= week_ago
        ).order_by(Post.score.desc()).limit(2).all()

        blog_posts = BlogPost.query.filter(
            BlogPost.status == "published",
            BlogPost.published_at >= week_ago,
        ).order_by(BlogPost.published_at.desc()).limit(3).all()

        # Require at least some content
        total = len(ai_posts) + len(crypto_posts) + len(cyber_posts) + len(github_posts) + len(blog_posts)
        if total == 0:
            logger.info("No content for weekly digest")
            return None

        site_url = self._site_url.rstrip("/")

        # Build HTML
        sections = []

        if ai_posts:
            items = "".join([
                '<tr><td style="padding:8px 0;border-bottom:1px solid #f0f0f0;">'
                '<a href="{}/post/{}" style="color:#6366f1;text-decoration:none;font-weight:600;">{}</a>'
                '<br><span style="color:#888;font-size:13px;">{}</span></td></tr>'.format(
                    site_url, p.slug, p.title, p.source_name
                ) for p in ai_posts
            ])
            sections.append(
                '<h2 style="color:#6366f1;border-bottom:2px solid #6366f1;padding-bottom:8px;">This Week in AI</h2>'
                '<table width="100%" cellpadding="0" cellspacing="0">{}</table>'.format(items)
            )

        if crypto_posts:
            items = "".join([
                '<tr><td style="padding:8px 0;border-bottom:1px solid #f0f0f0;">'
                '<a href="{}/post/{}" style="color:#f59e0b;text-decoration:none;font-weight:600;">{}</a>'
                '<br><span style="color:#888;font-size:13px;">{}</span></td></tr>'.format(
                    site_url, p.slug, p.title, p.source_name
                ) for p in crypto_posts
            ])
            sections.append(
                '<h2 style="color:#f59e0b;border-bottom:2px solid #f59e0b;padding-bottom:8px;">Crypto Update</h2>'
                '<table width="100%" cellpadding="0" cellspacing="0">{}</table>'.format(items)
            )

        if cyber_posts:
            items = "".join([
                '<tr><td style="padding:8px 0;border-bottom:1px solid #f0f0f0;">'
                '<a href="{}/post/{}" style="color:#ef4444;text-decoration:none;font-weight:600;">{}</a>'
                '<br><span style="color:#888;font-size:13px;">{}</span></td></tr>'.format(
                    site_url, p.slug, p.title, p.source_name
                ) for p in cyber_posts
            ])
            sections.append(
                '<h2 style="color:#ef4444;border-bottom:2px solid #ef4444;padding-bottom:8px;">Security Alerts</h2>'
                '<table width="100%" cellpadding="0" cellspacing="0">{}</table>'.format(items)
            )

        if github_posts:
            items = "".join([
                '<tr><td style="padding:8px 0;border-bottom:1px solid #f0f0f0;">'
                '<a href="{}/post/{}" style="color:#10b981;text-decoration:none;font-weight:600;">{}</a>'
                '<br><span style="color:#888;font-size:13px;">{}</span></td></tr>'.format(
                    site_url, p.slug, p.title, p.source_name
                ) for p in github_posts
            ])
            sections.append(
                '<h2 style="color:#10b981;border-bottom:2px solid #10b981;padding-bottom:8px;">Trending on GitHub</h2>'
                '<table width="100%" cellpadding="0" cellspacing="0">{}</table>'.format(items)
            )

        if blog_posts:
            items = "".join([
                '<tr><td style="padding:8px 0;border-bottom:1px solid #f0f0f0;">'
                '<a href="{}/blog/{}" style="color:#8b5cf6;text-decoration:none;font-weight:600;">{}</a>'
                '<br><span style="color:#888;font-size:13px;">{}</span></td></tr>'.format(
                    site_url, p.slug, p.title, p.excerpt[:100] if p.excerpt else ""
                ) for p in blog_posts
            ])
            sections.append(
                '<h2 style="color:#8b5cf6;border-bottom:2px solid #8b5cf6;padding-bottom:8px;">From the Blog</h2>'
                '<table width="100%" cellpadding="0" cellspacing="0">{}</table>'.format(items)
            )

        body_content = "".join(sections)

        html = """
        <!DOCTYPE html>
        <html>
        <body style="font-family:-apple-system,Arial,sans-serif;max-width:600px;margin:0 auto;padding:0;color:#333;background:#f9fafb;">
            <div style="background:#6366f1;padding:30px 20px;text-align:center;">
                <h1 style="color:white;margin:0;font-size:24px;">Tech2Earn Weekly Digest</h1>
                <p style="color:rgba(255,255,255,0.8);margin:8px 0 0;">Your week in tech, AI, crypto &amp; security</p>
            </div>
            <div style="background:white;padding:30px 20px;">
                <p>Hi {{name}},</p>
                <p>Here's what happened this week in tech:</p>
                {body}
            </div>
            <div style="background:#f3f4f6;padding:20px;text-align:center;font-size:12px;color:#888;">
                <p>Tech2Earn &mdash; AI, Crypto, Cybersecurity &amp; Tech News</p>
                <p><a href="{{unsubscribe_url}}" style="color:#888;">Unsubscribe</a> | <a href="{site_url}" style="color:#888;">Visit Tech2Earn</a></p>
            </div>
        </body>
        </html>
        """.format(body=body_content, site_url=site_url)

        # Create campaign
        campaign = EmailCampaign(
            subject="Tech2Earn Weekly Digest — {}".format(
                datetime.utcnow().strftime("%b %d, %Y")
            ),
            preview_text="This week in AI, Crypto & Cybersecurity",
            body_html=html,
            body_text=strip_html(html),
            campaign_type="digest",
            status="sending",
            sent_at=datetime.utcnow(),
        )
        db.session.add(campaign)
        db.session.flush()

        # Enqueue for all active confirmed subscribers
        subscribers = EmailSubscriber.query.filter_by(
            confirmed=True, is_active=True
        ).all()

        for sub in subscribers:
            queue_item = EmailQueue(
                subscriber_id=sub.id,
                campaign_id=campaign.id,
                status="pending",
            )
            db.session.add(queue_item)

        campaign.recipients_count = len(subscribers)
        db.session.commit()

        logger.info("Weekly digest queued for %d subscribers", len(subscribers))
        return campaign

    def add_utm_params(self, html, campaign_id, campaign_type="newsletter"):
        """
        Find all <a href="..."> tags in HTML and append UTM parameters.
        Preserves existing query strings.
        """
        if not html:
            return html

        def _add_utm(match):
            url = match.group(1)
            # Only add to internal links or all links
            if "?" in url:
                sep = "&"
            else:
                sep = "?"
            utm = "{}utm_source=email&utm_medium={}&utm_campaign={}".format(
                sep, campaign_type, campaign_id
            )
            return 'href="{}{}"'.format(url, utm)

        # Match href attributes
        pattern = r'href="(https?://[^"]*)"'
        return re.sub(pattern, _add_utm, html)

    def track_open_pixel(self, campaign_id, subscriber_id, token):
        """
        Returns URL for 1x1 tracking pixel.
        Route: /email/open/{campaign_id}/{subscriber_id}/{token}
        """
        return "{}/email/open/{}/{}/{}".format(
            self._site_url.rstrip("/"), campaign_id, subscriber_id, token
        )
