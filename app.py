"""
Tech2Earn v3.0 — Main Flask Application
All routes: public, blog, email, entity, topic, admin, SEO.
"""

import os
import re
import json
import csv
import io
import uuid
import logging
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    jsonify, abort, Response, send_from_directory, make_response,
)
from flask_login import (
    login_user, logout_user, login_required, current_user,
)
import bcrypt

from extensions import db, login_manager, cache, migrate
from config import get_config

logger = logging.getLogger("tech2earn.app")


# ============================================================================
# Application Factory
# ============================================================================

def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    config = get_config()
    app.config.from_object(config)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    cache.init_app(app)
    migrate.init_app(app, db)

    # Import models so they're known to SQLAlchemy
    from models import (
        Post, CryptoToken, AdminUser, Source, SiteStats,
        BlogPost, EmailSubscriber, EmailCampaign, EmailQueue, MediaFile,
        ToolItem, SiteSetting,
    )

    # Initialize email engine
    from email_engine import EmailEngine
    app.email_engine = EmailEngine(app)

    # User loader for Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        return AdminUser.query.get(int(user_id))

    # Create tables and seed admin
    with app.app_context():
        db.create_all()
        _seed_admin(app)

    # Register all routes
    _register_public_routes(app)
    _register_blog_routes(app)
    _register_email_routes(app)
    _register_entity_routes(app)
    _register_seo_routes(app)
    _register_admin_routes(app)

    # Register template context processors
    @app.context_processor
    def inject_globals():
        return {
            "site_name": app.config.get("SITE_NAME", "Tech2Earn"),
            "site_url": app.config.get("SITE_URL", ""),
            "site_description": app.config.get("SITE_DESCRIPTION", ""),
            "twitter_handle": app.config.get("TWITTER_HANDLE", ""),
            "ga_id": app.config.get("GA_MEASUREMENT_ID", ""),
            "current_year": datetime.utcnow().year,
            "now": datetime.utcnow(),
        }

    # Register template filters
    @app.template_filter("timeago")
    def timeago_filter(dt):
        from utils import time_ago
        return time_ago(dt)

    @app.template_filter("formatdate")
    def formatdate_filter(dt, fmt="%b %d, %Y"):
        from utils import format_datetime
        return format_datetime(dt, fmt)

    @app.template_filter("tojson_safe")
    def tojson_safe_filter(obj):
        return json.dumps(obj, default=str)

    return app


def _seed_admin(app):
    """Create the default admin user if none exists."""
    from models import AdminUser

    if AdminUser.query.count() == 0:
        username = app.config.get("ADMIN_USERNAME", "admin")
        password = app.config.get("ADMIN_PASSWORD", "changeme123")
        email = app.config.get("ADMIN_EMAIL", "admin@tech2earn.com")

        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
        admin = AdminUser(
            username=username,
            email=email,
            password_hash=hashed.decode("utf-8"),
        )
        db.session.add(admin)
        db.session.commit()
        logger.info("Default admin user created: %s", username)


# ============================================================================
# PUBLIC ROUTES
# ============================================================================

