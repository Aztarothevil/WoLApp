"""Interfaz gráfica (Tkinter) para ver PCs dormidos y despertarlos con un clic."""

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict

from wol_client.devices import (
    Device,
    DiscoveredDevice,
    is_device_awake,
    load_devices,
    save_devices,
    scan_network,
)
from wol_client.magic_packet import DEFAULT_PORT, get_local_broadcast_ip, send_magic_packet


class AddDeviceDialog(tk.Toplevel):
    """Diálogo modal para agregar un nuevo PC."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.title("Agregar PC")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.result: Device | None = None

        frame = ttk.Frame(self, padding=14)
        frame.grid(sticky="nsew")

        fields = [
            ("Nombre:", "name", ""),
            ("Dirección MAC:", "mac", ""),
            ("IP del equipo (opcional, para ver estado):", "ip", ""),
            ("IP Broadcast:", "broadcast_ip", get_local_broadcast_ip()),
            ("Puerto UDP:", "port", str(DEFAULT_PORT)),
        ]
        self._vars: Dict[str, tk.StringVar] = {}

        for row, (label, key, default) in enumerate(fields):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
            var = tk.StringVar(value=default)
            self._vars[key] = var
            entry = ttk.Entry(frame, textvariable=var, width=32)
            entry.grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=4)
            if row == 0:
                entry.focus_set()

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btn_frame, text="Cancelar", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(btn_frame, text="Guardar", command=self._on_save).pack(side="right")

        self.bind("<Return>", lambda _e: self._on_save())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _on_save(self) -> None:
        try:
            port = int(self._vars["port"].get().strip())
            self.result = Device(
                name=self._vars["name"].get(),
                mac=self._vars["mac"].get(),
                ip=self._vars["ip"].get(),
                broadcast_ip=self._vars["broadcast_ip"].get(),
                port=port,
            )
        except ValueError as exc:
            messagebox.showerror("Datos inválidos", str(exc), parent=self)
            return
        self.destroy()


class ScanNetworkDialog(tk.Toplevel):
    """Diálogo que escanea la red local y permite agregar equipos detectados."""

    def __init__(self, parent: tk.Misc, existing_macs: set[str]) -> None:
        super().__init__(parent)
        self.title("Escanear red local")
        self.geometry("560x360")
        self.minsize(480, 300)
        self.transient(parent)
        self.grab_set()

        self.existing_macs = existing_macs
        self.discovered: list[DiscoveredDevice] = []
        self.result: Device | None = None

        top = ttk.Frame(self, padding=(12, 10))
        top.pack(fill="x")
        self.info_var = tk.StringVar(value="Escaneando la red local...")
        ttk.Label(top, textvariable=self.info_var).pack(side="left")
        self.rescan_btn = ttk.Button(top, text="Re-escanear", command=self._start_scan)
        self.rescan_btn.pack(side="right")

        tree_frame = ttk.Frame(self, padding=(12, 0))
        tree_frame.pack(fill="both", expand=True)

        columns = ("hostname", "ip", "mac")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("hostname", text="Equipo")
        self.tree.heading("ip", text="IP")
        self.tree.heading("mac", text="Dirección MAC")
        self.tree.column("hostname", width=200)
        self.tree.column("ip", width=130)
        self.tree.column("mac", width=150)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self._add_selected())

        bottom = ttk.Frame(self, padding=(12, 10))
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Agregar manualmente...", command=self._add_manual).pack(side="left")
        ttk.Button(bottom, text="Cancelar", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(bottom, text="Agregar seleccionado", command=self._add_selected).pack(
            side="right"
        )

        self._start_scan()

    def _start_scan(self) -> None:
        self.rescan_btn.configure(state="disabled")
        self.info_var.set("Escaneando la red local, espera un momento...")
        for item in self.tree.get_children():
            self.tree.delete(item)

        def worker() -> None:
            found = scan_network()
            self.after(0, lambda: self._on_scan_done(found))

        threading.Thread(target=worker, daemon=True).start()

    def _on_scan_done(self, found: list[DiscoveredDevice]) -> None:
        self.rescan_btn.configure(state="normal")
        self.discovered = [d for d in found if d.mac not in self.existing_macs]
        for idx, dev in enumerate(self.discovered):
            name = dev.hostname or "(Sin nombre)"
            self.tree.insert("", "end", iid=str(idx), values=(name, dev.ip, dev.mac))

        self.info_var.set(
            f"Se encontraron {len(self.discovered)} equipo(s) nuevo(s) en la red."
        )

    def _add_selected(self) -> None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Selecciona un equipo", "Elige un equipo de la lista.", parent=self)
            return
        dev = self.discovered[int(selection[0])]
        self.result = Device(
            name=dev.hostname or dev.ip,
            mac=dev.mac,
            ip=dev.ip,
            broadcast_ip=get_local_broadcast_ip(),
            port=DEFAULT_PORT,
        )
        self.destroy()

    def _add_manual(self) -> None:
        dialog = AddDeviceDialog(self)
        self.wait_window(dialog)
        if dialog.result is not None:
            self.result = dialog.result
            self.destroy()


class WolAppGUI(tk.Tk):
    """Ventana principal del cliente Wake-on-LAN."""

    def __init__(self) -> None:
        super().__init__()
        self.title("WoLApp — Wake-on-LAN")
        self.geometry("620x440")
        self.minsize(520, 360)

        self.devices = load_devices()
        self.statuses: Dict[str, bool] = {}
        self.only_sleeping_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Haz clic en un PC dormido para despertarlo.")

        self._build_ui()
        self.refresh_statuses()

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=(12, 10))
        top.pack(fill="x")

        ttk.Label(
            top,
            text="Equipos Wake-on-LAN",
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left")

        ttk.Button(top, text="+ Agregar PC", command=self._add_device).pack(side="right")
        ttk.Button(top, text="Actualizar estado", command=self.refresh_statuses).pack(
            side="right", padx=(0, 6)
        )

        filter_bar = ttk.Frame(self, padding=(12, 0, 12, 6))
        filter_bar.pack(fill="x")
        ttk.Checkbutton(
            filter_bar,
            text="Solo mostrar dormidos",
            variable=self.only_sleeping_var,
            command=self._render_devices,
        ).pack(side="left")

        container = ttk.Frame(self, padding=(12, 4))
        container.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        self.list_frame = ttk.Frame(self.canvas)

        self.list_frame.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self.canvas_window, width=e.width),
        )
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        status_bar = ttk.Label(
            self,
            textvariable=self.status_var,
            relief="sunken",
            anchor="w",
            padding=(10, 4),
        )
        status_bar.pack(fill="x", side="bottom")

    def _add_device(self) -> None:
        existing_macs = {d.mac for d in self.devices}
        dialog = ScanNetworkDialog(self, existing_macs)
        self.wait_window(dialog)
        if dialog.result is None:
            return
        self.devices.append(dialog.result)
        save_devices(self.devices)
        self.refresh_statuses()

    def _delete_device(self, device: Device) -> None:
        if not messagebox.askyesno("Eliminar PC", f"¿Eliminar '{device.name}'?"):
            return
        self.devices = [d for d in self.devices if d is not device]
        save_devices(self.devices)
        self._render_devices()

    def _wake_device(self, device: Device) -> None:
        try:
            send_magic_packet(
                device.mac,
                ip_address=device.broadcast_ip,
                port=device.port,
            )
            self.status_var.set(
                f"Magic packet enviado a {device.name} ({device.mac}) "
                f"en {device.broadcast_ip}:{device.port}."
            )
        except (ValueError, OSError) as exc:
            messagebox.showerror("Error al despertar", str(exc))

    def refresh_statuses(self) -> None:
        self.status_var.set("Comprobando estado de los equipos...")

        def worker() -> None:
            updated = {d.mac: is_device_awake(d.ip) for d in self.devices}
            self.after(0, lambda: self._on_statuses_updated(updated))

        threading.Thread(target=worker, daemon=True).start()

    def _on_statuses_updated(self, updated: Dict[str, bool]) -> None:
        self.statuses = updated
        self._render_devices()
        sleeping = sum(1 for d in self.devices if not self.statuses.get(d.mac, False))
        self.status_var.set(
            f"Listo. {sleeping} equipo(s) dormido(s) de {len(self.devices)} configurado(s)."
        )

    def _render_devices(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()

        visible = [
            d
            for d in self.devices
            if not self.only_sleeping_var.get() or not self.statuses.get(d.mac, False)
        ]

        if not visible:
            msg = (
                "No hay equipos configurados. Haz clic en '+ Agregar PC'."
                if not self.devices
                else "No hay equipos dormidos en este momento."
            )
            ttk.Label(self.list_frame, text=msg, padding=20).pack()
            return

        for device in visible:
            awake = self.statuses.get(device.mac, False)
            estado = "Despierto" if awake else "Dormido"
            badge_color = "#1f7a1f" if awake else "#b35900"

            card = tk.Frame(
                self.list_frame,
                bd=1,
                relief="solid",
                padx=10,
                pady=8,
                cursor="hand2" if not awake else "arrow",
            )
            card.pack(fill="x", pady=4)

            info = tk.Frame(card)
            info.pack(side="left", fill="x", expand=True)

            title = tk.Label(
                info,
                text=f"{device.name}  [{estado}]",
                font=("Segoe UI", 10, "bold"),
                fg=badge_color,
                anchor="w",
            )
            title.pack(fill="x")

            subtitle_text = f"MAC: {device.mac}"
            if device.ip:
                subtitle_text += f"  |  IP: {device.ip}"
            subtitle = tk.Label(info, text=subtitle_text, anchor="w", fg="#555555")
            subtitle.pack(fill="x")

            actions = tk.Frame(card)
            actions.pack(side="right")

            if not awake:
                ttk.Button(
                    actions,
                    text="Despertar",
                    command=lambda d=device: self._wake_device(d),
                ).pack(side="left", padx=(0, 6))
                for widget in (card, info, title, subtitle):
                    widget.bind("<Button-1>", lambda _e, d=device: self._wake_device(d))

            ttk.Button(
                actions,
                text="Eliminar",
                command=lambda d=device: self._delete_device(d),
            ).pack(side="left")


def main() -> None:
    """Punto de entrada de la interfaz gráfica."""
    app = WolAppGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
