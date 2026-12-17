"""HTTP-слой: режим webhook и health-check для оркестратора."""

from socialscore.web.app import build_app
from socialscore.web.runner import serve

__all__ = ["build_app", "serve"]