def _register_public_routes(app):

    @app.route("/")
    @cache.cached(timeout=300)
    def index():
        from models import Post, CryptoToken
        from seo import get_page_seo, jsonld_website
        from sqlalchemy import or_

        featured = Post.query.filter_by(is_featured=True).order_by(
            Post.published_at.desc()
        ).first()

        latest = Post.query.order_by(Post.published_at.desc()).limit(20).all()

        # Category highlights
        categories = {}
        for cat in ["news", "ai", "crypto", "cyber", "entertainment", "github", "video", "deals", "social", "earn"]:
            categories[cat] = Post.query.filter_by(category=cat).order_by(
                Post.published_at.desc()
            ).limit(5).all()

        tokens = CryptoToken.query.order_by(CryptoToken.market_cap.desc()).limit(10).all()

        # Trending carousel — earn, social/viral, video content sorted by recency + engagement
        trending = Post.query.filter(
            or_(
                Post.category == "earn",
                Post.category == "social",
                Post.category == "video",
                Post.category == "entertainment",
            )
        ).order_by(
            Post.score.desc(),
            Post.published_at.desc(),
        ).limit(12).all()

        seo = get_page_seo("home")
        jsonld = jsonld_website()

        return render_template(
            "index.html",
            featured=featured,
            latest=latest,
            categories=categories,
            tokens=tokens,
            trending=trending,
            seo=seo,
            jsonld=jsonld,
        )

    @app.route("/post/<slug>")
    def view_post(slug):
        from models import Post
        from seo import get_page_seo, jsonld_breadcrumb, jsonld_faq

        post = Post.query.filter_by(slug=slug).first_or_404()

        # Increment view count
        post.view_count = (post.view_count or 0) + 1
        db.session.commit()

        # Related posts
        related = Post.query.filter(
            Post.category == post.category,
            Post.id != post.id,
        ).order_by(Post.published_at.desc()).limit(3).all()

        seo = get_page_seo("post", post)
        breadcrumb = jsonld_breadcrumb([
            ("Home", "/"),
            (post.category.title(), "/category/{}".format(post.category)),
            (post.title, "/post/{}".format(post.slug)),
        ])

        faq_ld = jsonld_faq(post.faq_data) if post.faq_data else None

        return render_template(
            "post.html",
            post=post,
            related=related,
            seo=seo,
            breadcrumb=breadcrumb,
            faq_ld=faq_ld,
        )

    @app.route("/category/<name>")
    def category(name):
        from models import Post
        from seo import get_page_seo, jsonld_collection, jsonld_breadcrumb

        page = request.args.get("page", 1, type=int)
        per_page = 20

        query = Post.query.filter_by(category=name).order_by(Post.published_at.desc())
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        posts = pagination.items

        valid_cats = {"ai", "crypto", "cyber", "entertainment", "github", "video", "deals", "social", "earn"}
        if not posts and page == 1 and name not in valid_cats:
            abort(404)

        seo = get_page_seo("category", name)
        collection_ld = jsonld_collection(
            "{} News".format(name.title()), posts, "/category/{}".format(name)
        )
        breadcrumb = jsonld_breadcrumb([
            ("Home", "/"),
            (name.title(), "/category/{}".format(name)),
        ])

        # Quick answer
        cat_descriptions = {
            "ai": "Artificial Intelligence news covers the latest developments in machine learning, large language models, neural networks, and AI applications across industries.",
            "crypto": "Cryptocurrency news includes real-time market data, Bitcoin and Ethereum price analysis, DeFi updates, and blockchain technology developments.",
            "cyber": "Cybersecurity news covers vulnerability disclosures, threat intelligence, data breaches, security tools, and digital safety best practices.",
            "entertainment": "Entertainment news covers sports scores & schedules, upcoming movies & TV series, celebrity gossip, gaming, streaming platforms, and tech culture — including free and paid watch options.",
            "github": "GitHub Trending showcases the most popular open-source repositories, developer tools, and programming projects gaining traction today.",
            "video": "Tech video content features the latest reviews, tutorials, analysis, and commentary from top technology YouTubers and creators.",
            "deals": "Tech deals aggregates the best discounts on gadgets, software, hardware, and technology products from across the web.",
            "social": "Social Media Viral covers trending tech content from Twitter/X, Instagram, and TikTok — including AI debates, crypto updates, and viral tech moments.",
            "earn": "Earn Money with Tech covers proven ways to make money online — side hustles, freelancing, passive income, crypto earning, content creation, and remote work opportunities.",
        }
        quick_answer = cat_descriptions.get(name, "")

        return render_template(
            "category.html",
            category=name,
            posts=posts,
            pagination=pagination,
            seo=seo,
            collection_ld=collection_ld,
            breadcrumb=breadcrumb,
            quick_answer=quick_answer,
        )

    @app.route("/tools")
    @cache.cached(timeout=300)
    def tools_page():
        from seo import get_page_seo, jsonld_breadcrumb
        from models import ToolItem

        # Seed hardcoded tools into DB on first access
        if ToolItem.query.count() == 0:
            _seed_default_tools()

        # Group active tools by category
        category_meta = {
            "ai": {"name": "AI Tools", "icon": "🤖"},
            "cyber": {"name": "Cybersecurity Tools", "icon": "🛡"},
            "dev": {"name": "Developer Tools", "icon": "👨‍💻"},
            "crypto": {"name": "Crypto Tools", "icon": "₿"},
            "productivity": {"name": "Productivity Tools", "icon": "⚡"},
        }
        tool_categories = []
        for cat_id, meta in category_meta.items():
            items = ToolItem.query.filter_by(category=cat_id, is_active=True)\
                .order_by(ToolItem.sort_order, ToolItem.name).all()
            if items:
                tool_categories.append({
                    "id": cat_id,
                    "name": meta["name"],
                    "icon": meta["icon"],
                    "tools": [{"name": t.name, "icon": t.icon, "type": t.tool_type,
                               "desc": t.description, "url": t.url, "price": t.price,
                               "tags": t.tags} for t in items],
                })

        seo = get_page_seo("tools")
        breadcrumb = jsonld_breadcrumb([
            ("Home", "/"),
            ("Tools", "/tools"),
        ])

        return render_template(
            "tools.html",
            tool_categories=tool_categories,
            seo=seo,
            breadcrumb=breadcrumb,
        )

    def _seed_default_tools():
        """Seed the tools directory with default curated tools."""
        from models import ToolItem
        defaults = [
            # AI Tools
            ("ChatGPT", "💬", "AI Assistant", "OpenAI's conversational AI for writing, coding, research, and creative tasks.", "https://chat.openai.com", "Free+", "ai", ["chatbot", "writing", "coding"]),
            ("Claude", "🧠", "AI Assistant", "Anthropic's AI assistant for thoughtful, safe, and accurate conversations.", "https://claude.ai", "Free+", "ai", ["chatbot", "writing", "analysis"]),
            ("Gemini", "✨", "AI Assistant", "Google's multimodal AI for search, analysis, coding, and creative work.", "https://gemini.google.com", "Free+", "ai", ["chatbot", "search", "multimodal"]),
            ("Midjourney", "🎨", "Image Generator", "Create stunning AI-generated artwork and images from text prompts.", "https://midjourney.com", "$10/mo", "ai", ["images", "art", "design"]),
            ("Stable Diffusion", "🖼️", "Image Generator", "Open-source AI image generation you can run locally on your own hardware.", "https://stability.ai", "Free", "ai", ["images", "open-source", "local"]),
            ("GitHub Copilot", "🤝", "Code Assistant", "AI pair programmer that suggests code completions in your IDE.", "https://github.com/features/copilot", "$10/mo", "ai", ["coding", "IDE", "autocomplete"]),
            ("Perplexity", "🔍", "AI Search", "AI-powered search engine with sourced answers and real-time information.", "https://perplexity.ai", "Free+", "ai", ["search", "research", "citations"]),
            ("Ollama", "🦙", "Local AI", "Run large language models locally on your machine — private and free.", "https://ollama.com", "Free", "ai", ["local", "LLM", "privacy"]),
            ("Runway ML", "🎬", "Video AI", "AI-powered video editing, generation, and creative tools for filmmakers.", "https://runway.ml", "Free+", "ai", ["video", "editing", "generation"]),
            ("ElevenLabs", "🎤", "Voice AI", "Realistic AI voice generation and text-to-speech technology.", "https://elevenlabs.io", "Free+", "ai", ["voice", "TTS", "audio"]),
            ("Cursor", "⚡", "AI IDE", "An AI-native code editor with built-in copilot for faster development.", "https://cursor.com", "Free+", "ai", ["IDE", "coding", "AI"]),
            ("Hugging Face", "🤗", "ML Platform", "Open platform for sharing ML models, datasets, and building AI apps.", "https://huggingface.co", "Free+", "ai", ["models", "datasets", "open-source"]),
            # Cybersecurity Tools
            ("Wireshark", "🦈", "Network Analyzer", "World's most popular network protocol analyzer for packet inspection.", "https://wireshark.org", "Free", "cyber", ["network", "packets", "analysis"]),
            ("Burp Suite", "🕷️", "Web Security", "Industry-standard web application security testing toolkit.", "https://portswigger.net/burp", "Free+", "cyber", ["web", "pentest", "proxy"]),
            ("Nmap", "📡", "Port Scanner", "Network discovery and security auditing utility used worldwide.", "https://nmap.org", "Free", "cyber", ["scanning", "network", "audit"]),
            ("Metasploit", "💀", "Pen Testing", "Advanced penetration testing framework for security professionals.", "https://metasploit.com", "Free+", "cyber", ["exploits", "pentest", "framework"]),
            ("OWASP ZAP", "⚡", "Web Scanner", "Free web app security scanner by OWASP for finding vulnerabilities.", "https://zaproxy.org", "Free", "cyber", ["web", "scanner", "OWASP"]),
            ("Kali Linux", "🐉", "Security OS", "Debian-based Linux distribution designed for penetration testing.", "https://kali.org", "Free", "cyber", ["OS", "pentest", "tools"]),
            ("CyberChef", "🧑‍🍳", "Data Tool", "A Swiss Army knife for encoding, decoding, hashing, and data analysis.", "https://gchq.github.io/CyberChef", "Free", "cyber", ["encoding", "crypto", "analysis"]),
            ("Shodan", "🌐", "IoT Search", "Search engine for internet-connected devices and exposed services.", "https://shodan.io", "Free+", "cyber", ["IoT", "search", "recon"]),
            ("VirusTotal", "🦠", "Malware Scanner", "Analyze suspicious files, URLs, and IPs with 70+ antivirus engines.", "https://virustotal.com", "Free", "cyber", ["malware", "scanning", "analysis"]),
            ("Have I Been Pwned", "🔓", "Breach Check", "Check if your email or phone has appeared in a data breach.", "https://haveibeenpwned.com", "Free", "cyber", ["breach", "passwords", "security"]),
            # Developer Tools
            ("VS Code", "💜", "Code Editor", "Microsoft's free code editor with extensions for every language.", "https://code.visualstudio.com", "Free", "dev", ["editor", "IDE", "extensions"]),
            ("GitHub", "🐙", "Code Hosting", "World's largest platform for version control and code collaboration.", "https://github.com", "Free+", "dev", ["git", "repos", "collaboration"]),
            ("Docker", "🐳", "Containers", "Build, share, and run applications in isolated containers.", "https://docker.com", "Free+", "dev", ["containers", "DevOps", "deploy"]),
            ("Postman", "📮", "API Testing", "Platform for building, testing, and documenting APIs easily.", "https://postman.com", "Free+", "dev", ["API", "testing", "docs"]),
            ("Vercel", "▲", "Deployment", "Deploy web apps with zero configuration — optimized for Next.js.", "https://vercel.com", "Free+", "dev", ["hosting", "deploy", "serverless"]),
            ("Supabase", "⚡", "Backend", "Open source Firebase alternative with Postgres, Auth, and Realtime.", "https://supabase.com", "Free+", "dev", ["database", "auth", "backend"]),
            ("Railway", "🚂", "Deployment", "Deploy apps, databases, and services from your GitHub repo instantly.", "https://railway.app", "Free+", "dev", ["hosting", "deploy", "PaaS"]),
            ("Terraform", "🏗️", "Infrastructure", "Infrastructure as code to provision cloud resources safely.", "https://terraform.io", "Free+", "dev", ["IaC", "cloud", "DevOps"]),
            ("Insomnia", "🌙", "API Client", "Beautiful API client for REST, GraphQL, and gRPC requests.", "https://insomnia.rest", "Free+", "dev", ["API", "REST", "GraphQL"]),
            ("Warp", "⚡", "Terminal", "Modern terminal with AI-powered command suggestions and sharing.", "https://warp.dev", "Free", "dev", ["terminal", "AI", "shell"]),
            # Crypto Tools
            ("MetaMask", "🦊", "Wallet", "Browser extension wallet for Ethereum and EVM-compatible blockchains.", "https://metamask.io", "Free", "crypto", ["wallet", "Ethereum", "DeFi"]),
            ("Phantom", "👻", "Wallet", "Multi-chain crypto wallet for Solana, Ethereum, Bitcoin, and Polygon.", "https://phantom.app", "Free", "crypto", ["wallet", "Solana", "multi-chain"]),
            ("Ledger", "🔐", "Hardware Wallet", "Industry-leading hardware wallet for secure crypto cold storage.", "https://ledger.com", "$79+", "crypto", ["hardware", "cold-storage", "security"]),
            ("Etherscan", "🔍", "Block Explorer", "Ethereum blockchain explorer for transactions, tokens, and contracts.", "https://etherscan.io", "Free", "crypto", ["explorer", "Ethereum", "analytics"]),
            ("CoinGecko", "🦎", "Price Tracker", "Comprehensive crypto price tracker with charts, market cap rankings.", "https://coingecko.com", "Free", "crypto", ["prices", "charts", "market-data"]),
            ("DeFi Llama", "🦙", "DeFi Analytics", "Open and transparent DeFi TVL and analytics aggregator.", "https://defillama.com", "Free", "crypto", ["DeFi", "TVL", "analytics"]),
            ("Uniswap", "🦄", "DEX", "Leading decentralized exchange for swapping ERC-20 tokens.", "https://app.uniswap.org", "Free", "crypto", ["DEX", "swap", "DeFi"]),
            ("Dune Analytics", "📊", "Analytics", "Community-driven blockchain analytics with SQL-based dashboards.", "https://dune.com", "Free+", "crypto", ["analytics", "SQL", "dashboards"]),
            # Productivity Tools
            ("Notion", "📝", "Workspace", "All-in-one workspace for notes, docs, wikis, and project management.", "https://notion.so", "Free+", "productivity", ["notes", "docs", "wiki"]),
            ("Obsidian", "💎", "Note Taking", "Private knowledge base with local Markdown files and graph view.", "https://obsidian.md", "Free", "productivity", ["notes", "markdown", "local"]),
            ("Figma", "🎨", "Design", "Collaborative interface design tool for teams building digital products.", "https://figma.com", "Free+", "productivity", ["design", "UI/UX", "prototype"]),
            ("Canva", "🖍️", "Design", "Easy-to-use design tool for social media, presentations, and marketing.", "https://canva.com", "Free+", "productivity", ["design", "social", "templates"]),
            ("Linear", "📐", "Project Mgmt", "Streamlined issue tracking and project management for software teams.", "https://linear.app", "Free+", "productivity", ["issues", "projects", "agile"]),
            ("Loom", "📹", "Screen Record", "Record quick video messages and screen shares for async communication.", "https://loom.com", "Free+", "productivity", ["video", "recording", "async"]),
            ("Raycast", "🚀", "Launcher", "Blazingly fast macOS launcher with extensions and workflow automation.", "https://raycast.com", "Free+", "productivity", ["launcher", "macOS", "productivity"]),
            ("Slack", "💬", "Communication", "Business messaging platform with channels, threads, and integrations.", "https://slack.com", "Free+", "productivity", ["chat", "teams", "integrations"]),
            ("1Password", "🔑", "Password Mgmt", "Secure password manager with sharing, 2FA, and breach monitoring.", "https://1password.com", "$3/mo", "productivity", ["passwords", "security", "2FA"]),
            ("Excalidraw", "✏️", "Whiteboard", "Virtual whiteboard for sketching diagrams with a hand-drawn feel.", "https://excalidraw.com", "Free", "productivity", ["diagrams", "whiteboard", "drawing"]),
        ]
        for i, (name, icon, ttype, desc, url, price, cat, tags) in enumerate(defaults):
            tool = ToolItem(
                name=name, icon=icon, tool_type=ttype, description=desc,
                url=url, price=price, category=cat, tags=tags,
                sort_order=i, source="manual", is_active=True,
            )
            db.session.add(tool)
        db.session.commit()
        logger.info("Seeded %d default tools", len(defaults))

    @app.route("/search")
    def search():
        from models import Post, BlogPost
        from seo import get_page_seo

        q = request.args.get("q", "").strip()
        seo = get_page_seo("search")

        results = []
        blog_results = []
        if q and len(q) >= 2:
            search_term = "%{}%".format(q)
            results = Post.query.filter(
                db.or_(
                    Post.title.ilike(search_term),
                    Post.summary.ilike(search_term),
                )
            ).order_by(Post.published_at.desc()).limit(30).all()

            blog_results = BlogPost.query.filter(
                BlogPost.status == "published",
                db.or_(
                    BlogPost.title.ilike(search_term),
                    BlogPost.excerpt.ilike(search_term),
                    BlogPost.body_markdown.ilike(search_term),
                ),
            ).order_by(BlogPost.published_at.desc()).limit(10).all()

        return render_template(
            "search.html",
            query=q,
            results=results,
            blog_results=blog_results,
            seo=seo,
        )

    @app.route("/feed.xml")
    @cache.cached(timeout=1800)
    def rss_feed():
        from models import Post
        site_url = app.config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

        posts = Post.query.order_by(Post.published_at.desc()).limit(30).all()

        xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
        xml += '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">\n'
        xml += "<channel>\n"
        xml += "  <title>{}</title>\n".format(app.config.get("SITE_NAME", "Tech2Earn"))
        xml += "  <link>{}</link>\n".format(site_url)
        xml += "  <description>{}</description>\n".format(app.config.get("SITE_DESCRIPTION", ""))
        xml += '  <atom:link href="{}/feed.xml" rel="self" type="application/rss+xml"/>\n'.format(site_url)
        xml += "  <language>en-us</language>\n"
        xml += "  <lastBuildDate>{}</lastBuildDate>\n".format(
            datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S +0000")
        )

        for post in posts:
            xml += "  <item>\n"
            xml += "    <title><![CDATA[{}]]></title>\n".format(post.title)
            xml += "    <link>{}/post/{}</link>\n".format(site_url, post.slug)
            xml += "    <guid isPermaLink=\"true\">{}/post/{}</guid>\n".format(site_url, post.slug)
            xml += "    <description><![CDATA[{}]]></description>\n".format(post.summary or "")
            xml += "    <category>{}</category>\n".format(post.category)
            if post.published_at:
                xml += "    <pubDate>{}</pubDate>\n".format(
                    post.published_at.strftime("%a, %d %b %Y %H:%M:%S +0000")
                )
            xml += "  </item>\n"

        xml += "</channel>\n</rss>"
        return Response(xml, mimetype="application/xml")


