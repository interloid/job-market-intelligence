from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int = Field(gt=0)
    refresh_expires_in: int = Field(gt=0)
