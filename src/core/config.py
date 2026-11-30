from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    AUTH_SECRET_KEY: str
    AUTH_ALGORITHM: str
    AUTH_SEC_KEY_EXP_MIN: int
    POSTGRE_URL: str

    # extra="ignore" = what to do with additional fields that are not defined above
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()