# ============================================================================
# BLOG ROUTES
# ============================================================================

def _register_blog_routes(app):

    @app.route("/blog")
    @cache.cached(timeout=300, query_string=True)
    def blog_index():
        from models import BlogPost
        from seo import get_page_seo

        page = request.args.get("page", 1, type=int)
        category = request.args.get("category", "")

        query = BlogPost.query.filter_by(status="published")
        if category:
            query = query.filter_by(category=category)

        query = query.order_by(BlogPost.published_at.desc())
        pagination = query.paginate(page=page, per_page=10, error_out=False)
        posts = pagination.items

        featured = BlogPost.query.filter_by(
            status="published", is_featured=True
        ).order_by(BlogPost.published_at.desc()).first()

        # Popular posts
        popular = BlogPost.query.filter_by(status="published").order_by(
            BlogPost.view_count.desc()
        ).limit(5).all()

        # Tag cloud
        all_tags = {}
        all_posts = BlogPost.query.filter_by(status="published").all()
        for p in all_posts:
            for t in (p.tags or []):
                all_tags[t] = all_tags.get(t, 0) + 1

        seo = get_page_seo("blog_list")

        # If HTMX request, return partial
        if request.headers.get("HX-Request"):
            return render_template(
                "blog/_post_grid.html",
                posts=posts,
                pagination=pagination,
            )

        return render_template(
            "blog/index.html",
            posts=posts,
            pagination=pagination,
            featured=featured,
            popular=popular,
            tag_cloud=all_tags,
            current_category=category,
            seo=seo,
        )

    @app.route("/blog/<slug>")
    def blog_post(slug):
        from models import BlogPost
        from seo import get_page_seo, jsonld_article, jsonld_faq, jsonld_breadcrumb
        from blog_utils import extract_toc, apply_semantic_links

        post = BlogPost.query.filter_by(slug=slug, status="published").first_or_404()

        # Increment view count
        post.view_count = (post.view_count or 0) + 1
        db.session.commit()

        # TOC
        toc = extract_toc(post.body_html or "")

        # Semantic auto-linking
        body_html = apply_semantic_links(post.body_html or "")

        # Related posts
        related = BlogPost.query.filter(
            BlogPost.status == "published",
            BlogPost.category == post.category,
            BlogPost.id != post.id,
        ).order_by(BlogPost.published_at.desc()).limit(3).all()

        seo = get_page_seo("blog_post", post)
        article_ld = jsonld_article(post)
        faq_ld = jsonld_faq(post.faq_items) if post.faq_items else None
        breadcrumb = jsonld_breadcrumb([
            ("Home", "/"),
            ("Blog", "/blog"),
            (post.category.title(), "/blog?category={}".format(post.category)),
            (post.title, "/blog/{}".format(post.slug)),
        ])

        return render_template(
            "blog/post.html",
            post=post,
            body_html=body_html,
            toc=toc,
            related=related,
            seo=seo,
            article_ld=article_ld,
            faq_ld=faq_ld,
            breadcrumb=breadcrumb,
        )

    @app.route("/blog/tag/<tag>")
    def blog_tag(tag):
        from models import BlogPost
        from seo import get_page_seo

        page = request.args.get("page", 1, type=int)
        posts = BlogPost.query.filter(
            BlogPost.status == "published",
            BlogPost._tags.contains('"' + tag + '"'),
        ).order_by(BlogPost.published_at.desc()).paginate(
            page=page, per_page=10, error_out=False
        )

        seo = get_page_seo("blog_tag", tag)

        return render_template(
            "blog/tag.html",
            tag=tag,
            posts=posts.items,
            pagination=posts,
            seo=seo,
        )

    @app.route("/blog/feed.xml")
    @cache.cached(timeout=1800)
    def blog_feed():
        from models import BlogPost
        site_url = app.config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

        posts = BlogPost.query.filter_by(status="published").order_by(
            BlogPost.published_at.desc()
        ).limit(20).all()

        xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
        xml += '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">\n'
        xml += "<channel>\n"
        xml += "  <title>{} Blog</title>\n".format(app.config.get("SITE_NAME", "Tech2Earn"))
        xml += "  <link>{}/blog</link>\n".format(site_url)
        xml += "  <description>In-depth tech articles and analysis</description>\n"
        xml += '  <atom:link href="{}/blog/feed.xml" rel="self" type="application/rss+xml"/>\n'.format(site_url)
        xml += "  <language>en-us</language>\n"

        for post in posts:
            xml += "  <item>\n"
            xml += "    <title><![CDATA[{}]]></title>\n".format(post.title)
            xml += "    <link>{}/blog/{}</link>\n".format(site_url, post.slug)
            xml += "    <guid isPermaLink=\"true\">{}/blog/{}</guid>\n".format(site_url, post.slug)
            xml += "    <description><![CDATA[{}]]></description>\n".format(post.excerpt or "")
            if post.body_html:
                xml += "    <content:encoded><![CDATA[{}]]></content:encoded>\n".format(post.body_html)
            xml += "    <category>{}</category>\n".format(post.category)
            if post.published_at:
                xml += "    <pubDate>{}</pubDate>\n".format(
                    post.published_at.strftime("%a, %d %b %Y %H:%M:%S +0000")
                )
            xml += "  </item>\n"

        xml += "</channel>\n</rss>"
        return Response(xml, mimetype="application/xml")


