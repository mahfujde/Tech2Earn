"""
Tech2Earn v3.0 — Database Models
All SQLAlchemy models with full relationships and indexes.
"""

import uuid
import json
from datetime import datetime

from flask_login import UserMixin
from extensions import db


# ---------------------------------------------------------------------------
# Helper: generate UUID strings
# ---------------------------------------------------------------------------
def _uuid():
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Post — Aggregated content from all agents
# ---------------------------------------------------------------------------
class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    slug = db.Column(db.String(600), unique=True, nullable=False, index=True)
    summary = db.Column(db.String(500), default="")
    content_url = db.Column(db.String(2000), nullable=False)
    local_image_path = db.Column(db.String(500), default="")
    image_hash = db.Column(db.String(64), default="")
    category = db.Column(
        db.String(50), nullable=False, index=True
    )  # ai, crypto, cyber, entertainment, github, video, deals
    source_name = db.Column(db.String(200), default="")
    source_type = db.Column(
        db.String(50), default="rss"
    )  # reddit, youtube, rss, api, scraped, manual
    score = db.Column(db.Integer, default=0)
    published_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_featured = db.Column(db.Boolean, default=False)
    view_count = db.Column(db.Integer, default=0)
    _tags = db.Column("tags", db.Text, default="[]")
    _faq_data = db.Column("faq_data", db.Text, default="[]")
    _entity_mentions = db.Column("entity_mentions", db.Text, default="[]")

    @property
    def tags(self):
        try:
            return json.loads(self._tags or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @tags.setter
    def tags(self, value):
        self._tags = json.dumps(value if value else [])

    @property
    def faq_data(self):
        try:
            return json.loads(self._faq_data or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @faq_data.setter
    def faq_data(self, value):
        self._faq_data = json.dumps(value if value else [])

    @property
    def entity_mentions(self):
        try:
            return json.loads(self._entity_mentions or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @entity_mentions.setter
    def entity_mentions(self, value):
        self._entity_mentions = json.dumps(value if value else [])

    def __repr__(self):
        return "<Post {}: {}>".format(self.id, self.title[:50])


# ---------------------------------------------------------------------------
# CryptoToken — Live crypto price data
# ---------------------------------------------------------------------------
class CryptoToken(db.Model):
    __tablename__ = "crypto_tokens"

    id = db.Column(db.Integer, primary_key=True)
    coin_id = db.Column(db.String(100), unique=True, nullable=False, index=True)
    symbol = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    current_price = db.Column(db.Float, default=0.0)
    price_change_24h = db.Column(db.Float, default=0.0)
    price_change_percentage_24h = db.Column(db.Float, default=0.0)
    market_cap = db.Column(db.Float, default=0.0)
    volume_24h = db.Column(db.Float, default=0.0)
    image_url = db.Column(db.String(500), default="")
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return "<CryptoToken {}: ${}>".format(self.symbol, self.current_price)


# ---------------------------------------------------------------------------
# AdminUser — Authentication
# ---------------------------------------------------------------------------
class AdminUser(UserMixin, db.Model):
    __tablename__ = "admin_users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    last_login = db.Column(db.DateTime)
    is_active_user = db.Column(db.Boolean, default=True)

    @property
    def is_active(self):
        return self.is_active_user

    def __repr__(self):
        return "<AdminUser {}>".format(self.username)


# ---------------------------------------------------------------------------
# Source — Content source configuration
# ---------------------------------------------------------------------------
class Source(db.Model):
    __tablename__ = "sources"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(2000), nullable=False)
    source_type = db.Column(db.String(50), nullable=False)  # rss, reddit, youtube, api, scrape
    category = db.Column(db.String(50), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    last_fetched = db.Column(db.DateTime)
    error_count = db.Column(db.Integer, default=0)
    last_error = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return "<Source {}: {}>".format(self.name, self.source_type)


# ---------------------------------------------------------------------------
# SiteStats — Dashboard statistics
# ---------------------------------------------------------------------------
class SiteStats(db.Model):
    __tablename__ = "site_stats"

    id = db.Column(db.Integer, primary_key=True)
    total_posts = db.Column(db.Integer, default=0)
    total_sources = db.Column(db.Integer, default=0)
    total_views = db.Column(db.Integer, default=0)
    total_blog_posts = db.Column(db.Integer, default=0)
    total_subscribers = db.Column(db.Integer, default=0)
    emails_sent_total = db.Column(db.Integer, default=0)
    db_size_mb = db.Column(db.Float, default=0.0)
    last_orchestrator_run = db.Column(db.DateTime)
    last_error = db.Column(db.Text, default="")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return "<SiteStats posts={} views={}>".format(self.total_posts, self.total_views)


# ---------------------------------------------------------------------------
# BlogPost — Manual blog content (NEVER auto-pruned)
# ---------------------------------------------------------------------------
class BlogPost(db.Model):
    __tablename__ = "blog_posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    slug = db.Column(db.String(600), unique=True, nullable=False, index=True)
    subtitle = db.Column(db.String(150), default="")
    body_markdown = db.Column(db.Text, nullable=False, default="")
    body_html = db.Column(db.Text, default="")
    excerpt = db.Column(db.String(300), default="")
    cover_image_path = db.Column(db.String(500), default="")
    cover_image_alt = db.Column(db.String(300), default="")
    author_name = db.Column(db.String(200), default="Tech2Earn Team")
    reading_time_minutes = db.Column(db.Integer, default=1)
    category = db.Column(
        db.String(50), default="tech", index=True
    )  # ai, crypto, cyber, tech, entertainment, tutorial, opinion, news
    _tags = db.Column("tags", db.Text, default="[]")
    meta_title = db.Column(db.String(70), default="")
    meta_description = db.Column(db.String(160), default="")
    focus_keyword = db.Column(db.String(100), default="")
    _secondary_keywords = db.Column("secondary_keywords", db.Text, default="[]")
    canonical_url = db.Column(db.String(2000), default="")
    status = db.Column(
        db.String(20), default="draft", index=True
    )  # draft, published, scheduled, deleted
    published_at = db.Column(db.DateTime, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    view_count = db.Column(db.Integer, default=0)
    is_featured = db.Column(db.Boolean, default=False)
    allow_comments = db.Column(db.Boolean, default=False)
    _faq_items = db.Column("faq_items", db.Text, default="[]")
    schema_type = db.Column(
        db.String(50), default="BlogPosting"
    )  # Article, HowTo, NewsArticle, TechArticle, BlogPosting
    llm_summary = db.Column(db.String(500), default="")
    _target_questions = db.Column("target_questions", db.Text, default="[]")

    # Relationships
    media_files = db.relationship("MediaFile", backref="blog_post", lazy="dynamic")

    @property
    def tags(self):
        try:
            return json.loads(self._tags or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @tags.setter
    def tags(self, value):
        self._tags = json.dumps(value if value else [])

    @property
    def secondary_keywords(self):
        try:
            return json.loads(self._secondary_keywords or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @secondary_keywords.setter
    def secondary_keywords(self, value):
        self._secondary_keywords = json.dumps(value if value else [])

    @property
    def faq_items(self):
        try:
            return json.loads(self._faq_items or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @faq_items.setter
    def faq_items(self, value):
        self._faq_items = json.dumps(value if value else [])

    @property
    def target_questions(self):
        try:
            return json.loads(self._target_questions or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @target_questions.setter
    def target_questions(self, value):
        self._target_questions = json.dumps(value if value else [])

    def __repr__(self):
        return "<BlogPost {}: {}>".format(self.id, self.title[:50])


# ---------------------------------------------------------------------------
# EmailSubscriber — Newsletter subscribers
# ---------------------------------------------------------------------------
class EmailSubscriber(db.Model):
    __tablename__ = "email_subscribers"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(320), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), default="")
    confirmed = db.Column(db.Boolean, default=False, index=True)
    confirmation_token = db.Column(db.String(36), unique=True, default=_uuid)
    confirmed_at = db.Column(db.DateTime)
    unsubscribe_token = db.Column(db.String(36), unique=True, default=_uuid)
    subscribed_at = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45), default="")
    source_page = db.Column(db.String(500), default="")
    is_active = db.Column(db.Boolean, default=True, index=True)
    _tags = db.Column("tags", db.Text, default="[]")
    last_emailed_at = db.Column(db.DateTime)

    # Relationships
    queue_items = db.relationship("EmailQueue", backref="subscriber", lazy="dynamic")

    @property
    def tags(self):
        try:
            return json.loads(self._tags or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @tags.setter
    def tags(self, value):
        self._tags = json.dumps(value if value else [])

    def __repr__(self):
        return "<EmailSubscriber {}>".format(self.email)


# ---------------------------------------------------------------------------
# EmailCampaign — Newsletter campaigns
# ---------------------------------------------------------------------------
class EmailCampaign(db.Model):
    __tablename__ = "email_campaigns"

    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(200), nullable=False)
    preview_text = db.Column(db.String(50), default="")
    body_html = db.Column(db.Text, default="")
    body_text = db.Column(db.Text, default="")
    campaign_type = db.Column(
        db.String(50), default="newsletter"
    )  # newsletter, digest, announcement, blog_notification
    status = db.Column(
        db.String(50), default="draft", index=True
    )  # draft, scheduled, sending, sent, failed
    scheduled_at = db.Column(db.DateTime)
    sent_at = db.Column(db.DateTime)
    recipients_count = db.Column(db.Integer, default=0)
    opens_count = db.Column(db.Integer, default=0)
    clicks_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    _target_tags = db.Column("target_tags", db.Text)

    # Relationships
    queue_items = db.relationship("EmailQueue", backref="campaign", lazy="dynamic")

    @property
    def target_tags(self):
        if self._target_tags is None:
            return None
        try:
            return json.loads(self._target_tags)
        except (json.JSONDecodeError, TypeError):
            return None

    @target_tags.setter
    def target_tags(self, value):
        self._target_tags = json.dumps(value) if value is not None else None

    def __repr__(self):
        return "<EmailCampaign {}: {}>".format(self.id, self.subject[:50])


# ---------------------------------------------------------------------------
# EmailQueue — Per-subscriber delivery queue
# ---------------------------------------------------------------------------
class EmailQueue(db.Model):
    __tablename__ = "email_queue"

    id = db.Column(db.Integer, primary_key=True)
    subscriber_id = db.Column(
        db.Integer, db.ForeignKey("email_subscribers.id"), nullable=False
    )
    campaign_id = db.Column(
        db.Integer, db.ForeignKey("email_campaigns.id"), nullable=False
    )
    status = db.Column(
        db.String(20), default="pending", index=True
    )  # pending, sent, failed, bounced
    attempts = db.Column(db.Integer, default=0)
    last_attempt_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def __repr__(self):
        return "<EmailQueue {} sub={} status={}>".format(
            self.id, self.subscriber_id, self.status
        )


# ---------------------------------------------------------------------------
# MediaFile — Uploaded images and documents
# ---------------------------------------------------------------------------
class MediaFile(db.Model):
    __tablename__ = "media_files"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(300), nullable=False)
    original_filename = db.Column(db.String(300), default="")
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(20), default="image")  # image, document
    mime_type = db.Column(db.String(100), default="")
    size_kb = db.Column(db.Float, default=0.0)
    width = db.Column(db.Integer, default=0)
    height = db.Column(db.Integer, default=0)
    alt_text = db.Column(db.String(300), default="")
    uploaded_by = db.Column(db.Integer, db.ForeignKey("admin_users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    blog_post_id = db.Column(
        db.Integer, db.ForeignKey("blog_posts.id"), nullable=True
    )

    def __repr__(self):
        return "<MediaFile {}: {}>".format(self.id, self.filename)


# ---------------------------------------------------------------------------
# ToolItem — Tools directory entries (manual and scraped)
# ---------------------------------------------------------------------------
class ToolItem(db.Model):
    __tablename__ = "tool_items"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    icon = db.Column(db.String(10), default="🔧")  # emoji icon
    tool_type = db.Column(db.String(100), default="")  # e.g. "AI Assistant", "Code Editor"
    description = db.Column(db.String(500), default="")
    url = db.Column(db.String(2000), nullable=False)
    price = db.Column(db.String(50), default="Free")  # "Free", "Free+", "$10/mo"
    category = db.Column(
        db.String(50), nullable=False, index=True
    )  # ai, cyber, dev, crypto, productivity
    _tags = db.Column("tags", db.Text, default="[]")
    is_active = db.Column(db.Boolean, default=True, index=True)
    sort_order = db.Column(db.Integer, default=0)
    source = db.Column(db.String(20), default="manual")  # manual, scraped
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def tags(self):
        try:
            return json.loads(self._tags or "[]")
        except (json.JSONDecodeError, TypeError):
            return []

    @tags.setter
    def tags(self, value):
        self._tags = json.dumps(value if value else [])

    def __repr__(self):
        return "<ToolItem {}: {}>".format(self.id, self.name)


# ---------------------------------------------------------------------------
# SiteSetting — Editable site configuration (key-value store)
# ---------------------------------------------------------------------------
class SiteSetting(db.Model):
    __tablename__ = "site_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, default="")
    setting_type = db.Column(db.String(20), default="text")  # text, url, toggle, json

    @staticmethod
    def get(key, default=""):
        """Get a setting value by key."""
        s = SiteSetting.query.filter_by(key=key).first()
        return s.value if s else default

    @staticmethod
    def set(key, value, setting_type="text"):
        """Set a setting value, creating it if it doesn't exist."""
        s = SiteSetting.query.filter_by(key=key).first()
        if s:
            s.value = value
        else:
            s = SiteSetting(key=key, value=value, setting_type=setting_type)
            db.session.add(s)
        db.session.commit()
        return s

    def __repr__(self):
        return "<SiteSetting {}={}>".format(self.key, self.value[:30])
