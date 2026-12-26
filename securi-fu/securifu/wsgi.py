"""The entry point for a WSGI server."""

from .academy import Academy
from .config import Config
from .web import Site, warm

academy = Academy(Config.read())
app = Site(academy)
warm(academy)
