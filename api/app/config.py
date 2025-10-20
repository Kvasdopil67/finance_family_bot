import os

class Settings:
    TIMEZONE: str = os.getenv("TIMEZONE", "UTC")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "ff_user")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "ff_password_change_me")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "family_finance")
    DB_HOST: str = os.getenv("DB_HOST", "db")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{DB_HOST}:{DB_PORT}/{POSTGRES_DB}"
    )
    JWT_SECRET: str = os.getenv("JWT_SECRET", "change_me_super_secret_key")

settings = Settings()
