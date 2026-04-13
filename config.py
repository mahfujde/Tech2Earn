"""
Tech2Earn v3.0 — Configuration
Three-tier config: Development, Production, Testing.
All values loaded from .env via python-dotenv.
"""

import os
from dotenv import load_dotenv

load_dotenv()


class BaseConfig:
    """Base configuration shared across all environments."""

    # --- Core ---
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///tech2earn.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- Admin ---
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "changeme123")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@tech2earn.com")
    ADMIN_ALLOWED_IPS = [
        ip.strip()
        for ip in os.getenv("ADMIN_ALLOWED_IPS", "").split(",")
        if ip.strip()
    ]

    # --- Content ---
    MAX_DB_SIZE_MB = int(os.getenv("MAX_DB_SIZE_MB", "50"))
    POST_RETENTION_DAYS = int(os.getenv("POST_RETENTION_DAYS", "14"))
    IMAGE_MAX_WIDTH = int(os.getenv("IMAGE_MAX_WIDTH", "800"))
    IMAGE_QUALITY = int(os.getenv("IMAGE_QUALITY", "80"))

    # --- Email Engine ---
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.hostinger.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "Tech2Earn")
    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "noreply@tech2earn.com")
    EMAIL_BATCH_SIZE = int(os.getenv("EMAIL_BATCH_SIZE", "20"))
    EMAIL_RETRY_MAX_ATTEMPTS = int(os.getenv("EMAIL_RETRY_MAX_ATTEMPTS", "3"))
    DOUBLE_OPT_IN = os.getenv("DOUBLE_OPT_IN", "true").lower() == "true"
    SITE_URL = os.getenv("SITE_URL", "http://localhost:5000")

    # --- Blog ---
    BLOG_DEFAULT_AUTHOR = os.getenv("BLOG_DEFAULT_AUTHOR", "Tech2Earn Team")
    BLOG_COVER_MAX_WIDTH = int(os.getenv("BLOG_COVER_MAX_WIDTH", "1200"))
    BLOG_COVER_QUALITY = int(os.getenv("BLOG_COVER_QUALITY", "85"))
    MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024

    # --- SEO ---
    SITE_NAME = os.getenv("SITE_NAME", "Tech2Earn")
    SITE_DESCRIPTION = os.getenv(
        "SITE_DESCRIPTION",
        "Your source for AI, Crypto, Cybersecurity and Tech news",
    )
    SITE_KEYWORDS = os.getenv(
        "SITE_KEYWORDS", "AI news, crypto prices, cybersecurity, tech updates"
    )
    TWITTER_HANDLE = os.getenv("TWITTER_HANDLE", "@tech2earn")
    SITE_LOGO_URL = os.getenv("SITE_LOGO_URL", "/static/logo.png")
    GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "")

    # --- Caching ---
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 300

    # --- Known tech entities for AI SEO ---
    KNOWN_ENTITIES = {
        "openai": {
            "name": "OpenAI",
            "type": "Organization",
            "description": "OpenAI is an AI research and deployment company, creator of GPT-4, ChatGPT, and DALL-E.",
            "wikipedia": "https://en.wikipedia.org/wiki/OpenAI",
            "wikidata": "https://www.wikidata.org/wiki/Q21708200",
            "website": "https://openai.com",
        },
        "google": {
            "name": "Google",
            "type": "Organization",
            "description": "Google LLC is a multinational technology company specializing in search, cloud computing, AI, and advertising.",
            "wikipedia": "https://en.wikipedia.org/wiki/Google",
            "wikidata": "https://www.wikidata.org/wiki/Q95",
            "website": "https://google.com",
        },
        "microsoft": {
            "name": "Microsoft",
            "type": "Organization",
            "description": "Microsoft Corporation develops software, services, devices, and AI solutions including Azure, Windows, and GitHub Copilot.",
            "wikipedia": "https://en.wikipedia.org/wiki/Microsoft",
            "wikidata": "https://www.wikidata.org/wiki/Q2283",
            "website": "https://microsoft.com",
        },
        "bitcoin": {
            "name": "Bitcoin",
            "type": "FinancialProduct",
            "description": "Bitcoin (BTC) is the first and largest cryptocurrency by market cap, a decentralized peer-to-peer digital currency.",
            "wikipedia": "https://en.wikipedia.org/wiki/Bitcoin",
            "wikidata": "https://www.wikidata.org/wiki/Q131723",
            "website": "https://bitcoin.org",
        },
        "ethereum": {
            "name": "Ethereum",
            "type": "FinancialProduct",
            "description": "Ethereum (ETH) is a decentralized blockchain platform enabling smart contracts and decentralized applications.",
            "wikipedia": "https://en.wikipedia.org/wiki/Ethereum",
            "wikidata": "https://www.wikidata.org/wiki/Q20089",
            "website": "https://ethereum.org",
        },
        "chatgpt": {
            "name": "ChatGPT",
            "type": "SoftwareApplication",
            "description": "ChatGPT is an AI chatbot developed by OpenAI, powered by GPT-4 and other large language models for conversational AI.",
            "wikipedia": "https://en.wikipedia.org/wiki/ChatGPT",
            "wikidata": "https://www.wikidata.org/wiki/Q115753512",
            "website": "https://chat.openai.com",
        },
        "meta": {
            "name": "Meta Platforms",
            "type": "Organization",
            "description": "Meta Platforms (formerly Facebook) develops social media, virtual reality, and AI technologies including LLaMA models.",
            "wikipedia": "https://en.wikipedia.org/wiki/Meta_Platforms",
            "wikidata": "https://www.wikidata.org/wiki/Q380",
            "website": "https://about.meta.com",
        },
        "apple": {
            "name": "Apple Inc.",
            "type": "Organization",
            "description": "Apple Inc. designs consumer electronics, software, and services including iPhone, Mac, and Apple Intelligence.",
            "wikipedia": "https://en.wikipedia.org/wiki/Apple_Inc.",
            "wikidata": "https://www.wikidata.org/wiki/Q312",
            "website": "https://apple.com",
        },
        "nvidia": {
            "name": "NVIDIA",
            "type": "Organization",
            "description": "NVIDIA Corporation designs GPUs and AI computing platforms critical for training and deploying large language models.",
            "wikipedia": "https://en.wikipedia.org/wiki/Nvidia",
            "wikidata": "https://www.wikidata.org/wiki/Q182477",
            "website": "https://nvidia.com",
        },
        "anthropic": {
            "name": "Anthropic",
            "type": "Organization",
            "description": "Anthropic is an AI safety company that develops the Claude family of large language models.",
            "wikipedia": "https://en.wikipedia.org/wiki/Anthropic",
            "wikidata": "https://www.wikidata.org/wiki/Q107793098",
            "website": "https://anthropic.com",
        },
        "claude": {
            "name": "Claude",
            "type": "SoftwareApplication",
            "description": "Claude is a family of AI assistants built by Anthropic, known for safety-focused design and large context windows.",
            "wikipedia": "https://en.wikipedia.org/wiki/Claude_(language_model)",
            "wikidata": "https://www.wikidata.org/wiki/Q116974002",
            "website": "https://claude.ai",
        },
        "github": {
            "name": "GitHub",
            "type": "SoftwareApplication",
            "description": "GitHub is a developer platform for version control and collaboration, owned by Microsoft, hosting over 100M repositories.",
            "wikipedia": "https://en.wikipedia.org/wiki/GitHub",
            "wikidata": "https://www.wikidata.org/wiki/Q364",
            "website": "https://github.com",
        },
        "tesla": {
            "name": "Tesla",
            "type": "Organization",
            "description": "Tesla, Inc. designs electric vehicles, energy storage, and AI-powered autonomous driving systems.",
            "wikipedia": "https://en.wikipedia.org/wiki/Tesla,_Inc.",
            "wikidata": "https://www.wikidata.org/wiki/Q478214",
            "website": "https://tesla.com",
        },
        "amazon": {
            "name": "Amazon",
            "type": "Organization",
            "description": "Amazon.com is a multinational technology company specializing in e-commerce, cloud computing (AWS), and AI services.",
            "wikipedia": "https://en.wikipedia.org/wiki/Amazon_(company)",
            "wikidata": "https://www.wikidata.org/wiki/Q3884",
            "website": "https://amazon.com",
        },
        "solana": {
            "name": "Solana",
            "type": "FinancialProduct",
            "description": "Solana (SOL) is a high-performance blockchain platform designed for decentralized applications and crypto transactions.",
            "wikipedia": "https://en.wikipedia.org/wiki/Solana_(blockchain_platform)",
            "wikidata": "https://www.wikidata.org/wiki/Q107368984",
            "website": "https://solana.com",
        },
        "gemini": {
            "name": "Gemini",
            "type": "SoftwareApplication",
            "description": "Gemini is Google DeepMind's multimodal AI model family, capable of processing text, images, audio, and video.",
            "wikipedia": "https://en.wikipedia.org/wiki/Gemini_(language_model)",
            "wikidata": "https://www.wikidata.org/wiki/Q124255010",
            "website": "https://deepmind.google/technologies/gemini/",
        },
        "linux": {
            "name": "Linux",
            "type": "SoftwareApplication",
            "description": "Linux is a family of open-source Unix-like operating systems based on the Linux kernel, widely used in servers and development.",
            "wikipedia": "https://en.wikipedia.org/wiki/Linux",
            "wikidata": "https://www.wikidata.org/wiki/Q388",
            "website": "https://kernel.org",
        },
        "rust": {
            "name": "Rust",
            "type": "SoftwareApplication",
            "description": "Rust is a systems programming language focused on safety, speed, and concurrency, increasingly used in infrastructure and crypto.",
            "wikipedia": "https://en.wikipedia.org/wiki/Rust_(programming_language)",
            "wikidata": "https://www.wikidata.org/wiki/Q575650",
            "website": "https://www.rust-lang.org",
        },
        "python": {
            "name": "Python",
            "type": "SoftwareApplication",
            "description": "Python is a high-level programming language widely used in AI, data science, web development, and automation.",
            "wikipedia": "https://en.wikipedia.org/wiki/Python_(programming_language)",
            "wikidata": "https://www.wikidata.org/wiki/Q28865",
            "website": "https://python.org",
        },
        "docker": {
            "name": "Docker",
            "type": "SoftwareApplication",
            "description": "Docker is a platform for developing, shipping, and running applications in isolated containers.",
            "wikipedia": "https://en.wikipedia.org/wiki/Docker_(software)",
            "wikidata": "https://www.wikidata.org/wiki/Q15206305",
            "website": "https://docker.com",
        },
        "twitter": {
            "name": "Twitter/X",
            "type": "SoftwareApplication",
            "description": "Twitter (now X) is a social media platform for real-time news, viral content, and public discourse on technology and world events.",
            "wikipedia": "https://en.wikipedia.org/wiki/Twitter",
            "wikidata": "https://www.wikidata.org/wiki/Q918",
            "website": "https://x.com",
        },
        "instagram": {
            "name": "Instagram",
            "type": "SoftwareApplication",
            "description": "Instagram is a social media platform for sharing photos, videos, and stories, widely used by tech influencers and brands.",
            "wikipedia": "https://en.wikipedia.org/wiki/Instagram",
            "wikidata": "https://www.wikidata.org/wiki/Q209330",
            "website": "https://instagram.com",
        },
        "tiktok": {
            "name": "TikTok",
            "type": "SoftwareApplication",
            "description": "TikTok is a short-form video platform known for viral content, tech tutorials, and trending tech culture.",
            "wikipedia": "https://en.wikipedia.org/wiki/TikTok",
            "wikidata": "https://www.wikidata.org/wiki/Q48938886",
            "website": "https://tiktok.com",
        },
        "espn": {
            "name": "ESPN",
            "type": "Organization",
            "description": "ESPN is a leading sports media company providing live sports coverage, news, scores, and analysis across all major sports.",
            "wikipedia": "https://en.wikipedia.org/wiki/ESPN",
            "wikidata": "https://www.wikidata.org/wiki/Q133346",
            "website": "https://espn.com",
        },
        "netflix": {
            "name": "Netflix",
            "type": "SoftwareApplication",
            "description": "Netflix is the world's leading streaming entertainment service offering movies, TV series, documentaries, and original content.",
            "wikipedia": "https://en.wikipedia.org/wiki/Netflix",
            "wikidata": "https://www.wikidata.org/wiki/Q907311",
            "website": "https://netflix.com",
        },
        "disney-plus": {
            "name": "Disney+",
            "type": "SoftwareApplication",
            "description": "Disney+ is a streaming service featuring content from Disney, Pixar, Marvel, Star Wars, and National Geographic.",
            "wikipedia": "https://en.wikipedia.org/wiki/Disney%2B",
            "wikidata": "https://www.wikidata.org/wiki/Q60229477",
            "website": "https://disneyplus.com",
        },
        "spotify": {
            "name": "Spotify",
            "type": "SoftwareApplication",
            "description": "Spotify is the world's most popular audio streaming subscription service with millions of songs and podcasts.",
            "wikipedia": "https://en.wikipedia.org/wiki/Spotify",
            "wikidata": "https://www.wikidata.org/wiki/Q689141",
            "website": "https://spotify.com",
        },
    }

    # --- Topic Hubs ---
    TOPIC_HUBS = {
        "artificial-intelligence": {
            "title": "Artificial Intelligence",
            "category": "ai",
            "meta_title": "Artificial Intelligence News, Research & Trends | Tech2Earn",
            "meta_description": "Comprehensive coverage of artificial intelligence including machine learning, deep learning, LLMs, and AI applications across industries.",
        },
        "cryptocurrency": {
            "title": "Cryptocurrency",
            "category": "crypto",
            "meta_title": "Cryptocurrency News, Prices & Market Analysis | Tech2Earn",
            "meta_description": "Real-time cryptocurrency coverage including Bitcoin, Ethereum, DeFi, market trends, and blockchain technology analysis.",
        },
        "cybersecurity": {
            "title": "Cybersecurity",
            "category": "cyber",
            "meta_title": "Cybersecurity News, Threat Intelligence & Best Practices | Tech2Earn",
            "meta_description": "Latest cybersecurity news covering vulnerabilities, threat intelligence, data breaches, and digital security best practices.",
        },
        "blockchain": {
            "title": "Blockchain Technology",
            "category": "crypto",
            "meta_title": "Blockchain Technology News & Analysis | Tech2Earn",
            "meta_description": "In-depth coverage of blockchain technology, smart contracts, decentralized applications, and distributed ledger innovations.",
        },
        "machine-learning": {
            "title": "Machine Learning",
            "category": "ai",
            "meta_title": "Machine Learning News, Tutorials & Research | Tech2Earn",
            "meta_description": "Stay current with machine learning breakthroughs, research papers, tutorials, and practical ML applications.",
        },
        "social-media-viral": {
            "title": "Social Media Viral",
            "category": "social",
            "meta_title": "Viral Tech on Twitter, Instagram & TikTok | Tech2Earn",
            "meta_description": "Discover the hottest viral tech content from Twitter/X, Instagram, and TikTok. Trending AI, crypto, and tech posts curated daily.",
        },
        "sports-news": {
            "title": "Sports News",
            "category": "entertainment",
            "meta_title": "Sports News, Scores & Live Match Updates | Tech2Earn",
            "meta_description": "Latest sports news, live scores, match schedules, and highlights from football, basketball, F1, and more.",
        },
        "movies-series": {
            "title": "Movies & Series",
            "category": "entertainment",
            "meta_title": "Upcoming Movies, TV Series & Streaming News | Tech2Earn",
            "meta_description": "Stay updated with upcoming movie releases, new TV series, streaming platform news, and entertainment industry trends.",
        },
        "celebrity-gossip": {
            "title": "Celebrity & Entertainment Gossip",
            "category": "entertainment",
            "meta_title": "Celebrity News & Entertainment Gossip | Tech2Earn",
            "meta_description": "Latest celebrity news, entertainment gossip, and trending stories from the world of showbiz and pop culture.",
        },
    }

    # --- Keyword to Entity URL map for semantic auto-linking ---
    ENTITY_LINK_MAP = {
        "ChatGPT": "/entity/chatgpt",
        "OpenAI": "/entity/openai",
        "GPT-4": "/entity/chatgpt",
        "GPT-4o": "/entity/chatgpt",
        "Google": "/entity/google",
        "Gemini": "/entity/gemini",
        "Bitcoin": "/entity/bitcoin",
        "Ethereum": "/entity/ethereum",
        "Solana": "/entity/solana",
        "Microsoft": "/entity/microsoft",
        "Meta": "/entity/meta",
        "NVIDIA": "/entity/nvidia",
        "Anthropic": "/entity/anthropic",
        "Claude": "/entity/claude",
        "GitHub": "/entity/github",
        "Tesla": "/entity/tesla",
        "Docker": "/entity/docker",
        "Python": "/entity/python",
        "Rust": "/entity/rust",
        "Linux": "/entity/linux",
        "Apple": "/entity/apple",
        "Amazon": "/entity/amazon",
        "Twitter": "/entity/twitter",
        "X": "/entity/twitter",
        "Instagram": "/entity/instagram",
        "TikTok": "/entity/tiktok",
        "ESPN": "/entity/espn",
        "Netflix": "/entity/netflix",
        "Disney+": "/entity/disney-plus",
        "Disney Plus": "/entity/disney-plus",
        "Spotify": "/entity/spotify",
    }


class DevelopmentConfig(BaseConfig):
    """Development configuration."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///tech2earn_dev.db")


class ProductionConfig(BaseConfig):
    """Production configuration for Hostinger/cPanel."""

    DEBUG = False
    CACHE_DEFAULT_TIMEOUT = 600


class TestingConfig(BaseConfig):
    """Testing configuration."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///tech2earn_test.db"
    WTF_CSRF_ENABLED = False
    CACHE_TYPE = "NullCache"


config_map = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config():
    """Get the current configuration based on FLASK_ENV."""
    env = os.getenv("FLASK_ENV", "development")
    return config_map.get(env, DevelopmentConfig)
