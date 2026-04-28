import sys
import os
import time
import csv
import pandas as pd
from datetime import datetime

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QComboBox, QLabel, 
                             QCheckBox, QGridLayout, QMessageBox, QFileDialog, QGroupBox, QSpinBox)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt
from PyQt5.QtGui import QFont, QColor
import pyqtgraph as pg
import serial
import serial.tools.list_ports

# Estilo moderno y oscuro global
ESTILO_MODERNO = """
    QMainWindow { background-color: #1e1e2e; }
    QWidget { color: #cdd6f4; font-family: 'Segoe UI', Arial, sans-serif; }
    QGroupBox { 
        border: 1px solid #45475a; 
        border-radius: 8px; 
        margin-top: 1ex; 
        font-weight: bold;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 3px; color: #89b4fa; }
    QPushButton {
        background-color: #89b4fa; color: #11111b; border: none;
        border-radius: 5px; padding: 8px 16px; font-weight: bold;
    }
    QPushButton:hover { background-color: #b4befe; }
    QPushButton:pressed { background-color: #74c7ec; }
    QPushButton:disabled { background-color: #45475a; color: #a6adc8; }
    QComboBox {
        background-color: #313244; color: #cdd6f4; border: 1px solid #45475a;
        border-radius: 5px; padding: 5px;
    }
    QLabel { font-size: 14px; }
    QCheckBox { font-size: 13px; spacing: 8px; }
    QCheckBox::indicator { width: 18px; height: 18px; border-radius: 4px; border: 1px solid #89b4fa; }
    QCheckBox::indicator:checked { background-color: #89b4fa; }
"""

# Hilo para leer datos del puerto serial sin congelar la UI
class SerialThread(QThread):
    data_received = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.serial_port = None
        self.running = False
        self.baudrate = 115200

    def connect_serial(self, port):
        try:
            self.serial_port = serial.Serial(port, self.baudrate, timeout=1)
            self.running = True
            self.start()
            return True
        except Exception as e:
            self.error_occurred.emit(f"Error conectando: {str(e)}")
            return False

    def disconnect_serial(self):
        self.running = False
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()

    def run(self):
        while self.running and self.serial_port.is_open:
            try:
                line = self.serial_port.readline().decode('utf-8', errors='ignore').strip()
                if line and not line.startswith("Iniciando") and not line.startswith("Tiempo"):
                    parts = line.split(",")
                    if len(parts) == 6:
                        # Extraer datos: Tiempo(ms), ValorBruto, Voltaje(mV), Resistencia(Ohm), Conductancia(uS), Fuerza
                        data = {
                            "Tiempo": float(parts[0]) / 1000.0, # Convertir a segundos
                            "ValorBruto": float(parts[1]),
                            "Voltaje(mV)": float(parts[2]),
                            "Resistencia(Ohm)": float(parts[3]),
                            "Conductancia(uS)": float(parts[4]),
                            "Fuerza": float(parts[5])
                        }
                        self.data_received.emit(data)
            except Exception as e:
                pass


class ForceSensorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Monitor de Fuerza A301 - ESP32")
        self.resize(1100, 750)
        
        self.serial_thread = SerialThread()
        self.serial_thread.data_received.connect(self.update_data)
        self.serial_thread.error_occurred.connect(self.show_error)

        # Variables de estado y datos
        self.is_recording = False
        self.start_time = None
        self.last_sample_time = 0.0
        
        # Historial de gráficos
        self.history_size = 500  # Máximo de puntos a mostrar de forma fluida
        self.data_buffers = {
            "Tiempo": [],
            "ValorBruto": [],
            "Voltaje(mV)": [],
            "Resistencia(Ohm)": [],
            "Conductancia(uS)": [],
            "Fuerza": []
        }
        self.recorded_data = [] # Para almacenar toda la grabación CSV
        
        # Opciones de trazado y selección
        self.variables = ["ValorBruto", "Voltaje(mV)", "Resistencia(Ohm)", "Conductancia(uS)", "Fuerza"]
        self.selected_vars = {"Fuerza": True, "Voltaje(mV)": False, "ValorBruto": False, "Resistencia(Ohm)": False, "Conductancia(uS)": False}
        self.plot_curves = {}
        self.plot_colors = {"Fuerza": (137, 180, 250), "Voltaje(mV)": (166, 227, 161), 
                            "ValorBruto": (250, 179, 135), "Resistencia(Ohm)": (243, 139, 168), 
                            "Conductancia(uS)": (203, 166, 247)}
        self.current_labels = {}
        self.extremo_labels = {}
        self.max_vals = {var: -float('inf') for var in self.variables}
        self.min_vals = {var: float('inf') for var in self.variables}

        self.init_ui()

        # Timer para actualizar la gráfica (para no saturar a 50Hz reales visualmente)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_plot)
        self.timer.start(50) # 20 FPS

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)

        # -- PANEL SUPERIOR: Conexión y Control --
        top_layout = QHBoxLayout()
        
        # Grupo Conexión
        group_conn = QGroupBox("Conexión Serial")
        layout_conn = QHBoxLayout(group_conn)
        self.combo_ports = QComboBox()
        self.refresh_ports()
        btn_refresh = QPushButton("🔄")
        btn_refresh.setFixedWidth(40)
        btn_refresh.clicked.connect(self.refresh_ports)
        self.btn_connect = QPushButton("Conectar")
        self.btn_connect.clicked.connect(self.toggle_connection)
        
        layout_conn.addWidget(QLabel("Puerto:"))
        layout_conn.addWidget(self.combo_ports)
        layout_conn.addWidget(btn_refresh)
        layout_conn.addWidget(self.btn_connect)
        top_layout.addWidget(group_conn)

        # Grupo Grabación
        group_rec = QGroupBox("Control de Registro y Muestreo")
        layout_rec = QHBoxLayout(group_rec)
        
        layout_rec.addWidget(QLabel("Muestreo:"))
        self.spin_sample_time = QSpinBox()
        self.spin_sample_time.setRange(20, 10000)
        self.spin_sample_time.setValue(20)
        self.spin_sample_time.setSingleStep(10)
        self.spin_sample_time.setSuffix(" ms")
        self.spin_sample_time.setStyleSheet("background-color: #313244; color: #cdd6f4; border: 1px solid #45475a; border-radius: 5px; padding: 5px;")
        
        self.btn_record = QPushButton("▶ Iniciar Grabación")
        self.btn_record.setStyleSheet("background-color: #a6e3a1; color: #11111b;") # Verde
        self.btn_record.clicked.connect(self.toggle_recording)
        self.btn_export = QPushButton("💾 Exportar CSV y Ver Metadatos")
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self.export_and_stats)
        
        self.lbl_record_status = QLabel("Estado: Detenido")
        self.lbl_record_status.setStyleSheet("color: #a6adc8;")
        
        layout_rec.addWidget(self.spin_sample_time)
        layout_rec.addWidget(self.btn_record)
        layout_rec.addWidget(self.btn_export)
        layout_rec.addWidget(self.lbl_record_status)
        top_layout.addWidget(group_rec)
        
        main_layout.addLayout(top_layout)

        # -- PANEL CENTRAL: Selección y Valores Actuales --
        mid_layout = QHBoxLayout()
        
        # Grupo Selección
        group_sel = QGroupBox("Variables a Visualizar")
        layout_sel = QVBoxLayout(group_sel)
        self.checkboxes = {}
        for var in self.variables:
            cb = QCheckBox(var)
            cb.setChecked(self.selected_vars[var])
            cb.setStyleSheet(f"color: rgb{self.plot_colors[var]};")
            cb.stateChanged.connect(self.update_selection)
            self.checkboxes[var] = cb
            layout_sel.addWidget(cb)
        mid_layout.addWidget(group_sel, 1)

        # Grupo Valores Actuales
        group_val = QGroupBox("Lectura en Tiempo Real")
        layout_val = QGridLayout(group_val)
        for i, var in enumerate(self.variables):
            lbl_title = QLabel(f"{var}:")
            lbl_value = QLabel("0.00")
            lbl_value.setFont(QFont("Segoe UI", 16, QFont.Bold))
            lbl_value.setStyleSheet(f"color: rgb{self.plot_colors[var]};")
            
            lbl_extremo = QLabel("Mín: --" if var == "Resistencia(Ohm)" else "Máx: --")
            lbl_extremo.setStyleSheet("color: #a6adc8; font-size: 13px; font-weight: normal;")
            
            self.current_labels[var] = lbl_value
            self.extremo_labels[var] = lbl_extremo
            
            row_base = (i // 3) * 3
            col = i % 3
            layout_val.addWidget(lbl_title, row_base, col)
            layout_val.addWidget(lbl_value, row_base + 1, col)
            layout_val.addWidget(lbl_extremo, row_base + 2, col)
        mid_layout.addWidget(group_val, 3)
        
        main_layout.addLayout(mid_layout)

        # -- PANEL INFERIOR: Gráfica Histórica --
        pg.setConfigOption('background', '#181825')
        pg.setConfigOption('foreground', '#cdd6f4')
        self.plot_widget = pg.PlotWidget(title="Gráfica en Tiempo Real")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setLabel('bottom', "Tiempo", units="s")
        self.plot_widget.setLabel('left', "Fuerza") # Etiqueta inicial del eje Y
        self.plot_widget.addLegend() # Agregamos una leyenda para ver los colores
        # Crear curvas
        for var in self.variables:
            pen = pg.mkPen(color=self.plot_colors[var], width=2)
            self.plot_curves[var] = self.plot_widget.plot(pen=pen, name=var)
        
        main_layout.addWidget(self.plot_widget, 1)

    def refresh_ports(self):
        self.combo_ports.clear()
        ports = serial.tools.list_ports.comports()
        for p in ports:
            self.combo_ports.addItem(p.device)
            
    def toggle_connection(self):
        if not self.serial_thread.running:
            port = self.combo_ports.currentText()
            if port == "":
                self.show_error("Selecciona un puerto COM válido.")
                return
            if self.serial_thread.connect_serial(port):
                self.btn_connect.setText("Desconectar")
                self.btn_connect.setStyleSheet("background-color: #f38ba8; color: #11111b;") # Rojo
                self.combo_ports.setEnabled(False)
        else:
            self.serial_thread.disconnect_serial()
            self.btn_connect.setText("Conectar")
            self.btn_connect.setStyleSheet("")
            self.combo_ports.setEnabled(True)

    def update_selection(self):
        active_vars = []
        for var in self.variables:
            self.selected_vars[var] = self.checkboxes[var].isChecked()
            
            if self.selected_vars[var]:
                active_vars.append(var)
                
            # Limpiar línea si se deselecciona
            if not self.selected_vars[var]:
                self.plot_curves[var].setData([], [])
                
        # Actualizar la etiqueta del eje Y dinámicamente
        if active_vars:
            label_text = " / ".join(active_vars)
            self.plot_widget.setLabel('left', label_text)
        else:
            self.plot_widget.setLabel('left', "Sin selección")

    def update_data(self, data):
        current_time = data["Tiempo"]
        sample_time_s = self.spin_sample_time.value() / 1000.0
        
        # Filtrar datos de acuerdo al tiempo de muestreo seleccionado (downsampling)
        if current_time - self.last_sample_time < sample_time_s and self.last_sample_time != 0.0:
            return
            
        self.last_sample_time = current_time

        # Actualizar labels e historia de extremos
        for var in self.variables:
            val = data[var]
            self.current_labels[var].setText(f"{val:.2f}")
            
            if val > self.max_vals[var]:
                self.max_vals[var] = val
            if val < self.min_vals[var]:
                self.min_vals[var] = val
                
            if var == "Resistencia(Ohm)":
                # Resistencia baja con la presión, nos interesa el mínimo
                min_text = f"Mín: {self.min_vals[var]:.2f}" if self.min_vals[var] != float('inf') else "Mín: --"
                self.extremo_labels[var].setText(min_text)
            else:
                # El resto sube con la presión, nos interesa el máximo
                max_text = f"Máx: {self.max_vals[var]:.2f}" if self.max_vals[var] != -float('inf') else "Máx: --"
                self.extremo_labels[var].setText(max_text)

        # Guardar en buffer histórico de gráfica
        for key in data.keys():
            self.data_buffers[key].append(data[key])
            if len(self.data_buffers[key]) > self.history_size:
                self.data_buffers[key].pop(0)
                
        # Grabación
        if self.is_recording:
            self.recorded_data.append(data)

    def update_plot(self):
        if not self.data_buffers["Tiempo"]:
            return
            
        t_data = self.data_buffers["Tiempo"]
        for var in self.variables:
            if self.selected_vars[var]:
                self.plot_curves[var].setData(t_data, self.data_buffers[var])

    def toggle_recording(self):
        if not self.is_recording:
            self.is_recording = True
            self.recorded_data = [] # Limpiar grabación anterior
            self.btn_record.setText("⏹ Detener Grabación")
            self.btn_record.setStyleSheet("background-color: #f38ba8; color: #11111b;") # Rojo
            self.lbl_record_status.setText("Estado: 🔴 Grabando...")
            self.lbl_record_status.setStyleSheet("color: #f38ba8; font-weight: bold;")
            self.btn_export.setEnabled(False)
        else:
            self.is_recording = False
            self.btn_record.setText("▶ Iniciar Grabación")
            self.btn_record.setStyleSheet("background-color: #a6e3a1; color: #11111b;") # Verde
            self.lbl_record_status.setText(f"Estado: Listo ({len(self.recorded_data)} muestras)")
            self.lbl_record_status.setStyleSheet("color: #cdd6f4;")
            if len(self.recorded_data) > 0:
                self.btn_export.setEnabled(True)

    def export_and_stats(self):
        if not self.recorded_data:
            return
            
        # Exportar a CSV
        options = QFileDialog.Options()
        default_name = f"Registro_Fuerza_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filename, _ = QFileDialog.getSaveFileName(self, "Exportar Datos", default_name, "Archivos CSV (*.csv)", options=options)
        
        if filename:
            try:
                df = pd.DataFrame(self.recorded_data)
                df.to_csv(filename, index=False)
                
                # Calcular Estadísticas
                msg = f"Datos guardados exitosamente en:\n{filename}\n\n=== ESTADÍSTICAS (Valores Seleccionados) ===\n"
                for var in self.variables:
                    if self.selected_vars[var]:
                        v_max = df[var].max()
                        v_min = df[var].min()
                        v_avg = df[var].mean()
                        msg += f"\n- {var}:\n  Máx: {v_max:.2f} | Mín: {v_min:.2f} | Prom: {v_avg:.2f}\n"

                QMessageBox.information(self, "Exportación y Estadísticas", msg)
            except Exception as e:
                self.show_error(f"Error al guardar: {str(e)}")

    def show_error(self, text):
        QMessageBox.critical(self, "Error", text)

    def closeEvent(self, event):
        self.serial_thread.disconnect_serial()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyleSheet(ESTILO_MODERNO)
    window = ForceSensorApp()
    window.show()
    sys.exit(app.exec_())
