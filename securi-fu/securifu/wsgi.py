"""The entry point for a WSGI server."""

from .academy import Academy
from .config import Config
from .web import Site

app = Site(Academy(Config.read()))
