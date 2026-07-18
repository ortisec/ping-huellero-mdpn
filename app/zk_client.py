import logging
import socket

from zk import ZK
from zk.exception import ZKNetworkError

logger = logging.getLogger(__name__)


class ZKTecoConnectionError(Exception):
    pass


class ZKTecoTimeoutError(Exception):
    pass


class ZKTecoError(Exception):
    pass


class ZKTecoClient:
    def __init__(self, ip: str, port: int = 4370, password: int = 0, timeout: int = 10):
        self.ip = ip
        self.port = port
        self.password = password
        self.timeout = timeout
        self._zk = ZK(ip, port=port, timeout=timeout, password=password, ommit_ping=True)
        self._conn = None

    def connect(self):
        try:
            self._conn = self._zk.connect()
            self._conn.disable_device()
            logger.info("Connected to %s:%s", self.ip, self.port)
            return self._conn
        except socket.timeout as e:
            raise ZKTecoTimeoutError(
                f"Timeout conectando a {self.ip}:{self.port} después de {self.timeout}s"
            ) from e
        except (ConnectionRefusedError, OSError) as e:
            raise ZKTecoConnectionError(
                f"No se pudo conectar a {self.ip}:{self.port} - {e}"
            ) from e
        except ZKNetworkError as e:
            raise ZKTecoConnectionError(
                f"No se puede alcanzar {self.ip}:{self.port} - el host responde ping pero pyzk no puede conectar (ICMP bloqueado en el contenedor)"
            ) from e
        except Exception as e:
            raise ZKTecoError(
                f"Error inesperado conectando a {self.ip}:{self.port} - {e}"
            ) from e

    def disconnect(self):
        if self._conn is None:
            return
        try:
            self._conn.enable_device()
        except Exception as e:
            logger.warning("No se pudo re-activar el dispositivo %s: %s", self.ip, e)
        try:
            self._conn.disconnect()
            logger.info("Disconnected from %s:%s", self.ip, self.port)
        except Exception as e:
            logger.warning("No se pudo desconectar de %s: %s", self.ip, e)
        self._conn = None

    def __enter__(self):
        return self.connect()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
        return False
