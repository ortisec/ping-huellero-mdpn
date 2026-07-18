import asyncio
import logging
import traceback
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from zk import const

from app.schemas import Attendance, DeviceInfo, HealthResponse, User
from app.zk_client import (
    ZKTecoClient,
    ZKTecoConnectionError,
    ZKTecoError,
    ZKTecoTimeoutError,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="ZKTeco Attendance API",
    description="API para extraer datos de dispositivos de asistencia ZKTeco",
    version="1.0.0",
)


@app.exception_handler(ZKTecoConnectionError)
async def connection_error_handler(request: Request, exc: ZKTecoConnectionError):
    logger.error("Connection error: %s", exc)
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(ZKTecoTimeoutError)
async def timeout_error_handler(request: Request, exc: ZKTecoTimeoutError):
    logger.error("Timeout error: %s", exc)
    return JSONResponse(status_code=504, content={"detail": str(exc)})


@app.exception_handler(ZKTecoError)
async def zkteco_error_handler(request: Request, exc: ZKTecoError):
    logger.error("ZKTeco error: %s", exc)
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.error("Unhandled error: %s\n%s", exc, traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={"detail": f"Error interno del servidor: {exc}"},
    )

DEFAULT_IP = "192.168.18.202"
DEFAULT_PORT = 4370
DEFAULT_PASSWORD = 0
DEFAULT_TIMEOUT = 10

PRIVILEGE_MAP = {
    const.USER_DEFAULT: "user",
    const.USER_ADMIN: "admin",
    const.USER_ENROLLER: "enroller",
    const.USER_MANAGER: "manager",
}


async def _run_in_thread(fn, *args, **kwargs):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: fn(*args, **kwargs))


def _fetch_device_info(ip: str, port: int, password: int, timeout: int) -> DeviceInfo:
    client = ZKTecoClient(ip, port, password, timeout)
    with client as conn:
        try:
            face_version = str(conn.get_face_version())
        except Exception:
            face_version = None
        return DeviceInfo(
            firmware_version=conn.get_firmware_version(),
            serial_number=conn.get_serialnumber(),
            platform=conn.get_platform(),
            device_name=conn.get_device_name(),
            face_version=face_version,
            fp_version=str(conn.get_fp_version()),
        )


def _fetch_users(ip: str, port: int, password: int, timeout: int) -> list[User]:
    client = ZKTecoClient(ip, port, password, timeout)
    with client as conn:
        users = conn.get_users()
        privilege_default = str(const.USER_DEFAULT)
        return [
            User(
                uid=user.uid,
                name=user.name,
                privilege=PRIVILEGE_MAP.get(
                    getattr(user, "privilege", privilege_default),
                    str(getattr(user, "privilege", privilege_default)),
                ),
                password=user.password,
                group_id=int(user.group_id) if user.group_id else 0,
                user_id=user.user_id,
            )
            for user in users
        ]


def _fetch_attendance(
    ip: str,
    port: int,
    password: int,
    timeout: int,
    date_from: Optional[str],
    date_to: Optional[str],
) -> list[Attendance]:
    client = ZKTecoClient(ip, port, password, timeout)
    with client as conn:
        records = conn.get_attendance()

    parsed_from = None
    parsed_to = None
    if date_from:
        parsed_from = datetime.strptime(date_from, "%Y-%m-%d")
    if date_to:
        parsed_to = datetime.strptime(date_to, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59
        )

    result = []
    for record in records:
        if parsed_from and record.timestamp < parsed_from:
            continue
        if parsed_to and record.timestamp > parsed_to:
            continue
        result.append(
            Attendance(
                user_id=record.user_id,
                timestamp=record.timestamp,
                status=record.status,
                punch=record.punch,
            )
        )
    return result


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health():
    return HealthResponse()


@app.get("/api/v1/device/info", response_model=DeviceInfo, tags=["device"])
async def get_device_info(
    ip: str = Query(DEFAULT_IP, description="IP del dispositivo ZKTeco"),
    port: int = Query(DEFAULT_PORT, description="Puerto del dispositivo"),
    password: int = Query(DEFAULT_PASSWORD, description="Contraseña del dispositivo"),
    timeout: int = Query(DEFAULT_TIMEOUT, description="Timeout de conexión en segundos"),
):
    return await _run_in_thread(_fetch_device_info, ip, port, password, timeout)


@app.get("/api/v1/device/users", response_model=list[User], tags=["device"])
async def get_users(
    ip: str = Query(DEFAULT_IP, description="IP del dispositivo ZKTeco"),
    port: int = Query(DEFAULT_PORT, description="Puerto del dispositivo"),
    password: int = Query(DEFAULT_PASSWORD, description="Contraseña del dispositivo"),
    timeout: int = Query(DEFAULT_TIMEOUT, description="Timeout de conexión en segundos"),
):
    return await _run_in_thread(_fetch_users, ip, port, password, timeout)


@app.get("/api/v1/device/attendance", response_model=list[Attendance], tags=["device"])
async def get_attendance(
    ip: str = Query(DEFAULT_IP, description="IP del dispositivo ZKTeco"),
    port: int = Query(DEFAULT_PORT, description="Puerto del dispositivo"),
    password: int = Query(DEFAULT_PASSWORD, description="Contraseña del dispositivo"),
    timeout: int = Query(DEFAULT_TIMEOUT, description="Timeout de conexión en segundos"),
    date_from: Optional[str] = Query(None, description="Filtro desde (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="Filtro hasta (YYYY-MM-DD)"),
):
    try:
        return await _run_in_thread(
            _fetch_attendance, ip, port, password, timeout, date_from, date_to
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Formato de fecha inválido: {e}")
