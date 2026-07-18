from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"


class DeviceInfo(BaseModel):
    firmware_version: str
    serial_number: str
    platform: str
    device_name: str
    face_version: Optional[str] = None
    fp_version: str


class User(BaseModel):
    uid: int
    name: str
    privilege: str
    password: str
    group_id: int
    user_id: str


class Attendance(BaseModel):
    user_id: str
    timestamp: datetime
    status: int
    punch: int


class ErrorResponse(BaseModel):
    detail: str
