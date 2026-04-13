# Tech2Earn v3.0

> A fully autonomous, zero-maintenance, zero-cost tech aggregator covering AI, Cybersecurity, Crypto, Tech, and Entertainment — with blog, email engine, and dual-layer SEO.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy environment config
cp .env.example .env
# Edit .env with your settings

# 3. Run the application
python app.py

# 4. Visit http://localhost:5000
# Admin: http://localhost:5000/admin (default: admin/changeme123)

# 5. Run the content pipeline
python agents/orchestrator.py
```

## Architecture

```
Flask App (app.py)
├── Public Routes (/, /post, /category, /search, /blog)
├── Blog System (/blog, /admin/blog)
├── Email Engine (/subscribe, /admin/email)
├── Entity & Topic Pages (/entity, /topic)
├── SEO System (/robots.txt, /sitemap_index.xml, /llms.txt)
└── Admin Panel (/admin)

Agent Pipeline (agents/orchestrator.py)
├── NewsAgent (RSS feeds: TechCrunch, Wired, etc.)
├── RedditAgent (JSON API: 12 subreddits)
├── VideoAgent (YouTube RSS: 8 channels)
├── GitHubAgent (Trending page scraper)
├── CryptoAgent (CoinGecko free API)
├── CouponAgent (Deal RSS feeds)
└── EmailAgent (Queue processor, digest generator)
```

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.9+, Flask 3.x, SQLAlchemy |
| Database | SQLite (WAL mode) |
| Frontend | Tailwind CSS 3, Alpine.js 3, HTMX 1.9 |
| Blog Editor | EasyMDE (Markdown) |
| Image Processing | Pillow (WebP) |
| Email | smtplib (stdlib) |
| Auth | Flask-Login + bcrypt |

## Key Features

- **Zero-cost**: No paid APIs, no external services
- **Self-maintaining**: Auto-prunes posts >14 days, orphaned images
- **SEO**: Traditional (OG, JSON-LD, sitemaps) + AI (llms.txt, FAQ schema, entity hubs)
- **Email**: Double opt-in, SMTP, weekly digest, CAN-SPAM compliant
- **Blog**: Full Markdown editor, SEO score panel, auto-TOC, FAQ schema
- **Shared hosting**: No Redis, no Celery, no Docker — cron-based

## Deployment (Hostinger/cPanel)

1. Upload files to web root
2. Set up Python virtualenv
3. Install dependencies: `pip install -r requirements.txt`
4. Configure `.env` with production values
5. Set `passenger_wsgi.py` as WSGI entry point
6. Add cron jobs:
   - `0 */12 * * *` — orchestrator.py (content pipeline)
   - `*/30 * * * *` — email queue processor

## License

MIT
