from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str
    action: str


class ErrorResponse(BaseModel):
    error: ErrorBody
