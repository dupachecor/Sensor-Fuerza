/*
 * Lector de Fuerza de Alta Precisión para FlexiForce A301
 * Configuración: Divisor de tensión con Resistencia Pull-Down
 * Sensor A301 (0-25 lbs / 110 N)
 */

// --- CONFIGURACIÓN DE PINES Y HARDWARE ---
const int PIN_SENSOR = 34;           // Pin D34 (Solo entrada, sin resistencias internas)
const float R_KNOWN = 43000.0;       // Tu resistencia fija en Ohmios (43 kΩ)
const float V_IN_MV = 3300.0;        // Voltaje de alimentación en milivoltios (3.3V)

// --- VARIABLES DEL FILTRO EMA (Suavizado de señal) ---
const float ALPHA_FILTRO = 0.1;      
float voltajeFiltrado_mV = 0.0;      

// --- CONSTANTES DE CALIBRACIÓN LINEAL (Conductancia -> Fuerza) ---
const float PENDIENTE_CALIBRACION = 1.0; 
const float INTERCEPTO_CALIBRACION = 0.0; 

void setup() {
  Serial.begin(115200);
  
  // Configurar la atenuación del ADC a 11dB (para leer hasta ~3.1V con seguridad)
  analogSetAttenuation(ADC_11db);
  
  // Inicializar el filtro con la primera lectura para evitar rampa de inicio
  voltajeFiltrado_mV = analogReadMilliVolts(PIN_SENSOR);
  
  Serial.println("Iniciando sistema de medición de fuerza...");
  
  // ¡Actualizado! Se añade el encabezado del valor bruto
  Serial.println("Tiempo(ms), ValorBruto(0-4095), Voltaje(mV), Resistencia(Ohm), Conductancia(uS), Fuerza");
}

void loop() {
  // 1. ADQUISICIÓN DE DATOS BRUTOS Y CALIBRADOS
  // Lectura analógica cruda de 12 bits (0 a 4095)
  int valorAnalogicoBruto = analogRead(PIN_SENSOR);
  
  // Lectura del voltaje real en milivoltios usando la calibración interna de la ESP32
  float lectura_mV = analogReadMilliVolts(PIN_SENSOR);

  // 2. FILTRADO DIGITAL (EMA) al voltaje
  voltajeFiltrado_mV = (ALPHA_FILTRO * lectura_mV) + ((1.0 - ALPHA_FILTRO) * voltajeFiltrado_mV);

  if (voltajeFiltrado_mV < 5.0) {
    voltajeFiltrado_mV = 0.0;
  }

  // Variables para los cálculos físicos
  float resistenciaSensor_Ohm = 0.0;
  float conductancia_uS = 0.0; 
  float fuerza = 0.0;

  // 3. CÁLCULO FÍSICO
  if (voltajeFiltrado_mV > 0.0) {
    resistenciaSensor_Ohm = R_KNOWN * ((V_IN_MV / voltajeFiltrado_mV) - 1.0);
    conductancia_uS = 1000000.0 / resistenciaSensor_Ohm;
    fuerza = (conductancia_uS * PENDIENTE_CALIBRACION) + INTERCEPTO_CALIBRACION;
  }

  // 4. ENVÍO DE DATOS
  Serial.print(millis());
  Serial.print(",");
  
  // ¡Actualizado! Impresión del valor analógico en bruto
  Serial.print(valorAnalogicoBruto);
  Serial.print(",");
  
  Serial.print(voltajeFiltrado_mV);
  Serial.print(",");
  Serial.print(resistenciaSensor_Ohm);
  Serial.print(",");
  Serial.print(conductancia_uS);
  Serial.print(",");
  Serial.println(fuerza);

  // Pausa de 20ms (aprox. 50 muestras por segundo)
  delay(20); 
}