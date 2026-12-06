# WoLApp - Cliente Wake-on-LAN en Python

Cliente sencillo y sin dependencias externas para enviar **Magic Packets** (Wake-on-LAN) por red local o subred.

## Estructura del proyecto

```text
WoLApp/
├── pyproject.toml
├── README.md
├── .gitignore
├── src/
│   └── wol_client/
│       ├── __init__.py
│       ├── cli.py
│       ├── devices.py
│       ├── gui.py
│       └── magic_packet.py
└── tests/
    └── test_magic_packet.py
```

## Instalación en modo desarrollo

```powershell
pip install -e .
```

## Uso desde la línea de comandos

```powershell
# Usando el comando instalado
wol 00:11:22:33:44:55

# Especificando IP de broadcast y puerto
wol 00-11-22-33-44-55 --ip 192.168.1.255 --port 9

# O ejecutando el módulo directamente sin instalar
$env:PYTHONPATH = "src"
python -m wol_client.cli 00:11:22:33:44:55
```

## Pruebas

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## Generar ejecutable

python -m PyInstaller --onefile --windowed --name WoLApp --paths src src/wol_client/gui.py
