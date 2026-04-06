"""Application configuration with environment-based overrides."""

from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    app_name: str = "Adaptive Execution Agent"
    app_version: str = "1.0.0"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Storage
    storage_dir: Path = Path(__file__).resolve().parent.parent.parent / "app" / "storage"
    runs_dir: Path = storage_dir / "runs"
    scenarios_dir: Path = storage_dir / "scenarios"

    # Simulation defaults
    default_tick_interval_ms: int = 50
    max_simulation_steps: int = 10000

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    model_config = {"env_prefix": "AEA_"}


settings = Settings()
