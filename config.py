import os
from dataclasses import dataclass, field


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


@dataclass
class Settings:
    BASE_DIR: str = field(default_factory=lambda: os.path.dirname(os.path.abspath(__file__)))

    OLLAMA_URL: str = field(default_factory=lambda: os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate"))
    OLLAMA_MODEL: str = field(default_factory=lambda: os.environ.get("OLLAMA_MODEL", "phi3:mini"))

    DATA_DIR: str = field(default_factory=lambda: os.environ.get("SHRUTI_DATA_DIR", "data"))
    PROFILE_FILENAME: str = field(default_factory=lambda: os.environ.get("PROFILE_FILENAME", "user_profile.enc"))
    LOG_FILENAME: str = field(default_factory=lambda: os.environ.get("LOG_FILENAME", "logs.enc"))
    EXPORT_FILENAME: str = field(default_factory=lambda: os.environ.get("EXPORT_FILENAME", "export_summary.json"))

    SESSION_SECRET_KEY: str = field(default_factory=lambda: os.environ.get("SESSION_SECRET_KEY", ""))
    HOST: str = field(default_factory=lambda: os.environ.get("HOST", "0.0.0.0"))
    PORT: int = field(default_factory=lambda: _env_int("PORT", 5000))
    FLASK_DEBUG: bool = field(default_factory=lambda: _env_bool("FLASK_DEBUG", False))
    SESSION_COOKIE_SECURE: bool = field(default_factory=lambda: _env_bool("SESSION_COOKIE_SECURE", False))

    # Security
    ENCRYPTION_ENABLED: bool = True
    KDF_ITERATIONS: int = 310_000  # PBKDF2 iterations

    # Response policy
    ONE_SAFE_QUESTION_MAX: int = 1
    CORE_PERSONALITY: str = "warm_calm_consistent"

    # Memory policy
    DECAY_HALF_LIFE_DAYS: int = 45
    MIN_MEMORY_STRENGTH: float = 0.25
    MAX_MEMORY_STRENGTH: float = 6.0

    # Reflection
    REFLECTION_PROMPTS: tuple = (
        "One small win from today?",
        "One thing that drained you today?"
    )

    PROFILE_PATH: str = field(init=False)
    LOG_PATH: str = field(init=False)
    EXPORT_PATH: str = field(init=False)

    def __post_init__(self):
        if not os.path.isabs(self.DATA_DIR):
            self.DATA_DIR = os.path.join(self.BASE_DIR, self.DATA_DIR)

        self.PROFILE_PATH = os.path.join(self.DATA_DIR, self.PROFILE_FILENAME)
        self.LOG_PATH = os.path.join(self.DATA_DIR, self.LOG_FILENAME)
        self.EXPORT_PATH = os.path.join(self.DATA_DIR, self.EXPORT_FILENAME)


settings = Settings()
