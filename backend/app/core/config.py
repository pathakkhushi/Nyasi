from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://nyasi:nyasi@localhost:5432/nyasi"
    jwt_secret: str = "nyasi-local-development-secret-replace-via-env-32-chars"
    frontend_origin: str = "http://localhost:5173"
    evidence_dir: str = "./evidence"

settings = Settings()
