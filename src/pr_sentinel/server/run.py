"""Production server entry point.

Exposed as the ``pr-sentinel-server`` console script and used as the container
CMD. Honors the ``PORT`` and ``HOST`` environment variables that PaaS providers
(Render, Railway, Fly, Heroku) inject, defaulting to ``0.0.0.0:8000``.
"""

from __future__ import annotations

import os


def main() -> None:
    try:
        import uvicorn
    except ModuleNotFoundError as exc:  # pragma: no cover - guidance only
        raise SystemExit(
            'The server requires the "server" extra: pip install "pr-sentinel[server]"'
        ) from exc

    # Bind all interfaces — required inside a container.
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("pr_sentinel.server.main:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
