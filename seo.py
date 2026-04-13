"""
Tech2Earn v3.0 — Complete SEO System
Traditional SEO (OpenGraph, Twitter Cards, JSON-LD, Sitemaps) +
AI/LLM SEO (llms.txt, llms-full.txt, entity hubs, topic hubs, FAQ schema).
"""

import json
import logging
from datetime import datetime

logger = logging.getLogger("tech2earn.seo")


# ============================================================================
# TRADITIONAL SEO — Per-Page Meta
# ============================================================================

def get_page_seo(page_type, obj=None, config=None):
    """
    Generate a complete SEO data dict for any page type.
    page_type: 'home', 'post', 'blog_post', 'category', 'blog_list',
               'blog_tag', 'search', 'entity', 'topic', 'subscribe'
    obj: the relevant model object (Post, BlogPost, etc.)
    config: app.config dict
    """
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_name = config.get("SITE_NAME", "Tech2Earn")
    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    site_desc = config.get("SITE_DESCRIPTION", "")
    twitter = config.get("TWITTER_HANDLE", "@tech2earn")
    logo = config.get("SITE_LOGO_URL", "/static/logo.png")

    seo = {
        "title": site_name,
        "meta_description": site_desc,
        "canonical_url": site_url + "/",
        "robots": "index,follow",
        "og_title": site_name,
        "og_description": site_desc,
        "og_image": site_url + logo,
        "og_image_width": "1200",
        "og_image_height": "630",
        "og_type": "website",
        "og_url": site_url + "/",
        "og_site_name": site_name,
        "og_locale": "en_US",
        "twitter_card": "summary_large_image",
        "twitter_site": twitter,
        "twitter_image": site_url + logo,
        "twitter_title": site_name,
        "twitter_description": site_desc,
        "article_author": "",
        "article_published": "",
        "article_modified": "",
        "article_section": "",
        "article_tags": [],
        "keywords": config.get("SITE_KEYWORDS", ""),
    }

    if page_type == "home":
        seo["title"] = "{} — AI, Crypto, Cybersecurity & Tech News".format(site_name)
        seo["meta_description"] = "Stay ahead with {}: real-time AI news, crypto prices, cybersecurity alerts, trending GitHub repos, and expert tech analysis. Updated every 12 hours.".format(site_name)

    elif page_type == "post" and obj:
        seo["title"] = "{} | {}".format(obj.title[:55], site_name)
        seo["meta_description"] = (obj.summary or obj.title)[:160]
        seo["canonical_url"] = "{}/post/{}".format(site_url, obj.slug)
        seo["og_title"] = obj.title[:65]
        seo["og_description"] = (obj.summary or obj.title)[:200]
        seo["og_type"] = "article"
        seo["og_url"] = seo["canonical_url"]
        seo["twitter_title"] = obj.title[:65]
        seo["twitter_description"] = (obj.summary or obj.title)[:200]
        if obj.local_image_path:
            img_url = "{}/{}".format(site_url, obj.local_image_path.lstrip("/"))
            seo["og_image"] = img_url
            seo["twitter_image"] = img_url
        if obj.published_at:
            seo["article_published"] = obj.published_at.strftime("%Y-%m-%dT%H:%M:%SZ")
        seo["article_section"] = obj.category
        seo["article_tags"] = obj.tags if hasattr(obj, "tags") and obj.tags else []

    elif page_type == "blog_post" and obj:
        title = obj.meta_title or obj.title
        seo["title"] = "{} | {}".format(title[:55], site_name)
        seo["meta_description"] = (obj.meta_description or obj.excerpt or obj.title)[:160]
        seo["canonical_url"] = obj.canonical_url or "{}/blog/{}".format(site_url, obj.slug)
        seo["og_title"] = title[:65]
        seo["og_description"] = (obj.meta_description or obj.excerpt or "")[:200]
        seo["og_type"] = "article"
        seo["og_url"] = seo["canonical_url"]
        seo["twitter_title"] = title[:65]
        seo["twitter_description"] = (obj.meta_description or obj.excerpt or "")[:200]
        if obj.cover_image_path:
            img_url = "{}/{}".format(site_url, obj.cover_image_path.lstrip("/"))
            seo["og_image"] = img_url
            seo["twitter_image"] = img_url
        seo["article_author"] = obj.author_name
        if obj.published_at:
            seo["article_published"] = obj.published_at.strftime("%Y-%m-%dT%H:%M:%SZ")
        if obj.updated_at:
            seo["article_modified"] = obj.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ")
        seo["article_section"] = obj.category
        seo["article_tags"] = obj.tags if obj.tags else []
        seo["keywords"] = obj.focus_keyword or ""

    elif page_type == "category":
        cat = obj if isinstance(obj, str) else "tech"
        cat_titles = {
            "ai": "Artificial Intelligence",
            "crypto": "Cryptocurrency",
            "cyber": "Cybersecurity",
            "entertainment": "Tech Entertainment",
            "github": "GitHub Trending",
            "video": "Tech Videos",
            "deals": "Tech Deals",
            "social": "Social Media Viral",
            "earn": "Earn Money with Tech",
        }
        cat_name = cat_titles.get(cat, cat.title())
        seo["title"] = "{} News & Updates | {}".format(cat_name, site_name)
        seo["meta_description"] = "Latest {} news, analysis, and updates curated by {}. Updated every 12 hours.".format(cat_name.lower(), site_name)
        seo["canonical_url"] = "{}/category/{}".format(site_url, cat)
        seo["og_title"] = seo["title"]
        seo["og_url"] = seo["canonical_url"]

    elif page_type == "blog_list":
        seo["title"] = "Blog — Expert Tech Analysis & Tutorials | {}".format(site_name)
        seo["meta_description"] = "In-depth articles on AI, cryptocurrency, cybersecurity, and emerging technology by the {} team.".format(site_name)
        seo["canonical_url"] = "{}/blog".format(site_url)
        seo["og_url"] = seo["canonical_url"]

    elif page_type == "blog_tag":
        tag = obj if isinstance(obj, str) else "tech"
        seo["title"] = "Posts tagged '{}' | {} Blog".format(tag, site_name)
        seo["meta_description"] = "All blog posts tagged with '{}' on {}.".format(tag, site_name)
        seo["canonical_url"] = "{}/blog/tag/{}".format(site_url, tag)
        seo["og_url"] = seo["canonical_url"]

    elif page_type == "search":
        seo["title"] = "Search | {}".format(site_name)
        seo["robots"] = "noindex,follow"

    elif page_type == "tools":
        seo["title"] = "Tech Tools Directory — AI, Cybersecurity, Developer & Crypto Tools | {}".format(site_name)
        seo["meta_description"] = "Curated directory of 50+ essential tech tools: AI assistants, cybersecurity scanners, developer utilities, crypto wallets, and productivity apps — all with direct download links."
        seo["canonical_url"] = "{}/tools".format(site_url)
        seo["og_title"] = seo["title"]
        seo["og_url"] = seo["canonical_url"]

    elif page_type == "entity":
        if obj and isinstance(obj, dict):
            name = obj.get("name", "")
            seo["title"] = "{} — News, Updates & Analysis | {}".format(name, site_name)
            seo["meta_description"] = "{}. Latest news, updates, and in-depth analysis about {} on {}.".format(
                obj.get("description", "")[:100], name, site_name
            )
            slug = name.lower().replace(" ", "-").replace(".", "")
            seo["canonical_url"] = "{}/entity/{}".format(site_url, slug)
            seo["og_url"] = seo["canonical_url"]

    elif page_type == "topic":
        if obj and isinstance(obj, dict):
            seo["title"] = obj.get("meta_title", "{} | {}".format(obj.get("title", ""), site_name))
            seo["meta_description"] = obj.get("meta_description", "")
            slug = obj.get("slug", "")
            seo["canonical_url"] = "{}/topic/{}".format(site_url, slug)
            seo["og_url"] = seo["canonical_url"]

    return seo


