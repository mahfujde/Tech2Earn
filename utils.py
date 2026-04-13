"""
Tech2Earn v3.0 — Image Pipeline & Utility Functions
WebP conversion, SHA-256 dedup, smart resizing, blog cover processing.
"""

import os
import re
import hashlib
import logging
from io import BytesIO
from datetime import datetime
from urllib.parse import urlparse

import requests
from PIL import Image

logger = logging.getLogger("tech2earn.utils")

# ---------------------------------------------------------------------------
# Slug generation
# ---------------------------------------------------------------------------
def generate_slug(title, max_length=200):
    """Generate a URL-safe slug from a title string."""
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[-\s]+", "-", slug)
    slug = slug.strip("-")
    if len(slug) > max_length:
        slug = slug[:max_length].rsplit("-", 1)[0]
    return slug or "untitled"


def make_unique_slug(slug, model_class):
    """Ensure slug is unique by appending -2, -3, etc. if needed."""
    original = slug
    counter = 2
    while model_class.query.filter_by(slug=slug).first() is not None:
        slug = "{}-{}".format(original, counter)
        counter += 1
    return slug


# ---------------------------------------------------------------------------
# Image hashing
# ---------------------------------------------------------------------------
def hash_image(image_bytes):
    """Generate SHA-256 hash of image bytes for dedup."""
    return hashlib.sha256(image_bytes).hexdigest()


# ---------------------------------------------------------------------------
# Image processing — aggregated posts
# ---------------------------------------------------------------------------
def process_image(image_url, save_dir="static/uploads", max_width=800, quality=80):
    """
    Download an image from URL, convert to WebP, resize, and save locally.
    Returns (relative_path, image_hash) or (None, None) on failure.
    Deduplicates by SHA-256 hash.
    """
    if not image_url:
        return None, None

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; Tech2Earn/3.0; +https://tech2earn.com)"
        }
        resp = requests.get(image_url, headers=headers, timeout=15, stream=True)
        resp.raise_for_status()

        image_bytes = resp.content
        img_hash = hash_image(image_bytes)

        # Check for existing image with same hash
        os.makedirs(save_dir, exist_ok=True)
        filename = "{}.webp".format(img_hash[:16])
        filepath = os.path.join(save_dir, filename)

        if os.path.exists(filepath):
            return filepath, img_hash

        # Process image
        img = Image.open(BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        # Resize maintaining aspect ratio
        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.LANCZOS)

        # Save as WebP
        img.save(filepath, "WEBP", quality=quality, method=4)
        logger.info("Saved image: %s (%dx%d)", filepath, img.width, img.height)
        return filepath, img_hash

    except Exception as e:
        logger.warning("Image processing failed for %s: %s", image_url, str(e))
        return None, None


# ---------------------------------------------------------------------------
# Blog cover image processing
# ---------------------------------------------------------------------------
def process_blog_cover(file_obj, save_dir="static/blog-images", max_width=1200, quality=85):
    """
    Process a Flask FileStorage upload for blog cover images.
    Converts to WebP, resizes, saves permanently (never pruned).
    Returns (relative_path, width, height, size_kb) or (None, 0, 0, 0).
    """
    if not file_obj or not file_obj.filename:
        return None, 0, 0, 0

    try:
        os.makedirs(save_dir, exist_ok=True)
        image_bytes = file_obj.read()
        img_hash = hash_image(image_bytes)
        filename = "{}.webp".format(img_hash[:16])
        filepath = os.path.join(save_dir, filename)

        img = Image.open(BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        # Resize maintaining aspect ratio
        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.LANCZOS)

        # Save as WebP
        img.save(filepath, "WEBP", quality=quality, method=4)
        size_kb = os.path.getsize(filepath) / 1024.0

        logger.info("Blog cover saved: %s (%dx%d, %.1fKB)", filepath, img.width, img.height, size_kb)
        return filepath, img.width, img.height, size_kb

    except Exception as e:
        logger.warning("Blog cover processing failed: %s", str(e))
        return None, 0, 0, 0


# ---------------------------------------------------------------------------
# General media upload processing
# ---------------------------------------------------------------------------
def process_media_upload(file_obj, save_dir="static/blog-images", max_width=1200, quality=85):
    """
    Process a general media upload (for the media library).
    Returns dict with file info or None on failure.
    """
    if not file_obj or not file_obj.filename:
        return None

    try:
        os.makedirs(save_dir, exist_ok=True)
        original_filename = file_obj.filename
        image_bytes = file_obj.read()
        img_hash = hash_image(image_bytes)
        filename = "{}.webp".format(img_hash[:16])
        filepath = os.path.join(save_dir, filename)

        img = Image.open(BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.LANCZOS)

        img.save(filepath, "WEBP", quality=quality, method=4)
        size_kb = os.path.getsize(filepath) / 1024.0

        return {
            "filename": filename,
            "original_filename": original_filename,
            "file_path": filepath,
            "mime_type": "image/webp",
            "size_kb": size_kb,
            "width": img.width,
            "height": img.height,
        }

    except Exception as e:
        logger.warning("Media upload failed: %s", str(e))
        return None