# ============================================================================
# EMAIL SUBSCRIPTION ROUTES
# ============================================================================

def _register_email_routes(app):

    @app.route("/subscribe", methods=["POST"])
    def subscribe():
        from models import EmailSubscriber

        email = request.form.get("email", "").strip().lower()
        name = request.form.get("name", "").strip()
        source_page = request.form.get("source_page", "")
        honeypot = request.form.get("website", "")  # Spam trap

        # Honeypot check — if filled, silently discard
        if honeypot:
            return jsonify({"success": True, "message": "Check your inbox to confirm your subscription."})

        # Validate email
        if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            return jsonify({"success": False, "message": "Please enter a valid email address."}), 400

        # IP spam check — max 5 subscriptions per IP per 24h
        ip = request.remote_addr or ""
        if ip:
            cutoff = datetime.utcnow() - timedelta(hours=24)
            ip_count = EmailSubscriber.query.filter(
                EmailSubscriber.ip_address == ip,
                EmailSubscriber.subscribed_at > cutoff,
            ).count()
            if ip_count >= 5:
                return jsonify({"success": True, "message": "Check your inbox to confirm your subscription."})

        # Check if already subscribed (never reveal this)
        existing = EmailSubscriber.query.filter_by(email=email).first()
        if existing:
            return jsonify({"success": True, "message": "Check your inbox to confirm your subscription."})

        # Create subscriber
        double_opt_in = app.config.get("DOUBLE_OPT_IN", True)
        subscriber = EmailSubscriber(
            email=email,
            name=name,
            confirmed=not double_opt_in,
            ip_address=ip,
            source_page=source_page or request.referrer or "",
            is_active=True,
        )
        db.session.add(subscriber)
        db.session.commit()

        if double_opt_in:
            # Send confirmation email
            try:
                app.email_engine.send_confirmation(subscriber)
                subscriber.last_emailed_at = datetime.utcnow()
                db.session.commit()
            except Exception as e:
                logger.error("Confirmation email failed: %s", str(e))

        return jsonify({"success": True, "message": "Check your inbox to confirm your subscription."})

    @app.route("/subscribe/confirm/<token>")
    def confirm_subscription(token):
        from models import EmailSubscriber

        subscriber = EmailSubscriber.query.filter_by(confirmation_token=token).first()

        if not subscriber:
            return render_template("email/subscribe_confirm.html", success=False, expired=True)

        # Check 48h expiry
        if subscriber.subscribed_at and (datetime.utcnow() - subscriber.subscribed_at).total_seconds() > 48 * 3600:
            return render_template("email/subscribe_confirm.html", success=False, expired=True)

        if not subscriber.confirmed:
            subscriber.confirmed = True
            subscriber.confirmed_at = datetime.utcnow()
            db.session.commit()

        return render_template("email/subscribe_confirm.html", success=True, expired=False)

    @app.route("/unsubscribe/<token>")
    def unsubscribe(token):
        from models import EmailSubscriber

        subscriber = EmailSubscriber.query.filter_by(unsubscribe_token=token).first()
        if subscriber:
            subscriber.is_active = False
            db.session.commit()

        return render_template("email/unsubscribe.html", success=True)

    @app.route("/subscribe/status")
    @cache.cached(timeout=600)
    def subscribe_status():
        from models import EmailSubscriber
        count = EmailSubscriber.query.filter_by(confirmed=True, is_active=True).count()
        return '<span class="subscriber-count">Join {:,} subscribers</span>'.format(count)

    @app.route("/email/open/<int:campaign_id>/<int:subscriber_id>/<token>")
    def email_open_pixel(campaign_id, subscriber_id, token):
        """1x1 tracking pixel for email opens."""
        from models import EmailCampaign
        try:
            campaign = EmailCampaign.query.get(campaign_id)
            if campaign:
                campaign.opens_count = (campaign.opens_count or 0) + 1
                db.session.commit()
        except Exception:
            pass

        # Return 1x1 transparent GIF
        pixel = b"\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00\x21\xf9\x04\x00\x00\x00\x00\x00\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02\x44\x01\x00\x3b"
        return Response(pixel, mimetype="image/gif")


