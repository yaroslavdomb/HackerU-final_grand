from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    AUTH_SECRET_KEY: str
    AUTH_ALGORITHM: str
    AUTH_SEC_KEY_EXP_MIN: int
    AUTH_DUMMY_HASH: str
    
    POSTGRE_URL: str

    MONGO_URL: str
    MONGO_DB_NAME: str
    MONGO_SELECT_TIME_MS: int
    
    CORS_ORIGINS: list[str]
    CORS_METHODS: list[str]
    CORS_HEADERS: list[str]
    
    ACCESS_FAILED_ATTEMPTS_LIMIT: int
    ACCESS_BLOCK_DURATION_SECONDS: int

    IMPORT_MAX_FILE_SIZE_MB: int
    IMPORT_ALLOWED_EXTENSIONS: list[str]
    IMPORT_BATCH_SIZE: int
    IMPORT_MAX_REPORTED_ERRORS: int

    EXPORT_BATCH_SIZE: int
    EXPORT_FILE_NAME: str


    # extra="ignore" = what to do with additional fields that are not defined above
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()