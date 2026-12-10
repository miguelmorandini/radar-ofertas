from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(slots=True)
class IngestionImage:
    page_number: int
    image_bytes: bytes | None = None
    image_url: str | None = None
    mime_type: str = "image/jpeg"


@dataclass(slots=True)
class IngestionPost:
    supermarket_id: int
    supermarket_name: str
    source_type: str
    source_post_id: str
    source_url: str | None = None
    caption: str | None = None
    posted_at: datetime | None = None
    images: list[IngestionImage] = field(default_factory=list)


class IngestionAdapter(Protocol):
    adapter_name: str

    async def fetch_recent_posts(
        self,
        supermarket_id: int,
        supermarket_name: str,
        instagram_handle: str | None,
        facebook_page: str | None,
        website_url: str | None,
        limit: int = 5,
    ) -> list[IngestionPost]:
        ...
