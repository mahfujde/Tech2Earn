"""
Tech2Earn v3.0 — Extensions
Singleton initialization for db, login_manager, cache, migrate.
Avoids circular imports by initializing here and binding to app in app.py.
"""

from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_caching import Cache
from flask_migrate import Migrate

db = SQLAlchemy()
login_manager = LoginManager()
cache = Cache()
migrate = Migrate()

login_manager.login_view = "admin_login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"
