"""Environment-variable driven configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    host: str = "127.0.0.1"
    port: int = 8000
    device_adapter: str = "simulated"  # "simulated" or "modbus"
    unit_id: str = "pbr-wiley-001"
    api_token: str = "dev-token-change-me"
    sensor_interval_sec: float = 1.0
    heartbeat_interval_sec: float = 2.0
    max_sse_clients: int = 20
    dry_run: bool = False
    log_level: str = "info"
    data_dir: str = "data"

    model_config = {"env_prefix": "ALBON_"}


settings = Settings()
