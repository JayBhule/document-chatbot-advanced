from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    qdrant: bool
    redis: bool = False
    version: str = "1.0.0"