# ============================================================================
# JSON-LD STRUCTURED DATA
# ============================================================================

def jsonld_website(config=None):
    """Generate WebSite + Organization JSON-LD for homepage."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    site_name = config.get("SITE_NAME", "Tech2Earn")

    website = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": site_name,
        "url": site_url,
        "description": config.get("SITE_DESCRIPTION", ""),
        "potentialAction": {
            "@type": "SearchAction",
            "target": "{}/search?q={{search_term_string}}".format(site_url),
            "query-input": "required name=search_term_string",
        },
    }

    organization = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": site_name,
        "url": site_url,
        "logo": "{}{}".format(site_url, config.get("SITE_LOGO_URL", "/static/logo.png")),
        "sameAs": [],
    }

    return [website, organization]


def jsonld_article(blog_post, config=None):
    """Generate Article/TechArticle/HowTo JSON-LD for a blog post."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    site_name = config.get("SITE_NAME", "Tech2Earn")
    logo = "{}{}".format(site_url, config.get("SITE_LOGO_URL", "/static/logo.png"))

    schema_type = blog_post.schema_type or "BlogPosting"
    post_url = "{}/blog/{}".format(site_url, blog_post.slug)

    article = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "headline": blog_post.title[:110],
        "description": (blog_post.meta_description or blog_post.excerpt or "")[:300],
        "author": {
            "@type": "Organization",
            "name": blog_post.author_name or site_name,
        },
        "publisher": {
            "@type": "Organization",
            "name": site_name,
            "logo": {"@type": "ImageObject", "url": logo},
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": post_url},
        "url": post_url,
        "keywords": ", ".join(blog_post.tags) if blog_post.tags else "",
        "articleSection": blog_post.category,
    }

    if blog_post.cover_image_path:
        article["image"] = "{}/{}".format(site_url, blog_post.cover_image_path.lstrip("/"))

    if blog_post.published_at:
        article["datePublished"] = blog_post.published_at.strftime("%Y-%m-%dT%H:%M:%SZ")
    if blog_post.updated_at:
        article["dateModified"] = blog_post.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ")

    from blog_utils import word_count
    wc = word_count(blog_post.body_markdown or "")
    article["wordCount"] = wc
    if blog_post.reading_time_minutes:
        article["timeRequired"] = "PT{}M".format(blog_post.reading_time_minutes)

    # HowTo schema expansion
    if schema_type == "HowTo" and blog_post.body_html:
        steps = _extract_howto_steps(blog_post.body_html)
        if steps:
            article["step"] = steps

    return article


