"""
Idempotent synchronization of the default Matão - SP supermarkets and their real Instagram handles.
Does not create any synthetic flyers or offers.

Usage:
    python -m app.scripts.sync_markets
"""

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.domain import Supermarket

MATAO_SUPERMARKETS = [
    {
        "name": "Amarelinha Supermercados",
        "slug": "amarelinha",
        "city": "Matão - SP",
        "instagram_handle": "@amarelinha.supermercados",
        "website_url": "https://www.grupoamarelinha.com.br",
    },
    {
        "name": "Supermercado Simoni",
        "slug": "simoni",
        "city": "Matão - SP",
        "instagram_handle": "@supermercadosimoni",
        "facebook_page": "SupermercadoSimoni",
    },
    {
        "name": "Supermercado Bom Bife",
        "slug": "bom-bife",
        "city": "Matão - SP",
        "instagram_handle": "@supermercadobombife",
    },
    {
        "name": "Paulista Supermercado",
        "slug": "paulista",
        "city": "Matão - SP",
        "instagram_handle": "@paulistasupermercadomatao",
    },
    {
        "name": "Tenda Atacado",
        "slug": "tenda",
        "city": "Matão - SP",
        "instagram_handle": "@tendaatacadooficial",
    },
]


def sync_matao_supermarkets(db: Session) -> None:
    for item in MATAO_SUPERMARKETS:
        existing = db.query(Supermarket).filter(Supermarket.slug == item["slug"]).first()
        if existing is None:
            db.add(
                Supermarket(
                    name=item["name"],
                    slug=item["slug"],
                    city=item["city"],
                    instagram_handle=item.get("instagram_handle"),
                    facebook_page=item.get("facebook_page"),
                    website_url=item.get("website_url"),
                    is_active=True,
                )
            )
        else:
            existing.city = item["city"]
            if item.get("instagram_handle"):
                existing.instagram_handle = item["instagram_handle"]
            if item.get("website_url") and not existing.website_url:
                existing.website_url = item["website_url"]
    db.commit()


def main() -> None:
    with SessionLocal() as db:
        sync_matao_supermarkets(db)
    print("Supermercados de Matão - SP sincronizados!")


if __name__ == "__main__":
    main()
