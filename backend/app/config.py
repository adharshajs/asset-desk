import os


class Settings:
    """All configuration comes from environment variables."""

    def __init__(self) -> None:
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./assets.db")
        self.data_path = os.getenv("DATA_PATH", "../data/devices.csv")
        self.llm_mode = os.getenv("LLM_MODE", "mock").lower()  # mock | gemini
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        self.llm_timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "15"))


def get_settings() -> Settings:
    return Settings()
