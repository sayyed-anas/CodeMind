"""Vercel entry point. Local development continues to use python run.py."""
import os

os.environ["CODEMIND_SERVERLESS"] = "1"
os.environ["COOKIE_SECURE"] = "1"

from backend.main import app as app
