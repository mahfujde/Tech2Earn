"""
Tech2Earn v3.0 — Passenger WSGI Entry Point
For Hostinger / cPanel shared hosting with Phusion Passenger.
"""

import os
import sys

# Add project directory to path
project_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_dir)

# Set environment
os.environ.setdefault("FLASK_ENV", "production")

from app import create_app

application = create_app()