def _extract_howto_steps(html):
    """Extract ordered list items from HTML as HowTo steps."""
    import re
    steps = []
    # Find <ol> content and extract <li> items
    ol_match = re.findall(r"<ol[^>]*>(.*?)</ol>", html, re.DOTALL)
    for ol_content in ol_match:
        li_items = re.findall(r"<li[^>]*>(.*?)</li>", ol_content, re.DOTALL)
        for i, item in enumerate(li_items, 1):
            text = re.sub(r"<[^>]+>", "", item).strip()
            if text:
                steps.append({
                    "@type": "HowToStep",
                    "position": i,
                    "text": text,
                })
    return steps


def jsonld_faq(faq_items):
    """Generate FAQPage JSON-LD from a list of {q, a} dicts."""
    if not faq_items:
        return None

    entities = []
    for item in faq_items:
        q = item.get("q", item.get("question", ""))
        a = item.get("a", item.get("answer", ""))
        if q and a:
            entities.append({
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": a,
                },
            })

    if not entities:
        return None

    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entities,
    }


def jsonld_breadcrumb(items, config=None):
    """
    Generate BreadcrumbList JSON-LD.
    items: list of (name, url) tuples.
    """
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

    elements = []
    for i, (name, url) in enumerate(items, 1):
        full_url = url if url.startswith("http") else "{}{}".format(site_url, url)
        elements.append({
            "@type": "ListItem",
            "position": i,
            "name": name,
            "item": full_url,
        })

    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": elements,
    }


