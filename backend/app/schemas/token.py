from pydantic import BaseModel


class Token(BaseModel):
    """Schema for returning JWT access token upon successful authentication."""
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """Schema for decoded JWT token payload."""
    sub: str
    role: str
    exp: int
    iat: int | None = None
