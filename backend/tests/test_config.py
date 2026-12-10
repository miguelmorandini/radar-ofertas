from app.core.config import Settings


def test_settings_accepts_wildcard_and_csv_cors(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "*")
    s1 = Settings()
    assert s1.CORS_ORIGINS == ["*"]

    monkeypatch.setenv("CORS_ORIGINS", "https://a.vercel.app, https://b.vercel.app")
    s2 = Settings()
    assert s2.CORS_ORIGINS == ["https://a.vercel.app", "https://b.vercel.app"]

    monkeypatch.setenv("CORS_ORIGINS", '["https://c.vercel.app"]')
    s3 = Settings()
    assert s3.CORS_ORIGINS == ["https://c.vercel.app"]


def test_settings_normalizes_neon_database_url(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@host.neon.tech/db?sslmode=require")
    s1 = Settings()
    assert s1.DATABASE_URL == "postgresql+psycopg://user:pass@host.neon.tech/db?sslmode=require"

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host.neon.tech/db")
    s2 = Settings()
    assert s2.DATABASE_URL == "postgresql+psycopg://user:pass@host.neon.tech/db"


def test_gemini_schema_serialization() -> None:
    from google.genai import _transformers as t

    from app.schemas.extraction import FlyerBatchExtraction

    schema = t.t_schema(None, FlyerBatchExtraction)
    assert "offers" in schema.properties
