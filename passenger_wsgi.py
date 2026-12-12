"""
Entry point for cPanel's "Setup Python App" (Phusion Passenger).
In cPanel, set the Application startup file to passenger_wsgi.py
and the Application Entry point to application.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "adehye.settings")

from adehye.wsgi import application  # noqa: E402,F401
