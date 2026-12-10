import uuid
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image

from app.core.config import get_settings


class FlyerImageStorage:
    """Persists flyer images to local storage so expiring CDN URLs do not break audits."""

    def __init__(self, base_dir: Path | None = None) -> None:
        settings = get_settings()
        self.base_dir = base_dir or settings.STORAGE_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)

    async def save_image(
        self,
        supermarket_slug: str,
        image_bytes: bytes | None = None,
        image_url: str | None = None,
    ) -> tuple[str, bytes, int | None, int | None]:
        raw_bytes = image_bytes
        if raw_bytes is None and image_url:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                )
            }
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True, headers=headers) as client:
                resp = await client.get(image_url)
                resp.raise_for_status()
                raw_bytes = resp.content

        if not raw_bytes:
            raise ValueError("Nenhuma imagem fornecida (bytes ou URL).")

        width: int | None = None
        height: int | None = None
        ext = "jpg"
        try:
            with Image.open(BytesIO(raw_bytes)) as img:
                width, height = img.size
                fmt = (img.format or "JPEG").lower()
                ext = "png" if fmt == "png" else "jpg"
        except Exception:
            pass

        market_dir = self.base_dir / supermarket_slug
        market_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{datetime.now(UTC).strftime('%Y%m%d')}_{uuid.uuid4().hex[:10]}.{ext}"
        target_path = market_dir / filename
        target_path.write_bytes(raw_bytes)

        rel_path = f"{supermarket_slug}/{filename}"
        return rel_path, raw_bytes, width, height
