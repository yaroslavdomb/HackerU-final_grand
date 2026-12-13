from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from the .env file.

      - reads every field from environment variables or from the .env file
      - unknown keys are ignored 
      - missing values stops the application at startup

    Attributes:
        AUTH_SECRET_KEY:      Secret key used to sign JWT tokens.
        AUTH_ALGORITHM:       JWT signing algorithm.
        AUTH_SEC_KEY_EXP_MIN: Token lifetime in minutes.
        AUTH_DUMMY_HASH:      Dummy hash to immitate the hash calculation if there is no such user
        PG_URL:               PostgreSQL connection URL.
        PG_CONN_TIME_SEC:     PostgreSQL connection timeout, seconds.
        MONGO_URL:            MongoDB connection URL.
        MONGO_DB_NAME:        MongoDB database name.
        MONGO_SELECT_TIME_MS: MongoDB server selection timeout, ms.
        CORS_ORIGINS:         Origins allowed to call the API.
        CORS_METHODS:         HTTP methods allowed by CORS.
        CORS_HEADERS:         Request headers allowed by CORS.
        ACCESS_FAILED_ATTEMPTS_LIMIT: Number of error responses from one IP
            that triggers a temporary block.
        ACCESS_BLOCK_DURATION_SECONDS: Block duration and error counting window, seconds.
        IMPORT_MAX_FILE_SIZE_MB:    Maximum size of an imported file, MB.
        IMPORT_ALLOWED_EXTENSIONS:  File extensions accepted by import.
        IMPORT_BATCH_SIZE:          Number of rows inserted per batch on import.
        IMPORT_MAX_REPORTED_ERRORS: Maximum number of row errors returned to the client.
        EXPORT_BATCH_SIZE:          Number of rows read from the database per batch on export.
        EXPORT_FILE_NAME:           File name offered to the client on export.
        ADMIN_USERNAME:       Username of the default admin.
        ADMIN_PASSWORD:       Password of the default admin, used only on its creation.
        ADMIN_EMAIL:          Email of the default admin.
        ADMIN_PHONE:          Phone of the default admin.
    """

    AUTH_SECRET_KEY: str
    AUTH_ALGORITHM: str
    AUTH_SEC_KEY_EXP_MIN: int
    AUTH_DUMMY_HASH: str
    
    PG_URL: str
    PG_CONN_TIME_SEC: int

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

    ADMIN_USERNAME: str
    ADMIN_PASSWORD: str
    ADMIN_EMAIL: str
    ADMIN_PHONE: str


    # extra="ignore" = what to do with additional fields that are not defined above
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()