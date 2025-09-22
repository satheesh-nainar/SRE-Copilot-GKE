
from pydantic import BaseModel
import os

class Settings(BaseModel):
    database_url: str = os.getenv("DATABASE_URL", "postgresql://copilot:copilot@localhost:5432/copilot")
    nats_url: str = os.getenv("NATS_URL", "nats://127.0.0.1:4222")
    otlp_endpoint: str = os.getenv("OTLP_ENDPOINT", "")

settings = Settings()