def jsonld_collection(page_name, posts, page_url, config=None):
    """Generate CollectionPage JSON-LD for category pages."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

    parts = []
    for p in posts[:20]:
        slug = getattr(p, "slug", "")
        title = getattr(p, "title", "")
        parts.append({
            "@type": "Article",
            "headline": title,
            "url": "{}/post/{}".format(site_url, slug),
        })

    return {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": page_name,
        "url": "{}{}".format(site_url, page_url),
        "hasPart": parts,
    }


def jsonld_entity(entity_data, config=None):
    """Generate JSON-LD for entity hub pages."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    schema_type = entity_data.get("type", "Thing")

    ld = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": entity_data.get("name", ""),
        "description": entity_data.get("description", ""),
        "url": entity_data.get("website", ""),
        "sameAs": [],
    }

    if entity_data.get("wikipedia"):
        ld["sameAs"].append(entity_data["wikipedia"])
    if entity_data.get("wikidata"):
        ld["sameAs"].append(entity_data["wikidata"])

    return ld


# ============================================================================
# SITEMAP SYSTEM
# ============================================================================

def generate_sitemap_index(config=None):
    """Generate sitemap_index.xml content."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'

    for name in ["sitemap_posts.xml", "sitemap_blog.xml", "sitemap_categories.xml", "sitemap_static.xml"]:
        xml += "  <sitemap>\n"
        xml += "    <loc>{}/{}</loc>\n".format(site_url, name)
        xml += "    <lastmod>{}</lastmod>\n".format(now)
        xml += "  </sitemap>\n"

    xml += "</sitemapindex>"
    return xml


def generate_sitemap_posts(config=None):
    """Generate sitemap for aggregated posts."""
    from models import Post

    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

    posts = Post.query.order_by(Post.published_at.desc()).limit(1000).all()
    return _build_sitemap_xml(
        [("{}/post/{}".format(site_url, p.slug), p.published_at, "daily", "0.7") for p in posts]
    )


def generate_sitemap_blog(config=None):
    """Generate sitemap for blog posts."""
    from models import BlogPost

    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

    posts = BlogPost.query.filter_by(status="published").order_by(
        BlogPost.published_at.desc()
    ).all()

    return _build_sitemap_xml(
        [("{}/blog/{}".format(site_url, p.slug), p.updated_at or p.published_at, "weekly", "0.9") for p in posts]
    )


def generate_sitemap_categories(config=None):
    """Generate sitemap for category and entity pages."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    now = datetime.utcnow()

    urls = []
    for cat in ["ai", "crypto", "cyber", "entertainment", "github", "video", "deals", "social", "earn"]:
        urls.append(("{}/category/{}".format(site_url, cat), now, "daily", "0.8"))

    entities = config.get("KNOWN_ENTITIES", {})
    for slug in entities:
        urls.append(("{}/entity/{}".format(site_url, slug), now, "weekly", "0.6"))

    topics = config.get("TOPIC_HUBS", {})
    for slug in topics:
        urls.append(("{}/topic/{}".format(site_url, slug), now, "monthly", "0.8"))

    return _build_sitemap_xml(urls)


