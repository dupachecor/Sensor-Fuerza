# Sensor de fuerza con FlexiForce A301 y ESP32

Sistema de adquisición de fuerza con un sensor piezorresistivo **FlexiForce A301** (0–25 lb / 110 N), un **ESP32** y una interfaz de escritorio en **Python** para visualizar, registrar y exportar las mediciones en tiempo real.

## Cómo funciona

```
FlexiForce A301 ──> divisor de tensión (R = 43 kΩ) ──> ADC 12 bits del ESP32 (GPIO 34)
      ──> filtro EMA ──> resistencia ──> conductancia ──> fuerza ──> serial 115200 ──> app PyQt5
```

- **Acondicionamiento:** divisor de tensión con resistencia pull-down y ADC del ESP32 con atenuación de 11 dB (lectura hasta ~3,1 V).
- **Filtrado digital:** media móvil exponencial (EMA, α = 0,1) sobre el voltaje medido.
- **Modelo físico:** se calcula la resistencia del sensor, su conductancia (µS) y la fuerza mediante una calibración lineal conductancia–fuerza.
- **Salida serial (CSV):** `Tiempo(ms), ValorBruto, Voltaje(mV), Resistencia(Ohm), Conductancia(uS), Fuerza`, cada ~20 ms.

## Interfaz de escritorio (`python_gui/main.py`)
- Lectura serial en un hilo aparte (`QThread`) para no congelar la interfaz.
- Gráficas en tiempo real con **pyqtgraph** y selección de la variable a mostrar.
- Valores instantáneos con máximos y mínimos.
- Grabación y exportación a **CSV** con estadísticas (máximo, mínimo y promedio) por variable.

## Estructura
```
codeESP32/codeESP32.ino   # Firmware: adquisición, filtro EMA y cálculo de fuerza
python_gui/main.py        # App PyQt5 + pyqtgraph: gráficas, registro y exportación
*.csv                     # Registros de pruebas (más de 7.000 muestras)
```

## Uso
1. Carga `codeESP32/codeESP32.ino` en el ESP32 con Arduino IDE (placa ESP32, 115200 baudios).
2. Instala las dependencias: `pip install pyqt5 pyqtgraph pyserial pandas`
3. Ejecuta `python python_gui/main.py`, elige el puerto COM y conecta.

## Tecnologías
ESP32 · C++ (Arduino) · Python · PyQt5 · pyqtgraph · pandas · pyserial

---
Autor: [Duvan Felipe Pacheco Rodriguez](https://www.linkedin.com/in/dvnpacheco)
