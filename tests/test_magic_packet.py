"""Pruebas unitarias para el cliente Wake-on-LAN."""

import unittest
from unittest.mock import MagicMock, patch

from wol_client.cli import main
from wol_client.magic_packet import build_magic_packet, normalize_mac, send_magic_packet


class TestMagicPacket(unittest.TestCase):
    def test_normalize_mac_accepts_common_formats(self) -> None:
        self.assertEqual(normalize_mac("00:11:22:33:44:55"), "001122334455")
        self.assertEqual(normalize_mac("00-11-22-33-44-55"), "001122334455")
        self.assertEqual(normalize_mac("0011.2233.4455"), "001122334455")
        self.assertEqual(normalize_mac("AABBCCDDEEFF"), "aabbccddeeff")

    def test_normalize_mac_rejects_invalid(self) -> None:
        with self.assertRaises(ValueError):
            normalize_mac("00:11:22:33:44")
        with self.assertRaises(ValueError):
            normalize_mac("ZZ:11:22:33:44:55")

    def test_build_magic_packet_structure(self) -> None:
        packet = build_magic_packet("00:11:22:33:44:55")
        self.assertEqual(len(packet), 102)
        self.assertEqual(packet[:6], b"\xff" * 6)
        self.assertEqual(packet[6:], bytes.fromhex("001122334455") * 16)

    @patch("wol_client.magic_packet.socket.socket")
    def test_send_magic_packet_sends_udp_broadcast(self, mock_socket_cls: MagicMock) -> None:
        mock_sock = MagicMock()
        mock_socket_cls.return_value.__enter__.return_value = mock_sock

        send_magic_packet("00:11:22:33:44:55", ip_address="192.168.1.255", port=9)

        mock_sock.sendto.assert_called_once()
        payload, target = mock_sock.sendto.call_args[0]
        self.assertEqual(len(payload), 102)
        self.assertEqual(target, ("192.168.1.255", 9))

    def test_cli_invalid_mac_returns_nonzero(self) -> None:
        exit_code = main(["invalid-mac"])
        self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()