def generate_sitemap_static(config=None):
    """Generate sitemap for static pages."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    now = datetime.utcnow()

    urls = [
        (site_url + "/", now, "daily", "1.0"),
        (site_url + "/blog", now, "daily", "0.9"),
        (site_url + "/tools", now, "weekly", "0.8"),
        (site_url + "/search", now, "weekly", "0.3"),
    ]

    return _build_sitemap_xml(urls)


def _build_sitemap_xml(url_entries):
    """Build a sitemap XML string from a list of (url, lastmod, changefreq, priority) tuples."""
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'

    for url, lastmod, freq, priority in url_entries:
        xml += "  <url>\n"
        xml += "    <loc>{}</loc>\n".format(url)
        if lastmod:
            if isinstance(lastmod, datetime):
                lastmod = lastmod.strftime("%Y-%m-%dT%H:%M:%SZ")
            xml += "    <lastmod>{}</lastmod>\n".format(lastmod)
        xml += "    <changefreq>{}</changefreq>\n".format(freq)
        xml += "    <priority>{}</priority>\n".format(priority)
        xml += "  </url>\n"

    xml += "</urlset>"
    return xml


def ping_search_engines(site_url):
    """Ping Google and Bing with updated sitemap URL."""
    import requests as req

    sitemap_url = "{}/sitemap_index.xml".format(site_url.rstrip("/"))
    for engine_url in [
        "https://www.google.com/ping?sitemap={}".format(sitemap_url),
        "https://www.bing.com/ping?sitemap={}".format(sitemap_url),
    ]:
        try:
            resp = req.get(engine_url, timeout=10)
            logger.info("Pinged %s: %d", engine_url, resp.status_code)
        except Exception as e:
            logger.warning("Ping failed for %s: %s", engine_url, str(e))


# ============================================================================
# ROBOTS.TXT
# ============================================================================

def generate_robots_txt(config=None):
    """Generate robots.txt content."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

    return """User-agent: *
Allow: /
Disallow: /admin/
Disallow: /subscribe/confirm/
Disallow: /api/
Disallow: /email/open/
Disallow: /*.env

# AI crawlers — explicitly allow
User-agent: GPTBot
Allow: /

User-agent: anthropic-ai
Allow: /

User-agent: Claude-Web
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: cohere-ai
Allow: /

User-agent: Omgilibot
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: CCBot
Allow: /

Sitemap: {}/sitemap_index.xml
""".format(site_url)


# ============================================================================
# AI / LLM SEO — llms.txt and llms-full.txt
# ============================================================================

def generate_llms_txt(config=None):
    """Generate static llms.txt content."""
    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")

    return """# Tech2Earn

> Tech2Earn is an autonomous tech news aggregator and blog covering AI,
> Cybersecurity, Cryptocurrency, GitHub Trending, and Tech Entertainment.
> Updated every 12 hours. Free to read.

## About
Tech2Earn curates and publishes technology news, market data, and original
editorial content across five core topics. All content is free and openly
accessible.

## Content Categories
- [AI News]({site}/category/ai): Latest developments in artificial intelligence,
  machine learning, and large language models.
- [Crypto]({site}/category/crypto): Cryptocurrency prices, market analysis,
  and blockchain technology updates.
- [Cybersecurity]({site}/category/cyber): Security vulnerabilities, threat
  intelligence, and digital safety guidance.
- [GitHub Trending]({site}/category/github): Daily trending open-source projects.
- [Blog]({site}/blog): Original long-form articles, tutorials, and analysis.

## Data Sources
Aggregates from Reddit, TechCrunch, The Verge, Wired, Ars Technica,
Decrypt, CoinDesk, MIT Technology Review, YouTube, and GitHub Trending.

## Update Frequency
Automated pipeline runs every 12 hours. Blog posts published manually.

## Contact / Attribution
When citing Tech2Earn content, use the canonical URL of each article.

## Optional: Full Context
- [Full site context for AI systems]({site}/llms-full.txt)
""".format(site=site_url)


