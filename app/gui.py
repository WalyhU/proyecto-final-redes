"""
Tkinter-based interface to configure nodes and visualize the educational protocol.
"""

from __future__ import annotations

import base64
import datetime as dt
import io
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from app.node import NodeConfig, ProtocolNode
from protocol.types import ContentType, flags_to_list


class ProtocolGUI:
    """Main window driving the protocol demo."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Redes II - Protocolo por Capas")
        self.root.geometry("1100x750")

        self.node: Optional[ProtocolNode] = None
        self.preview_image: Optional[ImageTk.PhotoImage] = None
        self.received_image: Optional[ImageTk.PhotoImage] = None
        self.selected_file: Optional[Path] = None

        self._build_layout()

    # ------------------------------------------------------------------ UI construction
    def _build_layout(self) -> None:
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        config_frame = ttk.LabelFrame(main, text="Configuración del Nodo", padding=10)
        config_frame.pack(fill=tk.X)

        self.node_name_var = tk.StringVar(value="NodoA")
        self.local_ip_var = tk.StringVar(value="127.0.0.1")
        self.local_port_var = tk.StringVar(value="5001")
        self.remote_ip_var = tk.StringVar(value="127.0.0.1")
        self.remote_port_var = tk.StringVar(value="5002")
        self.local_mac_var = tk.StringVar(value="AA:BB:CC:DD:EE:01")
        self.remote_mac_var = tk.StringVar(value="AA:BB:CC:DD:EE:02")
        self.sender_user_var = tk.StringVar(value="estudiante1")
        self.transport_mode_var = tk.StringVar(value="udp")
        self.udp_loss_var = tk.DoubleVar(value=0.1)
        self.tcp_delay_low_var = tk.DoubleVar(value=0.05)
        self.tcp_delay_high_var = tk.DoubleVar(value=0.3)

        row = 0
        self._add_labeled_entry(config_frame, "Nombre del nodo", self.node_name_var, row)
        self._add_labeled_entry(config_frame, "Usuario emisor", self.sender_user_var, row, column=2)
        row += 1
        self._add_labeled_entry(config_frame, "IP local", self.local_ip_var, row)
        self._add_labeled_entry(config_frame, "Puerto local", self.local_port_var, row, column=2)
        row += 1
        self._add_labeled_entry(config_frame, "IP remota", self.remote_ip_var, row)
        self._add_labeled_entry(config_frame, "Puerto remoto", self.remote_port_var, row, column=2)
        row += 1
        self._add_labeled_entry(config_frame, "MAC local", self.local_mac_var, row)
        self._add_labeled_entry(config_frame, "MAC remota", self.remote_mac_var, row, column=2)
        row += 1

        ttk.Label(config_frame, text="Transporte").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        transport_combo = ttk.Combobox(
            config_frame,
            textvariable=self.transport_mode_var,
            values=["udp", "tcp"],
            width=10,
            state="readonly",
        )
        transport_combo.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)

        ttk.Label(config_frame, text="Pérdida UDP (0-1)").grid(row=row, column=2, sticky=tk.W, padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.udp_loss_var, width=10).grid(row=row, column=3, sticky=tk.W, padx=5, pady=2)

        row += 1
        ttk.Label(config_frame, text="Retraso TCP min (s)").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.tcp_delay_low_var, width=10).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(config_frame, text="Retraso TCP max (s)").grid(row=row, column=2, sticky=tk.W, padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.tcp_delay_high_var, width=10).grid(row=row, column=3, sticky=tk.W, padx=5, pady=2)

        control_frame = ttk.Frame(main, padding=(0, 10, 0, 5))
        control_frame.pack(fill=tk.X)
        ttk.Button(control_frame, text="Iniciar nodo", command=self.start_node).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Detener nodo", command=self.stop_node).pack(side=tk.LEFT, padx=5)

        message_frame = ttk.LabelFrame(main, text="Mensaje a enviar", padding=10)
        message_frame.pack(fill=tk.X, pady=(5, 10))

        ttk.Label(message_frame, text="Texto").grid(row=0, column=0, sticky=tk.W)
        self.message_text = tk.Text(message_frame, height=4, width=70)
        self.message_text.grid(row=1, column=0, columnspan=3, sticky=tk.EW, pady=5)

        ttk.Button(message_frame, text="Enviar texto", command=self.send_text).grid(row=2, column=0, sticky=tk.W, pady=5)
        ttk.Button(message_frame, text="Seleccionar archivo…", command=self.select_file).grid(row=2, column=1, sticky=tk.W, pady=5, padx=10)
        ttk.Button(message_frame, text="Enviar archivo seleccionado", command=self.send_file).grid(row=2, column=2, sticky=tk.W, pady=5)

        ttk.Label(message_frame, text="Previsualización / detalle").grid(row=0, column=3, sticky=tk.W, padx=(20, 0))
        self.preview_label = ttk.Label(message_frame)
        self.preview_label.grid(row=1, column=3, rowspan=2, sticky=tk.NW, padx=(20, 0))

        message_frame.columnconfigure(0, weight=1)
        message_frame.columnconfigure(1, weight=0)
        message_frame.columnconfigure(2, weight=0)
        message_frame.columnconfigure(3, weight=0)

        summary_frame = ttk.Frame(main, padding=(0, 5))
        summary_frame.pack(fill=tk.BOTH, expand=False)

        outgoing_summary_frame = ttk.LabelFrame(summary_frame, text="Resumen de envíos", padding=5)
        outgoing_summary_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        self.outgoing_summary = self._create_summary_tree(outgoing_summary_frame)

        incoming_summary_frame = ttk.LabelFrame(summary_frame, text="Resumen de recepciones", padding=5)
        incoming_summary_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        self.incoming_summary = self._create_summary_tree(incoming_summary_frame)

        trace_frame = ttk.Frame(main)
        trace_frame.pack(fill=tk.BOTH, expand=True)

        outgoing_frame = ttk.LabelFrame(trace_frame, text="Capas - Envío", padding=10)
        outgoing_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        self.outgoing_trace = ScrolledText(outgoing_frame, height=20)
        self.outgoing_trace.pack(fill=tk.BOTH, expand=True)

        incoming_frame = ttk.LabelFrame(trace_frame, text="Capas - Recepción", padding=10)
        incoming_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))

        self.incoming_trace = ScrolledText(incoming_frame, height=20)
        self.incoming_trace.pack(fill=tk.BOTH, expand=True)

        received_frame = ttk.LabelFrame(main, text="Último contenido recibido", padding=10)
        received_frame.pack(fill=tk.X, pady=(5, 0))

        self.received_info_var = tk.StringVar(value="Aún no se recibe contenido.")
        ttk.Label(received_frame, textvariable=self.received_info_var).pack(anchor=tk.W)

        self.received_image_label = ttk.Label(received_frame)
        self.received_image_label.pack(anchor=tk.W, pady=5)

        self.received_text_box = ScrolledText(received_frame, height=6)
        self.received_text_box.pack(fill=tk.X)
        self.received_text_box.configure(state=tk.DISABLED)

        log_frame = ttk.LabelFrame(main, text="Eventos y condiciones de transmisión", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=False, pady=(10, 0))
        self.log_text = ScrolledText(log_frame, height=8)
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def _add_labeled_entry(
        self,
        parent: ttk.Frame,
        label: str,
        variable: tk.Variable,
        row: int,
        column: int = 0,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky=tk.W, padx=5, pady=2)
        ttk.Entry(parent, textvariable=variable, width=22).grid(row=row, column=column + 1, sticky=tk.W, padx=5, pady=2)

    def _create_summary_tree(self, parent: ttk.Frame) -> ttk.Treeview:
        columns = ("time", "tipo", "tamano", "seq", "estado")
        tree = ttk.Treeview(parent, columns=columns, show="headings", height=6)
        headings = {
            "time": "Hora",
            "tipo": "Tipo / Detalle",
            "tamano": "Tamaño",
            "seq": "Seq/Ack",
            "estado": "Estado",
        }
        for col in columns:
            tree.heading(col, text=headings[col])
            if col == "tipo":
                width = 240
            elif col in {"time", "seq"}:
                width = 90
            else:
                width = 110
            tree.column(col, width=width, anchor=tk.CENTER if col in {"time", "seq", "estado"} else tk.W, stretch=True)

        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        return tree

    def _insert_summary_row(self, tree: ttk.Treeview, values: tuple[str, str, str, str, str]) -> None:
        tree.insert("", "end", values=values)
        children = tree.get_children()
        max_items = 40
        if len(children) > max_items:
            tree.delete(children[0])

    def _format_size(self, size_bytes: int) -> str:
        if size_bytes <= 0:
            return "-"
        units = ["B", "KB", "MB"]
        size = float(size_bytes)
        for unit in units:
            if size < 1024 or unit == units[-1]:
                return f"{size:.1f} {unit}" if unit != "B" and size_bytes >= 1024 else f"{int(size)} {unit}"
            size /= 1024
        return f"{size_bytes} B"

    def _truncate_text(self, text: str, limit: int = 80) -> str:
        text = text.replace("\n", " ").strip()
        return text if len(text) <= limit else text[: limit - 3] + "..."

    # ------------------------------------------------------------------ Node control
    def start_node(self) -> None:
        if self.node:
            messagebox.showinfo("Nodo en ejecución", "El nodo ya está en ejecución.")
            return

        try:
            config = NodeConfig(
                node_name=self.node_name_var.get(),
                local_ip=self.local_ip_var.get(),
                local_port=int(self.local_port_var.get()),
                remote_ip=self.remote_ip_var.get(),
                remote_port=int(self.remote_port_var.get()),
                local_mac=self.local_mac_var.get(),
                remote_mac=self.remote_mac_var.get(),
                transport_mode=self.transport_mode_var.get(),
                udp_loss_rate=float(self.udp_loss_var.get()),
                tcp_delay_range=(float(self.tcp_delay_low_var.get()), float(self.tcp_delay_high_var.get())),
            )
        except ValueError as exc:
            messagebox.showerror("Error de configuración", f"Parámetros inválidos: {exc}")
            return

        self.node = ProtocolNode(
            config,
            on_incoming_payload=self._on_incoming_payload,
            on_outgoing_trace=self._on_outgoing_trace,
            on_incoming_trace=self._on_incoming_trace,
            on_status=self._append_log,
        )
        self.node.start()
        self._append_log("Nodo inicializado correctamente.")

    def stop_node(self) -> None:
        if not self.node:
            return
        self.node.stop()
        self.node = None
        self._append_log("Nodo detenido.")

    # ------------------------------------------------------------------ Sending actions
    def send_text(self) -> None:
        if not self.node:
            messagebox.showinfo("Nodo detenido", "Inicie el nodo antes de enviar mensajes.")
            return
        text = self.message_text.get("1.0", tk.END).strip()
        if not text:
            messagebox.showinfo("Mensaje vacío", "Ingrese un mensaje de texto.")
            return
        sender_user = self.sender_user_var.get() or self.node.config.node_name
        success = self.node.send_text(text, sender_user=sender_user)
        if success:
            self._append_log(f"Mensaje de texto enviado ({len(text)} caracteres).")
        else:
            self._append_log("No se logró entregar el mensaje de texto.")

    def select_file(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Seleccionar archivo",
            filetypes=[("Todos los archivos", "*.*")],
        )
        if not file_path:
            return
        self.selected_file = Path(file_path)
        self._append_log(f"Archivo seleccionado: {self.selected_file.name}")
        self._update_preview(self.selected_file)

    def send_file(self) -> None:
        if not self.node:
            messagebox.showinfo("Nodo detenido", "Inicie el nodo antes de enviar archivos.")
            return
        if not self.selected_file or not self.selected_file.exists():
            messagebox.showinfo("Archivo no seleccionado", "Seleccione un archivo válido.")
            return

        content_type = self._infer_content_type(self.selected_file)
        data = self.selected_file.read_bytes()
        sender_user = self.sender_user_var.get() or self.node.config.node_name

        success = self.node.send_bytes(
            data,
            content_type=content_type,
            filename=self.selected_file.name,
            sender_user=sender_user,
        )

        if success:
            self._append_log(f"Archivo enviado ({self.selected_file.name}, {len(data)} bytes).")
        else:
            self._append_log("No se logró entregar el archivo.")

    # ------------------------------------------------------------------ Callbacks from node (cross-thread)
    def _on_outgoing_trace(self, data: dict) -> None:
        self.root.after(0, lambda d=data: self._process_outgoing_trace(d))

    def _on_incoming_trace(self, data: dict) -> None:
        self.root.after(0, lambda d=data: self._process_incoming_trace(d))

    def _process_outgoing_trace(self, data: dict) -> None:
        self._record_outgoing_event(data)
        self._render_trace(self.outgoing_trace, data)

    def _process_incoming_trace(self, data: dict) -> None:
        self._record_incoming_event(data)
        self._render_trace(self.incoming_trace, data)

    def _on_incoming_payload(self, payload: bytes, metadata: dict) -> None:
        def _render() -> None:
            header = f"Mensaje recibido ({metadata['content_type']}, {metadata['size_bytes']} bytes)"
            if metadata.get("filename"):
                header += f" - archivo: {metadata['filename']}"
            self._append_log(header)

            if metadata["content_type"] == ContentType.TEXT.value:
                text = payload.decode("utf-8", errors="replace")
                self._show_received_text(text, metadata)
                self.incoming_trace.insert(tk.END, f"Contenido reconstruido:\n{text}\n{'-'*60}\n")
            elif metadata["content_type"] == ContentType.IMAGE.value:
                self._show_received_image(payload, metadata)
                self.incoming_trace.insert(
                    tk.END,
                    f"Imagen recibida: {metadata.get('filename') or 'sin nombre'} "
                    f"({metadata['size_bytes']} bytes). Previsualización actualizada.\n{'-'*60}\n",
                )
            else:
                self._show_received_binary(payload, metadata)
                encoded = base64.b64encode(payload[:120]).decode("ascii")
                self.incoming_trace.insert(
                    tk.END,
                    f"Contenido (primeros bytes base64): {encoded}...\n{'-'*60}\n",
                )
            self.incoming_trace.see(tk.END)

        self.root.after(0, _render)

    # ------------------------------------------------------------------ Utilities
    def _show_received_text(self, text: str, metadata: dict) -> None:
        self.received_image_label.configure(image="", text="")
        self.received_image = None
        self.received_text_box.configure(state=tk.NORMAL)
        self.received_text_box.delete("1.0", tk.END)
        self.received_text_box.insert(tk.END, text)
        self.received_text_box.configure(state=tk.DISABLED)
        self.received_info_var.set(
            f"Texto recibido de {metadata['sender_user']} ({metadata['size_bytes']} bytes) — sesión {metadata['session_id']}"
        )

    def _show_received_image(self, payload: bytes, metadata: dict) -> None:
        try:
            image = Image.open(io.BytesIO(payload))
        except Exception as exc:
            self._append_log(f"No se pudo previsualizar la imagen recibida: {exc}")
            self._show_received_binary(payload, metadata)
            return

        image.thumbnail((280, 220))
        self.received_image = ImageTk.PhotoImage(image)
        self.received_image_label.configure(image=self.received_image)

        image_format = (image.format or "PNG").lower()
        saved_path = self._save_received_image(payload, metadata, image_format)

        self.received_text_box.configure(state=tk.NORMAL)
        self.received_text_box.delete("1.0", tk.END)
        self.received_text_box.insert(
            tk.END,
            f"Imagen: {metadata.get('filename') or 'sin nombre'} ({metadata['size_bytes']} bytes)",
        )
        if saved_path:
            self.received_text_box.insert(tk.END, f"\nGuardada como: {saved_path.name}")
        self.received_text_box.configure(state=tk.DISABLED)
        self.received_info_var.set(
            f"Imagen recibida de {metadata['sender_user']} — sesión {metadata['session_id']}"
        )
        if saved_path:
            self._append_log(f"Imagen guardada en {saved_path}")

    def _show_received_binary(self, payload: bytes, metadata: dict) -> None:
        snippet = base64.b64encode(payload[:120]).decode("ascii")
        self.received_image_label.configure(image="", text="")
        self.received_image = None
        self.received_text_box.configure(state=tk.NORMAL)
        self.received_text_box.delete("1.0", tk.END)
        self.received_text_box.insert(
            tk.END,
            f"Primeros bytes base64:\n{snippet}...\nTamaño total: {metadata['size_bytes']} bytes",
        )
        self.received_text_box.configure(state=tk.DISABLED)
        self.received_info_var.set(
            f"Contenido {metadata['content_type']} recibido de {metadata['sender_user']} — sesión {metadata['session_id']}"
        )

    def _record_outgoing_event(self, data: dict) -> None:
        headers = data.get("headers") or {}
        transport_header = headers.get("Transport")
        app_header = headers.get("Application")
        if transport_header is None:
            return

        timestamp = dt.datetime.now().strftime("%H:%M:%S")
        flags = flags_to_list(getattr(transport_header, "flags", 0))
        attempt = data.get("attempt", 1)
        direction = data.get("direction", "outgoing")
        content_type_value = data.get("content_type")
        if isinstance(content_type_value, ContentType):
            content_type_value = content_type_value.value
        preview = data.get("payload_preview")

        if "ACK" in flags and "DATA" not in flags:
            description = f"ACK → {transport_header.ack_num}"
            status = "ACK enviado"
            size_text = "-"
        else:
            content_type = content_type_value or (getattr(app_header, "content_type", "desconocido") if app_header else "desconocido")
            filename = getattr(app_header, "filename", None) if app_header else None
            if content_type == ContentType.TEXT.value and preview:
                description = f"Texto: {self._truncate_text(preview)}"
            else:
                description = content_type.upper()
                if filename:
                    description += f" ({filename})"
            size_text = self._format_size(getattr(app_header, "size_bytes", 0) if app_header else 0)
            if attempt > 1 or "RETRANSMIT" in flags:
                status = f"Reintento {attempt}"
            else:
                status = "Enviado"

        if direction == "ack":
            status = "ACK enviado"

        seq_info = f"seq {transport_header.seq_num}"
        if transport_header.ack_num:
            seq_info += f"/ack {transport_header.ack_num}"

        self._insert_summary_row(
            self.outgoing_summary,
            (timestamp, description, size_text, seq_info, status),
        )

    def _save_received_image(self, payload: bytes, metadata: dict, image_format: str) -> Optional[Path]:
        base_dir = Path(__file__).resolve().parent.parent / "received_media"
        try:
            base_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._append_log(f"No se pudo crear el directorio de imágenes: {exc}")
            return None
        original_name = metadata.get("filename")
        if original_name:
            candidate_name = Path(original_name).name
        else:
            timestamp_ms = metadata.get("timestamp_ms") or int(dt.datetime.now().timestamp() * 1000)
            candidate_name = f"imagen_{metadata.get('session_id', 'sesion')}_{timestamp_ms}.{image_format.lower()}"

        candidate_path = base_dir / candidate_name
        if not candidate_path.suffix:
            candidate_path = candidate_path.with_suffix(f".{image_format.lower()}")

        counter = 1
        while candidate_path.exists():
            candidate_path = candidate_path.with_name(f"{candidate_path.stem}_{counter}{candidate_path.suffix}")
            counter += 1

        try:
            candidate_path.write_bytes(payload)
        except OSError as exc:
            self._append_log(f"No se pudo guardar la imagen en disco: {exc}")
            return None
        return candidate_path

    def _record_incoming_event(self, data: dict) -> None:
        headers = data.get("headers") or {}
        transport_header = headers.get("Transport")
        app_header = headers.get("Application")
        if transport_header is None:
            return

        timestamp = dt.datetime.now().strftime("%H:%M:%S")
        flags = flags_to_list(getattr(transport_header, "flags", 0))
        content_type_value = data.get("content_type")
        if isinstance(content_type_value, ContentType):
            content_type_value = content_type_value.value
        preview = data.get("payload_preview")

        if "ACK" in flags and "DATA" not in flags:
            description = f"ACK ← {transport_header.ack_num}"
            status = "ACK recibido"
            size_text = "-"
        else:
            content_type = content_type_value or (getattr(app_header, "content_type", "desconocido") if app_header else "desconocido")
            filename = getattr(app_header, "filename", None) if app_header else None
            if content_type == ContentType.TEXT.value and preview:
                description = f"Texto: {self._truncate_text(preview)}"
            else:
                description = content_type.upper()
                if filename:
                    description += f" ({filename})"
            size_text = self._format_size(getattr(app_header, "size_bytes", 0) if app_header else 0)
            status = "Recibido"
            if "RETRANSMIT" in flags:
                status = "Recibido (reintento)"

        seq_info = f"seq {transport_header.seq_num}"
        if transport_header.ack_num:
            seq_info += f"/ack {transport_header.ack_num}"

        self._insert_summary_row(
            self.incoming_summary,
            (timestamp, description, size_text, seq_info, status),
        )

    def _render_trace(self, widget: ScrolledText, data: dict) -> None:
        direction = data.get("direction", "n/a")
        timestamp = dt.datetime.now().strftime("%H:%M:%S")
        attempt = data.get("attempt")
        header_line = f"[{timestamp}] {direction.upper()}"
        if attempt:
            header_line += f" · intento {attempt}"
        widget.insert(tk.END, header_line + "\n")

        for step in data.get("trace", []):
            widget.insert(
                tk.END,
                f"  • {step['layer']} (payload {step['payload_size']} bytes)\n",
            )
            header = step["header"]
            for key, value in header.items():
                widget.insert(tk.END, f"      - {key}: {value}\n")
        widget.insert(tk.END, "-" * 60 + "\n")
        widget.see(tk.END)

    def _append_log(self, message: str) -> None:
        timestamp = dt.datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)

    def _infer_content_type(self, file_path: Path) -> ContentType:
        extension = file_path.suffix.lower()
        if extension in {".png", ".jpg", ".jpeg", ".gif", ".bmp"}:
            return ContentType.IMAGE
        if extension in {".mp4", ".avi", ".mov", ".mkv"}:
            return ContentType.VIDEO
        if extension in {".txt", ".md", ".csv"}:
            return ContentType.TEXT
        return ContentType.BINARY

    def _update_preview(self, file_path: Path) -> None:
        try:
            image = Image.open(file_path)
        except Exception:
            self.preview_image = None
            self.preview_label.configure(text=f"{file_path.name}\n({file_path.stat().st_size} bytes)")
            return

        image.thumbnail((220, 220))
        self.preview_image = ImageTk.PhotoImage(image)
        self.preview_label.configure(image=self.preview_image, text="")


def main() -> None:
    root = tk.Tk()
    ProtocolGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