# ---------------------------------------------------------------------------
# Auto-prune — delete aggregated posts older than retention period
# ---------------------------------------------------------------------------
def auto_prune_posts(retention_days=14):
    """
    Delete aggregated posts older than retention_days.
    Blog posts are NEVER pruned (permanent).
    Also cleans up orphaned images from static/uploads/.
    Returns number of deleted posts.
    """
    from extensions import db
    from models import Post

    cutoff = datetime.utcnow() - __import__("datetime").timedelta(days=retention_days)

    old_posts = Post.query.filter(
        Post.published_at < cutoff,
        Post.category != "blog",
    ).all()

    deleted_count = 0
    orphaned_images = set()

    for post in old_posts:
        if post.local_image_path and os.path.exists(post.local_image_path):
            orphaned_images.add(post.local_image_path)
        db.session.delete(post)
        deleted_count += 1

    db.session.commit()

    # Clean orphaned images (only from uploads, never blog-images)
    for img_path in orphaned_images:
        if "blog-images" not in img_path:
            # Check no other post references this image
            remaining = Post.query.filter_by(local_image_path=img_path).count()
            if remaining == 0:
                try:
                    os.remove(img_path)
                    logger.info("Deleted orphaned image: %s", img_path)
                except OSError:
                    pass

    if deleted_count:
        logger.info("Pruned %d posts older than %d days", deleted_count, retention_days)
    return deleted_count


# ---------------------------------------------------------------------------
# Database size check
# ---------------------------------------------------------------------------
def get_db_size_mb(db_path="tech2earn_dev.db"):
    """Returns the database file size in MB."""
    if os.path.exists(db_path):
        return os.path.getsize(db_path) / (1024 * 1024)
    return 0.0


# ---------------------------------------------------------------------------
# Domain extraction helper
# ---------------------------------------------------------------------------
def get_domain(url):
    """Extract the domain from a URL for rate limiting."""
    try:
        parsed = urlparse(url)
        return parsed.netloc.lower()
    except Exception:
        return "unknown"


# ---------------------------------------------------------------------------
# Safe request helper with retries and rotating User-Agents
# ---------------------------------------------------------------------------
def safe_request(url, method="GET", timeout=15, retries=3, backoff_factor=2, **kwargs):
    """
    Make an HTTP request with exponential backoff retries.
    Uses rotating User-Agent from the rate limiter pool.
    Returns response object or None on total failure.
    """
    import time

    headers = kwargs.pop("headers", {})
    if "User-Agent" not in headers:
        # Use rotating User-Agent from the rate limiter pool
        try:
            from rate_limiter import get_rate_limiter
            limiter = get_rate_limiter()
            human_headers = limiter.get_human_headers(url)
            # Only set User-Agent if not already provided
            headers["User-Agent"] = human_headers["User-Agent"]
            # Add Accept-Language if not set
            if "Accept-Language" not in headers:
                headers["Accept-Language"] = human_headers.get("Accept-Language", "en-US,en;q=0.9")
        except Exception:
            headers["User-Agent"] = "Mozilla/5.0 (compatible; Tech2Earn/3.0; +https://tech2earn.com)"

    for attempt in range(retries):
        try:
            resp = requests.request(
                method, url, headers=headers, timeout=timeout, **kwargs
            )
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            wait = backoff_factor ** attempt
            logger.warning(
                "Request %s failed (attempt %d/%d): %s. Retrying in %ds",
                url, attempt + 1, retries, str(e), wait,
            )
            if attempt < retries - 1:
                time.sleep(wait)

    logger.error("Request %s failed after %d retries", url, retries)
    return None


# ---------------------------------------------------------------------------
# Timestamp formatting
# ---------------------------------------------------------------------------
def format_datetime(dt, fmt="%b %d, %Y"):
    """Format a datetime object for display."""
    if dt is None:
        return ""
    return dt.strftime(fmt)


def time_ago(dt):
    """Return a human-readable time-ago string."""
    if dt is None:
        return ""
    now = datetime.utcnow()
    diff = now - dt
    seconds = diff.total_seconds()

    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        mins = int(seconds / 60)
        return "{} min{} ago".format(mins, "s" if mins != 1 else "")
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return "{} hour{} ago".format(hours, "s" if hours != 1 else "")
    elif seconds < 604800:
        days = int(seconds / 86400)
        return "{} day{} ago".format(days, "s" if days != 1 else "")
    else:
        return format_datetime(dt)
