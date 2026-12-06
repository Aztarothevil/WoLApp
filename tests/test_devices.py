"""Pruebas unitarias para la gestión de dispositivos."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from wol_client.devices import (
    Device,
    DiscoveredDevice,
    is_device_awake,
    load_devices,
    parse_arp_output,
    save_devices,
)


class TestDevices(unittest.TestCase):
    def test_device_normalizes_mac(self) -> None:
        dev = Device(name="PC Oficina", mac="00-11-22-33-44-55", ip="192.168.1.50")
        self.assertEqual(dev.mac, "001122334455")

    def test_save_and_load_devices(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "devices.json"
            devices = [Device(name="NAS", mac="aa:bb:cc:dd:ee:ff", ip="192.168.1.10")]
            save_devices(devices, path)
            loaded = load_devices(path)
            self.assertEqual(loaded, devices)

    @patch("wol_client.devices.subprocess.run")
    def test_is_device_awake_uses_ping(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0)
        self.assertTrue(is_device_awake("192.168.1.10"))

        mock_run.return_value = MagicMock(returncode=1)
        self.assertFalse(is_device_awake("192.168.1.10"))

    def test_is_device_awake_empty_ip_returns_false(self) -> None:
        self.assertFalse(is_device_awake(""))

    def test_parse_arp_output_filters_broadcast_and_multicast(self) -> None:
        sample = (
            "Interface: 192.168.0.10 --- 0x5\n"
            "  Internet Address      Physical Address      Type\n"
            "  192.168.0.1           aa-bb-cc-dd-ee-ff     dynamic\n"
            "  192.168.0.255         ff-ff-ff-ff-ff-ff     static\n"
            "  224.0.0.22            01-00-5e-00-00-16     static\n"
        )
        parsed = parse_arp_output(sample)
        self.assertEqual(parsed, [DiscoveredDevice(ip="192.168.0.1", mac="aabbccddeeff")])


if __name__ == "__main__":
    unittest.main()