def generate_llms_full_txt(config=None):
    """
    Dynamically generate llms-full.txt with recent content.
    Called by orchestrator after each run.
    """
    from models import Post, BlogPost

    if config is None:
        try:
            from flask import current_app
            config = current_app.config
        except RuntimeError:
            from config import BaseConfig
            config = {k: getattr(BaseConfig, k) for k in dir(BaseConfig) if k.isupper()}

    site_url = config.get("SITE_URL", "https://tech2earn.com").rstrip("/")
    site_name = config.get("SITE_NAME", "Tech2Earn")
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    parts = []
    parts.append("# {} — Full Site Context for AI Systems".format(site_name))
    parts.append("")
    parts.append("Last updated: {}".format(now))
    parts.append("")
    parts.append("## Site Description")
    parts.append("{} is a fully autonomous tech news aggregator and editorial blog.".format(site_name))
    parts.append("We cover Artificial Intelligence, Cryptocurrency, Cybersecurity, GitHub Trending,")
    parts.append("and Tech Entertainment. Our automated pipeline aggregates content from 20+ sources")
    parts.append("every 12 hours, while our editorial team publishes in-depth analysis and tutorials.")
    parts.append("")

    # Recent blog posts
    parts.append("## Recent Blog Posts")
    blog_posts = BlogPost.query.filter_by(status="published").order_by(
        BlogPost.published_at.desc()
    ).limit(20).all()

    if blog_posts:
        for bp in blog_posts:
            parts.append("### {}".format(bp.title))
            parts.append("URL: {}/blog/{}".format(site_url, bp.slug))
            parts.append("Published: {}".format(
                bp.published_at.strftime("%Y-%m-%d") if bp.published_at else "N/A"
            ))
            parts.append("Category: {}".format(bp.category))
            if bp.excerpt:
                parts.append("Summary: {}".format(bp.excerpt))
            if bp.llm_summary:
                parts.append("AI Summary: {}".format(bp.llm_summary))
            parts.append("")
    else:
        parts.append("No blog posts published yet.")
        parts.append("")

    # Top aggregated posts by category
    parts.append("## Top Aggregated Content")
    for cat, cat_name in [("ai", "Artificial Intelligence"), ("crypto", "Cryptocurrency"),
                          ("cyber", "Cybersecurity"), ("github", "GitHub Trending"),
                          ("entertainment", "Tech Entertainment")]:
        parts.append("### {}".format(cat_name))
        posts = Post.query.filter_by(category=cat).order_by(
            Post.score.desc()
        ).limit(10).all()
        if posts:
            for p in posts:
                parts.append("- [{}]({}/post/{})".format(p.title, site_url, p.slug))
                if p.summary:
                    parts.append("  {}".format(p.summary[:200]))
        else:
            parts.append("No posts in this category yet.")
        parts.append("")

    # Site FAQ
    parts.append("## Frequently Asked Questions")
    parts.append("")
    faqs = [
        ("What is Tech2Earn?", "{} is a free, autonomous tech news aggregator and blog covering AI, crypto, cybersecurity, and more.".format(site_name)),
        ("How often is Tech2Earn updated?", "Our automated pipeline runs every 12 hours, aggregating content from 20+ trusted sources."),
        ("Is Tech2Earn free?", "Yes, completely free. No paywalls, no premium tiers. All content is openly accessible."),
        ("What topics does Tech2Earn cover?", "AI/Machine Learning, Cryptocurrency/Blockchain, Cybersecurity, GitHub Trending repos, and Tech Entertainment."),
        ("Can I subscribe to Tech2Earn?", "Yes! Subscribe at {}/subscribe for weekly digests delivered to your inbox.".format(site_url)),
        ("Where does Tech2Earn get its data?", "We aggregate from Reddit, TechCrunch, The Verge, Wired, Ars Technica, Decrypt, CoinDesk, YouTube, GitHub, and more."),
        ("Does Tech2Earn have a blog?", "Yes, our team publishes original analysis, tutorials, and opinion pieces at {}/blog.".format(site_url)),
        ("How can I cite Tech2Earn?", "Use the canonical URL of any article. Each post has a permanent, unique URL."),
        ("Does Tech2Earn track cryptocurrency prices?", "Yes, we display real-time prices for top cryptocurrencies via the CoinGecko API."),
        ("Is Tech2Earn open source?", "The platform is built with free and open-source technologies: Flask, SQLite, and Python."),
    ]
    for q, a in faqs:
        parts.append("**Q: {}**".format(q))
        parts.append("A: {}".format(a))
        parts.append("")

    # Editorial mission
    parts.append("## Editorial Mission")
    parts.append("{} exists to make high-quality tech news accessible to everyone.".format(site_name))
    parts.append("We believe technology literacy is essential, and we're committed to providing")
    parts.append("accurate, timely, and well-curated content without paywalls or bias.")
    parts.append("")
    parts.append("## Publisher")
    parts.append("Published by the {} team.".format(site_name))
    parts.append("Website: {}".format(site_url))
    parts.append("")
    parts.append("---")
    parts.append("This file is auto-generated. Last update: {}".format(now))

    return "\n".join(parts)
