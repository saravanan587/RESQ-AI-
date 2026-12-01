"""Application configuration using Pydantic Settings and environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Centralized, environment-driven configuration for RESQ-AI."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "RESQ-AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8080

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"

    database_path: Path = BASE_DIR / "storage" / "resq_ai.db"
    upload_dir: Path = BASE_DIR / "storage" / "uploads"
    output_dir: Path = BASE_DIR / "storage" / "outputs"
    sample_data_dir: Path = BASE_DIR / "data" / "samples"
    frontend_dist_dir: Path = PROJECT_ROOT / "frontend" / "dist"

    max_image_size_mb: int = Field(default=20, ge=1, le=200)
    max_video_size_mb: int = Field(default=100, ge=1, le=500)
    max_batch_files: int = Field(default=10, ge=1, le=50)

    yolo_model_name: str = "yolov8n.pt"
    yolo_confidence_threshold: float = Field(default=0.25, ge=0.05, le=0.95)
    max_image_dimension: int = Field(default=1280, ge=320, le=4096)
    video_frame_sample_fps: float = Field(default=2.0, ge=0.2, le=30.0)
    video_max_frames: int = Field(default=120, ge=5, le=1000)
    enable_model_preload: bool = True

    risk_weight_people: float = Field(default=0.30, ge=0.0, le=1.0)
    risk_weight_damage: float = Field(default=0.25, ge=0.0, le=1.0)
    risk_weight_flood: float = Field(default=0.20, ge=0.0, le=1.0)
    risk_weight_road_access: float = Field(default=0.15, ge=0.0, le=1.0)
    risk_weight_facility_proximity: float = Field(default=0.10, ge=0.0, le=1.0)

    sentinel_client_id: str = ""
    sentinel_client_secret: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins safely."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_image_bytes(self) -> int:
        return self.max_image_size_mb * 1024 * 1024

    @property
    def max_video_bytes(self) -> int:
        return self.max_video_size_mb * 1024 * 1024

    def ensure_directories(self) -> None:
        """Create required storage directories safely."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.sample_data_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached singleton settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
