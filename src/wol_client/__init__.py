"""Cliente Wake-on-LAN (WoL) para enviar magic packets."""

from .magic_packet import build_magic_packet, normalize_mac, send_magic_packet

__all__ = ["build_magic_packet", "normalize_mac", "send_magic_packet"]
__version__ = "0.1.0"
