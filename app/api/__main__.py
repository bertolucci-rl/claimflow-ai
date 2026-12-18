"""Run the loopback demonstration using one Uvicorn worker."""

import uvicorn

from app.api.config import Settings
from app.api.main import create_app


def main() -> None:
    settings = Settings.from_env()
    uvicorn.run(
        create_app(settings),
        host=settings.bind,
        port=settings.port,
        workers=1,
        log_level=settings.log_level,
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=45,
    )


if __name__ == "__main__":
    main()
