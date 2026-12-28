"""Cloudflare Python Worker 진입점."""

from workers import asgi

from app import app

Default = asgi.entrypoint(app)