# ============================================================================
# ENTITY & TOPIC ROUTES
# ============================================================================

def _register_entity_routes(app):

    @app.route("/entity/<slug>")
    @cache.cached(timeout=600)
    def entity_page(slug):
        from models import Post, BlogPost
        from seo import get_page_seo, jsonld_entity, jsonld_breadcrumb

        entities = app.config.get("KNOWN_ENTITIES", {})
        entity = entities.get(slug)
        if not entity:
            abort(404)

        name = entity.get("name", slug.title())

        # Find posts mentioning this entity
        search_term = "%{}%".format(name)
        posts = Post.query.filter(
            db.or_(
                Post.title.ilike(search_term),
                Post.summary.ilike(search_term),
                Post._entity_mentions.contains('"' + name + '"'),
            )
        ).order_by(Post.published_at.desc()).limit(20).all()

        blog_posts = BlogPost.query.filter(
            BlogPost.status == "published",
            db.or_(
                BlogPost.title.ilike(search_term),
                BlogPost.body_markdown.ilike(search_term),
            ),
        ).order_by(BlogPost.published_at.desc()).limit(10).all()

        # Related entities
        related_entities = []
        for k, v in entities.items():
            if k != slug:
                related_entities.append({"slug": k, "name": v.get("name", k)})
        related_entities = related_entities[:8]

        seo = get_page_seo("entity", entity)
        entity_ld = jsonld_entity(entity)
        breadcrumb = jsonld_breadcrumb([
            ("Home", "/"),
            ("Entities", "/"),
            (name, "/entity/{}".format(slug)),
        ])

        return render_template(
            "category.html",
            category=slug,
            category_title=name,
            category_description=entity.get("description", ""),
            posts=posts,
            blog_posts=blog_posts,
            related_entities=related_entities,
            seo=seo,
            entity_ld=entity_ld,
            breadcrumb=breadcrumb,
            is_entity=True,
            quick_answer=entity.get("description", ""),
            pagination=None,
        )

    @app.route("/topic/<slug>")
    @cache.cached(timeout=3600)
    def topic_page(slug):
        from models import Post, BlogPost
        from seo import get_page_seo, jsonld_breadcrumb

        topics = app.config.get("TOPIC_HUBS", {})
        topic = topics.get(slug)
        if not topic:
            abort(404)

        cat = topic.get("category", "")
        posts = Post.query.filter_by(category=cat).order_by(
            Post.published_at.desc()
        ).limit(20).all()

        blog_posts = BlogPost.query.filter(
            BlogPost.status == "published",
            BlogPost.category == cat,
        ).order_by(BlogPost.published_at.desc()).limit(10).all()

        topic_with_slug = dict(topic)
        topic_with_slug["slug"] = slug

        seo = get_page_seo("topic", topic_with_slug)
        breadcrumb = jsonld_breadcrumb([
            ("Home", "/"),
            ("Topics", "/"),
            (topic.get("title", slug), "/topic/{}".format(slug)),
        ])

        return render_template(
            "category.html",
            category=cat,
            category_title=topic.get("title", slug),
            category_description=topic.get("meta_description", ""),
            posts=posts,
            blog_posts=blog_posts,
            seo=seo,
            breadcrumb=breadcrumb,
            is_topic=True,
            quick_answer=topic.get("meta_description", ""),
            pagination=None,
        )


# ============================================================================
# SEO ROUTES
# ============================================================================

def _register_seo_routes(app):

    @app.route("/robots.txt")
    @cache.cached(timeout=86400)
    def robots_txt():
        from seo import generate_robots_txt
        return Response(generate_robots_txt(), mimetype="text/plain")

    @app.route("/sitemap_index.xml")
    @cache.cached(timeout=3600)
    def sitemap_index():
        from seo import generate_sitemap_index
        return Response(generate_sitemap_index(), mimetype="application/xml")

    @app.route("/sitemap_posts.xml")
    @cache.cached(timeout=3600)
    def sitemap_posts():
        from seo import generate_sitemap_posts
        return Response(generate_sitemap_posts(), mimetype="application/xml")

    @app.route("/sitemap_blog.xml")
    @cache.cached(timeout=3600)
    def sitemap_blog():
        from seo import generate_sitemap_blog
        return Response(generate_sitemap_blog(), mimetype="application/xml")

    @app.route("/sitemap_categories.xml")
    @cache.cached(timeout=3600)
    def sitemap_categories():
        from seo import generate_sitemap_categories
        return Response(generate_sitemap_categories(), mimetype="application/xml")

    @app.route("/sitemap_static.xml")
    @cache.cached(timeout=3600)
    def sitemap_static():
        from seo import generate_sitemap_static
        return Response(generate_sitemap_static(), mimetype="application/xml")

    @app.route("/llms.txt")
    @cache.cached(timeout=86400)
    def llms_txt():
        from seo import generate_llms_txt
        return Response(generate_llms_txt(), mimetype="text/plain")

    @app.route("/llms-full.txt")
    @cache.cached(timeout=3600)
    def llms_full_txt():
        filepath = os.path.join(app.root_path, "llms-full.txt")
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                return Response(f.read(), mimetype="text/plain")
        # Generate on-the-fly if file doesn't exist yet
        from seo import generate_llms_full_txt
        return Response(generate_llms_full_txt(), mimetype="text/plain")


# ============================================================================
# ADMIN ROUTES
# ============================================================================

