"""ASGI entry point. Business services must not import this module."""
from .bootstrap.application import create_app

app = create_app()
