"""Gestión de dispositivos guardados y comprobación de estado (despierto/dormido)."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import platform
import re
import socket
import subprocess
from typing import List

from .magic_packet import DEFAULT_BROADCAST_IP, DEFAULT_PORT, get_local_broadcast_ip, normalize_mac


DEFAULT_DEVICES_FILE = Path.home() / ".wol_client" / "devices.json"


@dataclass
class Device:
    """Representa un PC configurado para Wake-on-LAN."""

    name: str
    mac: str
    ip: str = ""
    broadcast_ip: str = DEFAULT_BROADCAST_IP
    port: int = DEFAULT_PORT

    def __post_init__(self) -> None:
        self.mac = normalize_mac(self.mac)
        self.name = self.name.strip()
        self.ip = self.ip.strip()
        self.broadcast_ip = self.broadcast_ip.strip() or DEFAULT_BROADCAST_IP
        if not self.name:
            raise ValueError("El nombre del equipo no puede estar vacío.")
        if not (1 <= self.port <= 65535):
            raise ValueError(f"Puerto inválido: {self.port}")


def load_devices(path: Path = DEFAULT_DEVICES_FILE) -> List[Device]:
    """Carga la lista de dispositivos desde un archivo JSON."""
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Device(**item) for item in raw]


def save_devices(devices: List[Device], path: Path = DEFAULT_DEVICES_FILE) -> None:
    """Guarda la lista de dispositivos en un archivo JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [asdict(device) for device in devices]
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def is_device_awake(ip: str, timeout_ms: int = 800) -> bool:
    """Comprueba si un equipo responde a ping.

    Si no tiene IP configurada, asume que está dormido (False).
    """
    if not ip:
        return False

    system = platform.system().lower()
    if system == "windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout_ms), ip]
    else:
        timeout_sec = max(1, round(timeout_ms / 1000))
        cmd = ["ping", "-c", "1", "-W", str(timeout_sec), ip]

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if system == "windows" else 0

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
            check=False,
        )
        return result.returncode == 0
    except OSError:
        return False


@dataclass
class DiscoveredDevice:
    """Equipo detectado en la red local."""

    ip: str
    mac: str
    hostname: str = ""


_ARP_LINE_RE = re.compile(
    r"(\d{1,3}(?:\.\d{1,3}){3})\s+([0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5})"
)


def parse_arp_output(output: str) -> List[DiscoveredDevice]:
    """Extrae pares IP/MAC válidos de la salida de `arp -a`."""
    found: List[DiscoveredDevice] = []
    seen_macs = set()

    for line in output.splitlines():
        match = _ARP_LINE_RE.search(line)
        if not match:
            continue
        ip, raw_mac = match.group(1), match.group(2)
        mac = normalize_mac(raw_mac)
        if mac == "ffffffffffff" or mac.startswith(("01005e", "3333")):
            continue
        if mac in seen_macs:
            continue
        seen_macs.add(mac)
        found.append(DiscoveredDevice(ip=ip, mac=mac))

    return found


def scan_network() -> List[DiscoveredDevice]:
    """Escanea la subred local (/24) y devuelve los equipos visibles en ARP."""
    broadcast_ip = get_local_broadcast_ip()
    parts = broadcast_ip.split(".")
    if len(parts) == 4 and broadcast_ip != DEFAULT_BROADCAST_IP:
        prefix = ".".join(parts[:3])
        targets = [f"{prefix}.{i}" for i in range(1, 255)]
        with ThreadPoolExecutor(max_workers=64) as pool:
            list(pool.map(lambda ip: is_device_awake(ip, timeout_ms=250), targets))

    creationflags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if platform.system().lower() == "windows"
        else 0
    )
    try:
        arp_out = subprocess.check_output(
            ["arp", "-a"],
            text=True,
            encoding="utf-8",
            errors="ignore",
            creationflags=creationflags,
        )
    except OSError:
        return []

    devices = parse_arp_output(arp_out)
    for dev in devices:
        try:
            dev.hostname = socket.gethostbyaddr(dev.ip)[0]
        except OSError:
            dev.hostname = ""
    return devices