def _register_admin_routes(app):

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if current_user.is_authenticated:
            return redirect(url_for("admin_dashboard"))

        if request.method == "POST":
            from models import AdminUser
            username = request.form.get("username", "")
            password = request.form.get("password", "")

            user = AdminUser.query.filter_by(username=username).first()
            if user and bcrypt.checkpw(password.encode("utf-8"), user.password_hash.encode("utf-8")):
                user.last_login = datetime.utcnow()
                db.session.commit()
                login_user(user, remember=True)
                return redirect(request.args.get("next") or url_for("admin_dashboard"))

            flash("Invalid credentials", "danger")

        return render_template("admin/login.html")

    @app.route("/admin/logout")
    @login_required
    def admin_logout():
        logout_user()
        return redirect(url_for("admin_login"))

    @app.route("/admin")
    @app.route("/admin/dashboard")
    @login_required
    def admin_dashboard():
        from models import Post, BlogPost, EmailSubscriber, SiteStats, Source, ToolItem

        stats = SiteStats.query.first()
        if not stats:
            stats = SiteStats()

        # Live total — not from stale SiteStats
        total_posts = Post.query.count()

        recent_blogs = BlogPost.query.order_by(BlogPost.created_at.desc()).limit(5).all()
        source_count = Source.query.count()
        sub_count = EmailSubscriber.query.filter_by(confirmed=True, is_active=True).count()

        # Category breakdown — includes ALL categories (news + ai separated)
        categories = {}
        for cat in ["news", "ai", "crypto", "cyber", "entertainment", "github", "video", "deals", "social", "earn"]:
            categories[cat] = Post.query.filter_by(category=cat).count()

        # Top viewed posts
        top_viewed = Post.query.filter(
            Post.view_count > 0
        ).order_by(Post.view_count.desc()).limit(5).all()

        # Today's stats
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        posts_today = Post.query.filter(Post.published_at >= today).count()

        # Filtered posts by agent/category tab
        agent_filter = request.args.get("agent", "all")
        if agent_filter and agent_filter != "all":
            filtered_posts = Post.query.filter_by(category=agent_filter)\
                .order_by(Post.published_at.desc()).limit(50).all()
        else:
            filtered_posts = Post.query.order_by(Post.published_at.desc()).limit(50).all()

        # Tool counts by category
        tool_counts = {}
        for cat in ["ai", "cyber", "dev", "crypto", "productivity"]:
            tool_counts[cat] = ToolItem.query.filter_by(category=cat, is_active=True).count()

        return render_template(
            "admin/dashboard.html",
            stats=stats,
            total_posts=total_posts,
            recent_blogs=recent_blogs,
            source_count=source_count,
            sub_count=sub_count,
            categories=categories,
            top_viewed=top_viewed,
            posts_today=posts_today,
            filtered_posts=filtered_posts,
            tool_counts=tool_counts,
        )

    @app.route("/admin/posts")
    @login_required
    def admin_posts():
        from models import Post
        page = request.args.get("page", 1, type=int)
        category = request.args.get("category", "")
        search_q = request.args.get("q", "").strip()

        query = Post.query
        if category:
            query = query.filter_by(category=category)
        if search_q:
            query = query.filter(Post.title.ilike("%{}%".format(search_q)))

        pagination = query.order_by(Post.published_at.desc()).paginate(
            page=page, per_page=30, error_out=False
        )

        return render_template(
            "admin/posts.html",
            posts=pagination.items,
            pagination=pagination,
            current_category=category,
            search_q=search_q,
        )

    @app.route("/admin/posts/edit/<int:post_id>", methods=["GET", "POST"])
    @login_required
    def admin_edit_post(post_id):
        from models import Post
        post = Post.query.get_or_404(post_id)

        if request.method == "POST":
            post.title = request.form.get("title", post.title).strip()
            post.summary = request.form.get("summary", post.summary)[:500]
            post.category = request.form.get("category", post.category)
            post.source_name = request.form.get("source_name", post.source_name)
            post.is_featured = request.form.get("is_featured") == "on"

            tags_str = request.form.get("tags", "")
            post.tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else post.tags

            db.session.commit()
            flash("Post updated", "success")
            return redirect(url_for("admin_posts"))

        return render_template("admin/post_edit.html", post=post)

    @app.route("/admin/posts/create", methods=["GET", "POST"])
    @login_required
    def admin_create_post():
        from models import Post
        from utils import generate_slug, make_unique_slug

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            if not title:
                flash("Title is required", "danger")
                return redirect(url_for("admin_create_post"))

            slug = generate_slug(title)
            slug = make_unique_slug(slug, Post)

            post = Post(
                title=title,
                slug=slug,
                summary=request.form.get("summary", "")[:500],
                content_url=request.form.get("content_url", "#"),
                category=request.form.get("category", "entertainment"),
                source_name=request.form.get("source_name", "Manual"),
                source_type="manual",
                is_featured=request.form.get("is_featured") == "on",
                published_at=datetime.utcnow(),
            )

            tags_str = request.form.get("tags", "")
            post.tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []

            db.session.add(post)
            db.session.commit()
            flash("Post created", "success")
            return redirect(url_for("admin_posts"))

        return render_template("admin/post_edit.html", post=None)

    @app.route("/admin/posts/bulk", methods=["POST"])
    @login_required
    def admin_bulk_posts():
        from models import Post
        action = request.form.get("action", "")
        post_ids = request.form.getlist("post_ids[]")

        if not post_ids:
            flash("No posts selected", "danger")
            return redirect(url_for("admin_posts"))

        posts = Post.query.filter(Post.id.in_([int(i) for i in post_ids])).all()

        if action == "delete":
            for p in posts:
                db.session.delete(p)
            db.session.commit()
            flash("{} posts deleted".format(len(posts)), "success")
        elif action == "feature":
            for p in posts:
                p.is_featured = True
            db.session.commit()
            flash("{} posts featured".format(len(posts)), "success")
        elif action == "unfeature":
            for p in posts:
                p.is_featured = False
            db.session.commit()
            flash("{} posts unfeatured".format(len(posts)), "success")
        elif action.startswith("category:"):
            new_cat = action.split(":", 1)[1]
            for p in posts:
                p.category = new_cat
            db.session.commit()
            flash("{} posts moved to {}".format(len(posts), new_cat), "success")

        return redirect(url_for("admin_posts"))

    @app.route("/admin/run-agents", methods=["POST"])
    @login_required
    def admin_run_agents():
        import threading
        from agents.orchestrator import Orchestrator

        # Get selected agents from form
        selected = request.form.getlist("agents[]")
        agent_names = selected if selected and "all" not in selected else None
        label = ", ".join(selected) if agent_names else "All agents"

        def _run():
            with app.app_context():
                orch = Orchestrator()
                orch.run(agent_names=agent_names)

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        flash("{} started in background. Check logs for progress.".format(label), "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/posts/feature/<int:post_id>", methods=["POST"])
    @login_required
    def admin_feature_post(post_id):
        from models import Post
        post = Post.query.get_or_404(post_id)
        post.is_featured = not post.is_featured
        db.session.commit()
        flash("Post {} featured".format("" if post.is_featured else "un"), "success")
        return redirect(url_for("admin_posts"))

    @app.route("/admin/posts/delete/<int:post_id>", methods=["POST"])
    @login_required
    def admin_delete_post(post_id):
        from models import Post
        post = Post.query.get_or_404(post_id)
        db.session.delete(post)
        db.session.commit()
        flash("Post deleted", "success")
        return redirect(url_for("admin_posts"))

    @app.route("/admin/sources")
    @login_required
    def admin_sources():
        from models import Source
        sources = Source.query.order_by(Source.name).all()
        return render_template("admin/sources.html", sources=sources)

    @app.route("/admin/sources/add", methods=["POST"])
    @login_required
    def admin_add_source():
        from models import Source
        source = Source(
            name=request.form.get("name", ""),
            url=request.form.get("url", ""),
            source_type=request.form.get("source_type", "rss"),
            category=request.form.get("category", "ai"),
            is_active=True,
        )
        db.session.add(source)
        db.session.commit()
        flash("Source added", "success")
        return redirect(url_for("admin_sources"))

    @app.route("/admin/sources/delete/<int:source_id>", methods=["POST"])
    @login_required
    def admin_delete_source(source_id):
        from models import Source
        source = Source.query.get_or_404(source_id)
        db.session.delete(source)
        db.session.commit()
        flash("Source deleted", "success")
        return redirect(url_for("admin_sources"))

    # ======================================================================
    # Admin — Tools CRUD
    # ======================================================================

    @app.route("/admin/tools")
    @login_required
    def admin_tools():
        from models import ToolItem
        query = ToolItem.query
        cat = request.args.get("category")
        if cat:
            query = query.filter_by(category=cat)
        source_filter = request.args.get("source")
        if source_filter:
            query = query.filter_by(source=source_filter)
        active_filter = request.args.get("active")
        if active_filter == "0":
            query = query.filter_by(is_active=False)
        tools = query.order_by(ToolItem.category, ToolItem.sort_order, ToolItem.name).all()
        return render_template("admin/tools.html", tools=tools)

    @app.route("/admin/tools/create", methods=["GET", "POST"])
    @login_required
    def admin_create_tool():
        from models import ToolItem
        if request.method == "POST":
            tags_str = request.form.get("tags", "")
            tags = [t.strip() for t in tags_str.split(",") if t.strip()]
            tool = ToolItem(
                name=request.form.get("name", ""),
                icon=request.form.get("icon", "🔧"),
                tool_type=request.form.get("tool_type", ""),
                description=request.form.get("description", ""),
                url=request.form.get("url", ""),
                price=request.form.get("price", "Free"),
                category=request.form.get("category", "ai"),
                tags=tags,
                sort_order=int(request.form.get("sort_order", 0)),
                is_active="is_active" in request.form,
                source="manual",
            )
            db.session.add(tool)
            db.session.commit()
            cache.delete("view//tools")
            flash("Tool created: {}".format(tool.name), "success")
            return redirect(url_for("admin_tools"))
        return render_template("admin/tool_edit.html", tool=None)

    @app.route("/admin/tools/edit/<int:tool_id>", methods=["GET", "POST"])
    @login_required
    def admin_edit_tool(tool_id):
        from models import ToolItem
        tool = ToolItem.query.get_or_404(tool_id)
        if request.method == "POST":
            tool.name = request.form.get("name", tool.name)
            tool.icon = request.form.get("icon", tool.icon)
            tool.tool_type = request.form.get("tool_type", "")
            tool.description = request.form.get("description", "")
            tool.url = request.form.get("url", tool.url)
            tool.price = request.form.get("price", "Free")
            tool.category = request.form.get("category", tool.category)
            tags_str = request.form.get("tags", "")
            tool.tags = [t.strip() for t in tags_str.split(",") if t.strip()]
            tool.sort_order = int(request.form.get("sort_order", 0))
            tool.is_active = "is_active" in request.form
            db.session.commit()
            cache.delete("view//tools")
            flash("Tool updated: {}".format(tool.name), "success")
            return redirect(url_for("admin_tools"))
        return render_template("admin/tool_edit.html", tool=tool)

    @app.route("/admin/tools/delete/<int:tool_id>", methods=["POST"])
    @login_required
    def admin_delete_tool(tool_id):
        from models import ToolItem
        tool = ToolItem.query.get_or_404(tool_id)
        db.session.delete(tool)
        db.session.commit()
        cache.delete("view//tools")
        flash("Tool deleted", "success")
        return redirect(url_for("admin_tools"))

    @app.route("/admin/tools/bulk", methods=["POST"])
    @login_required
    def admin_bulk_tools():
        from models import ToolItem
        action = request.form.get("action", "")
        tool_ids = request.form.getlist("tool_ids", type=int)
        if not tool_ids or not action:
            flash("No tools selected or no action chosen", "danger")
            return redirect(url_for("admin_tools"))
        tools = ToolItem.query.filter(ToolItem.id.in_(tool_ids)).all()
        if action == "delete":
            for t in tools:
                db.session.delete(t)
            db.session.commit()
            flash("{} tools deleted".format(len(tools)), "success")
        elif action == "activate":
            for t in tools:
                t.is_active = True
            db.session.commit()
            flash("{} tools activated".format(len(tools)), "success")
        elif action == "deactivate":
            for t in tools:
                t.is_active = False
            db.session.commit()
            flash("{} tools deactivated".format(len(tools)), "success")
        cache.delete("view//tools")
        return redirect(url_for("admin_tools"))

    # ======================================================================
    # Admin — Site Settings
    # ======================================================================

    @app.route("/admin/settings", methods=["GET", "POST"])
    @login_required
    def admin_settings():
        from models import SiteSetting
        if request.method == "POST":
            section = request.form.get("section", "general")
            if section == "general":
                for key in ["site_name", "site_description", "site_url", "footer_text", "analytics_code"]:
                    SiteSetting.set(key, request.form.get(key, ""))
            elif section == "social":
                for platform in ["facebook", "twitter", "instagram", "youtube", "tiktok", "linkedin", "github", "discord"]:
                    SiteSetting.set("social_" + platform, request.form.get("social_" + platform, ""), "url")
            elif section == "seo":
                for key in ["seo_title_suffix", "seo_meta_description", "seo_og_image", "seo_google_verification", "seo_keywords"]:
                    SiteSetting.set(key, request.form.get(key, ""))
            elif section == "nav":
                for key in ["nav_links", "nav_more_links"]:
                    SiteSetting.set(key, request.form.get(key, ""), "json")
            flash("Settings saved", "success")
            return redirect(url_for("admin_settings") + "?tab=" + section)

        # Load all settings as a dict
        all_settings = SiteSetting.query.all()
        settings = {s.key: s.value for s in all_settings}
        return render_template("admin/settings.html", settings=settings)

    @app.route("/admin/logs")
    @login_required
    def admin_logs():
        log_path = os.path.join(app.root_path, "logs", "orchestrator.log")
        log_content = ""
        if os.path.exists(log_path):
            with open(log_path, "r") as f:
                lines = f.readlines()
                log_content = "".join(lines[-200:])  # Last 200 lines
        return render_template("admin/logs.html", log_content=log_content)

    # --- Blog Admin ---
    @app.route("/admin/blog")
    @login_required
    def admin_blog():
        from models import BlogPost
        page = request.args.get("page", 1, type=int)
        status = request.args.get("status", "")

        query = BlogPost.query
        if status:
            query = query.filter_by(status=status)

        pagination = query.order_by(BlogPost.created_at.desc()).paginate(
            page=page, per_page=20, error_out=False
        )

        return render_template(
            "admin/blog/index.html",
            posts=pagination.items,
            pagination=pagination,
            current_status=status,
        )

    @app.route("/admin/blog/new", methods=["GET", "POST"])
    @login_required
    def admin_blog_new():
        if request.method == "POST":
            return _save_blog_post(None)

        return render_template("admin/blog/editor.html", post=None)

    @app.route("/admin/blog/edit/<int:post_id>", methods=["GET", "POST"])
    @login_required
    def admin_blog_edit(post_id):
        from models import BlogPost
        post = BlogPost.query.get_or_404(post_id)

        if request.method == "POST":
            return _save_blog_post(post)

        return render_template("admin/blog/editor.html", post=post)

    @app.route("/admin/blog/delete/<int:post_id>", methods=["POST"])
    @login_required
    def admin_blog_delete(post_id):
        from models import BlogPost
        post = BlogPost.query.get_or_404(post_id)
        post.status = "deleted"
        db.session.commit()
        flash("Blog post deleted", "success")
        return redirect(url_for("admin_blog"))

    @app.route("/admin/blog/media")
    @login_required
    def admin_blog_media():
        from models import MediaFile
        files = MediaFile.query.order_by(MediaFile.created_at.desc()).all()
        return render_template("admin/blog/media.html", files=files)

    @app.route("/admin/blog/upload", methods=["POST"])
    @login_required
    def admin_blog_upload():
        from models import MediaFile
        from utils import process_media_upload

        file = request.files.get("file")
        if not file:
            return jsonify({"error": "No file uploaded"}), 400

        result = process_media_upload(file)
        if not result:
            return jsonify({"error": "File processing failed"}), 400

        media = MediaFile(
            filename=result["filename"],
            original_filename=result["original_filename"],
            file_path=result["file_path"],
            mime_type=result["mime_type"],
            size_kb=result["size_kb"],
            width=result["width"],
            height=result["height"],
            alt_text=request.form.get("alt_text", ""),
            uploaded_by=current_user.id,
        )
        db.session.add(media)
        db.session.commit()

        return jsonify({
            "success": True,
            "url": "/{}".format(result["file_path"]),
            "id": media.id,
        })

    @app.route("/admin/blog/media/delete/<int:file_id>", methods=["POST"])
    @login_required
    def admin_delete_media(file_id):
        from models import MediaFile
        media = MediaFile.query.get_or_404(file_id)

        # Delete physical file
        if os.path.exists(media.file_path):
            try:
                os.remove(media.file_path)
            except OSError:
                pass

        db.session.delete(media)
        db.session.commit()
        flash("File deleted", "success")
        return redirect(url_for("admin_blog_media"))

    # --- Email Admin ---
    @app.route("/admin/email/subscribers")
    @login_required
    def admin_email_subscribers():
        from models import EmailSubscriber
        page = request.args.get("page", 1, type=int)
        filter_type = request.args.get("filter", "all")

        query = EmailSubscriber.query

        if filter_type == "confirmed":
            query = query.filter_by(confirmed=True, is_active=True)
        elif filter_type == "unconfirmed":
            query = query.filter_by(confirmed=False)
        elif filter_type == "unsubscribed":
            query = query.filter_by(is_active=False)

        pagination = query.order_by(EmailSubscriber.subscribed_at.desc()).paginate(
            page=page, per_page=30, error_out=False
        )

        total = EmailSubscriber.query.count()
        confirmed = EmailSubscriber.query.filter_by(confirmed=True, is_active=True).count()
        unconfirmed = EmailSubscriber.query.filter_by(confirmed=False).count()
        unsubscribed = EmailSubscriber.query.filter_by(is_active=False).count()

        return render_template(
            "admin/email/subscribers.html",
            subscribers=pagination.items,
            pagination=pagination,
            current_filter=filter_type,
            total=total,
            confirmed=confirmed,
            unconfirmed=unconfirmed,
            unsubscribed=unsubscribed,
        )

    @app.route("/admin/email/subscribers/export")
    @login_required
    def admin_export_subscribers():
        from models import EmailSubscriber

        subscribers = EmailSubscriber.query.filter_by(
            confirmed=True, is_active=True
        ).all()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Email", "Name", "Subscribed At", "Source", "Tags"])
        for sub in subscribers:
            writer.writerow([
                sub.email,
                sub.name or "",
                sub.subscribed_at.isoformat() if sub.subscribed_at else "",
                sub.source_page or "",
                ",".join(sub.tags) if sub.tags else "",
            ])

        resp = make_response(output.getvalue())
        resp.headers["Content-Type"] = "text/csv"
        resp.headers["Content-Disposition"] = "attachment; filename=subscribers_{}.csv".format(
            datetime.utcnow().strftime("%Y%m%d")
        )
        return resp

    @app.route("/admin/email/subscribers/delete/<int:sub_id>", methods=["POST"])
    @login_required
    def admin_delete_subscriber(sub_id):
        from models import EmailSubscriber
        sub = EmailSubscriber.query.get_or_404(sub_id)
        db.session.delete(sub)
        db.session.commit()
        flash("Subscriber deleted (GDPR)", "success")
        return redirect(url_for("admin_email_subscribers"))

    @app.route("/admin/email/subscribers/prune", methods=["POST"])
    @login_required
    def admin_prune_subscribers():
        from models import EmailSubscriber
        cutoff = datetime.utcnow() - timedelta(hours=48)
        deleted = EmailSubscriber.query.filter(
            EmailSubscriber.confirmed == False,
            EmailSubscriber.subscribed_at < cutoff,
        ).delete()
        db.session.commit()
        flash("Pruned {} unconfirmed subscribers".format(deleted), "success")
        return redirect(url_for("admin_email_subscribers"))

    @app.route("/admin/email/campaigns", methods=["GET", "POST"])
    @login_required
    def admin_email_campaigns():
        from models import EmailCampaign, EmailSubscriber, EmailQueue

        if request.method == "POST":
            subject = request.form.get("subject", "")
            preview_text = request.form.get("preview_text", "")[:50]
            body_html = request.form.get("body_html", "")
            campaign_type = request.form.get("campaign_type", "newsletter")
            action = request.form.get("action", "draft")

            campaign = EmailCampaign(
                subject=subject,
                preview_text=preview_text,
                body_html=body_html,
                body_text=request.form.get("body_text", ""),
                campaign_type=campaign_type,
                status="draft" if action == "draft" else "sending",
            )

            if action == "send":
                campaign.sent_at = datetime.utcnow()

            db.session.add(campaign)
            db.session.flush()

            if action == "send":
                # Enqueue for all confirmed active subscribers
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

            elif action == "test":
                # Send test to admin
                app.email_engine.send_test(campaign, current_user.email)
                campaign.status = "draft"

            db.session.commit()
            flash("Campaign {}".format("sent" if action == "send" else "saved"), "success")
            return redirect(url_for("admin_email_campaigns"))

        campaigns = EmailCampaign.query.order_by(EmailCampaign.created_at.desc()).limit(50).all()
        return render_template("admin/email/campaigns.html", campaigns=campaigns)

    @app.route("/admin/email/campaigns/<int:campaign_id>")
    @login_required
    def admin_campaign_detail(campaign_id):
        from models import EmailCampaign, EmailQueue
        campaign = EmailCampaign.query.get_or_404(campaign_id)
        queue_items = EmailQueue.query.filter_by(campaign_id=campaign_id).all()
        return render_template(
            "admin/email/campaigns.html",
            campaigns=[campaign],
            detail=campaign,
            queue_items=queue_items,
        )

    # --- Helper: Save blog post ---
    def _save_blog_post(post):
        from models import BlogPost
        from utils import generate_slug, make_unique_slug, process_blog_cover
        from blog_utils import render_markdown, calculate_reading_time, auto_excerpt, extract_entities

        title = request.form.get("title", "").strip()
        if not title:
            flash("Title is required", "danger")
            return redirect(request.url)

        is_new = post is None
        if is_new:
            post = BlogPost()

        post.title = title
        post.subtitle = request.form.get("subtitle", "")[:150]
        post.body_markdown = request.form.get("body_markdown", "")
        post.body_html = render_markdown(post.body_markdown)
        post.category = request.form.get("category", "tech")
        post.author_name = request.form.get("author_name", app.config.get("BLOG_DEFAULT_AUTHOR", "Tech2Earn Team"))
        post.meta_title = request.form.get("meta_title", "")[:70]
        post.meta_description = request.form.get("meta_description", "")[:160]
        post.focus_keyword = request.form.get("focus_keyword", "")
        post.schema_type = request.form.get("schema_type", "BlogPosting")
        post.llm_summary = request.form.get("llm_summary", "")[:500]
        post.allow_comments = request.form.get("allow_comments") == "on"
        post.is_featured = request.form.get("is_featured") == "on"
        post.status = request.form.get("status", "draft")

        # Tags
        tags_str = request.form.get("tags", "")
        post.tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []

        # Secondary keywords
        sec_kw = request.form.get("secondary_keywords", "")
        post.secondary_keywords = [k.strip() for k in sec_kw.split(",") if k.strip()] if sec_kw else []

        # Target questions
        questions = request.form.getlist("target_questions[]")
        post.target_questions = [q.strip() for q in questions if q.strip()]

        # FAQ items
        faq_questions = request.form.getlist("faq_q[]")
        faq_answers = request.form.getlist("faq_a[]")
        faqs = []
        for q, a in zip(faq_questions, faq_answers):
            if q.strip() and a.strip():
                faqs.append({"q": q.strip(), "a": a.strip()})
        post.faq_items = faqs

        # Reading time
        post.reading_time_minutes = calculate_reading_time(post.body_markdown)

        # Excerpt
        manual_excerpt = request.form.get("excerpt", "").strip()
        post.excerpt = manual_excerpt[:300] if manual_excerpt else auto_excerpt(post.body_html)

        # Cover image
        cover_file = request.files.get("cover_image")
        if cover_file and cover_file.filename:
            path, w, h, size = process_blog_cover(cover_file)
            if path:
                post.cover_image_path = path
        post.cover_image_alt = request.form.get("cover_image_alt", "")

        # Slug
        if is_new:
            slug = generate_slug(title)
            post.slug = make_unique_slug(slug, BlogPost)

        # Published date
        if post.status == "published" and not post.published_at:
            post.published_at = datetime.utcnow()

        scheduled_at = request.form.get("published_at", "")
        if scheduled_at:
            try:
                post.published_at = datetime.strptime(scheduled_at, "%Y-%m-%dT%H:%M")
                if post.status == "published" and post.published_at > datetime.utcnow():
                    post.status = "scheduled"
            except ValueError:
                pass

        post.updated_at = datetime.utcnow()

        if is_new:
            db.session.add(post)
        db.session.commit()

        flash("Blog post {}".format("created" if is_new else "updated"), "success")
        return redirect(url_for("admin_blog"))


# ============================================================================
# Entry point
# ============================================================================

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
