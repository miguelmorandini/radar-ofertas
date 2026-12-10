from datetime import UTC, datetime

import httpx

from app.core.config import get_settings
from app.services.ingestion.base import IngestionImage, IngestionPost


class ApifyInstagramAdapter:
    """Fetches recent posts from Instagram profiles via Apify managed scraper."""

    adapter_name = "apify_instagram"

    def __init__(self, token: str | None = None, actor_id: str | None = None) -> None:
        settings = get_settings()
        self.token = token if token is not None else settings.APIFY_TOKEN
        self.actor_id = actor_id or settings.APIFY_INSTAGRAM_ACTOR

    async def fetch_recent_posts(
        self,
        supermarket_id: int,
        supermarket_name: str,
        instagram_handle: str | None,
        facebook_page: str | None = None,
        website_url: str | None = None,
        limit: int = 5,
    ) -> list[IngestionPost]:
        if not self.token or not instagram_handle:
            return []

        clean_handle = instagram_handle.lstrip("@").strip()
        endpoint = (
            f"https://api.apify.com/v2/acts/{self.actor_id}/run-sync-get-dataset-items"
        )
        payload = {
            "username": [clean_handle],
            "resultsLimit": limit,
        }

        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                endpoint,
                params={"token": self.token},
                json=payload,
            )
            resp.raise_for_status()
            items = resp.json()

        posts: list[IngestionPost] = []
        for item in items:
            post_id = str(item.get("id") or item.get("shortCode") or item.get("url") or "")
            if not post_id:
                continue

            # Ignore pure videos/reels unless images are explicitly attached
            if item.get("type") == "Video" and not item.get("images"):
                continue

            image_urls: list[str] = []
            child_posts = item.get("childPosts") or []
            if child_posts:
                for child in child_posts:
                    url = child.get("displayUrl")
                    if url:
                        image_urls.append(url)
            elif item.get("images"):
                image_urls.extend([u for u in item["images"] if isinstance(u, str)])
            elif item.get("displayUrl"):
                image_urls.append(item["displayUrl"])

            if not image_urls:
                continue

            posted_at: datetime | None = None
            raw_ts = item.get("timestamp")
            if isinstance(raw_ts, str):
                try:
                    posted_at = datetime.fromisoformat(raw_ts)
                except ValueError:
                    posted_at = datetime.now(UTC)

            posts.append(
                IngestionPost(
                    supermarket_id=supermarket_id,
                    supermarket_name=supermarket_name,
                    source_type="apify_ig",
                    source_post_id=post_id,
                    source_url=item.get("url"),
                    caption=item.get("caption"),
                    posted_at=posted_at or datetime.now(UTC),
                    images=[
                        IngestionImage(page_number=idx + 1, image_url=url)
                        for idx, url in enumerate(image_urls)
                    ],
                )
            )
        return posts
