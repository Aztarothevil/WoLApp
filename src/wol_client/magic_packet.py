"""Construcción y envío de Magic Packets para Wake-on-LAN."""

import re
import socket

DEFAULT_BROADCAST_IP = "255.255.255.255"
DEFAULT_PORT = 9
_MAC_HEX_RE = re.compile(r"^[0-9a-fA-F]{12}$")


def get_local_broadcast_ip() -> str:
    """Obtiene la IP de broadcast (/24) de la interfaz local, o 255.255.255.255 si falla."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            local_ip = sock.getsockname()[0]
        parts = local_ip.split(".")
        if len(parts) == 4:
            return ".".join([*parts[:3], "255"])
    except OSError:
        pass
    return DEFAULT_BROADCAST_IP


def normalize_mac(mac_address: str) -> str:
    """Valida y normaliza una dirección MAC a 12 dígitos hexadecimales sin separadores.

    Acepta formatos comunes como ``00:11:22:33:44:55``, ``00-11-22-33-44-55``
    o ``0011.2233.4455``.
    """
    cleaned = re.sub(r"[:\-.]", "", mac_address.strip())
    if not _MAC_HEX_RE.match(cleaned):
        raise ValueError(f"Dirección MAC inválida: {mac_address!r}")
    return cleaned.lower()


def build_magic_packet(mac_address: str) -> bytes:
    """Construye un Magic Packet de 102 bytes para la dirección MAC dada."""
    normalized = normalize_mac(mac_address)
    mac_bytes = bytes.fromhex(normalized)
    return b"\xff" * 6 + mac_bytes * 16


def send_magic_packet(
    *mac_addresses: str,
    ip_address: str = DEFAULT_BROADCAST_IP,
    port: int = DEFAULT_PORT,
) -> None:
    """Envía uno o más Magic Packets por UDP broadcast.

    Args:
        *mac_addresses: Una o más direcciones MAC de destino.
        ip_address: Dirección IP de broadcast o destino.
        port: Puerto UDP de destino (normalmente 9 o 7).
    """
    if not mac_addresses:
        raise ValueError("Debe proporcionar al menos una dirección MAC.")
    if not (1 <= port <= 65535):
        raise ValueError(f"Puerto inválido: {port}")

    packets = [build_magic_packet(mac) for mac in mac_addresses]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for packet in packets:
            sock.sendto(packet, (ip_address, port))
