"""Interfaz de línea de comandos para el cliente Wake-on-LAN."""

import argparse
import sys
from typing import Sequence

from .magic_packet import DEFAULT_BROADCAST_IP, DEFAULT_PORT, send_magic_packet


def build_parser() -> argparse.ArgumentParser:
    """Crea el parser de argumentos de la CLI."""
    parser = argparse.ArgumentParser(
        prog="wol",
        description="Envía Magic Packets (Wake-on-LAN) a una o más direcciones MAC.",
    )
    parser.add_argument(
        "macs",
        nargs="+",
        metavar="MAC",
        help="Dirección(es) MAC de destino (ej. 00:11:22:33:44:55).",
    )
    parser.add_argument(
        "-i",
        "--ip",
        default=DEFAULT_BROADCAST_IP,
        help=f"Dirección IP de broadcast o destino (por defecto: {DEFAULT_BROADCAST_IP}).",
    )
    parser.add_argument(
        "-p",
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Puerto UDP de destino (por defecto: {DEFAULT_PORT}).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada principal de la CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        send_magic_packet(*args.macs, ip_address=args.ip, port=args.port)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Error de red al enviar el paquete: {exc}", file=sys.stderr)
        return 1

    print(
        f"Magic packet enviado a {', '.join(args.macs)} "
        f"({args.ip}:{args.port})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
