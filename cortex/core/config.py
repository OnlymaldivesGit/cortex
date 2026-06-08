from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    GITHUB_TOKEN: str = ""
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    NEWS_API_KEY: str = ""
    BING_SEARCH_API_KEY: str = ""
    LANGSMITH_API_KEY: str = ""
    UPSTASH_REDIS_URL: str = ""
    UPSTASH_REDIS_TOKEN: str = ""
    UPSTASH_REDIS_CELERY_URL: str = ""
    DATABASE_URL: str = "postgresql+asyncpg://cortex:cortex@localhost:5432/cortex"
    LANGCHAIN_TRACING_V2: bool = True
    LANGCHAIN_PROJECT: str = "cortex"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
