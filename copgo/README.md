# 🌿 AGROTECH — Sistema de Riego Inteligente con IA

App Flutter para monitoreo y control de riego en zonas áridas del norte de México.
Conectada a sensores ESP32, modelos ML y API FastAPI.

---

## 📁 Estructura del proyecto

```
lib/
├── main.dart                          # Entry point
├── core/
│   └── theme/
│       └── app_theme.dart             # Design system completo
├── data/
│   └── models/
│       └── parcela.dart               # Modelos + mock data
└── presentation/
    ├── screens/
    │   ├── dashboard/
    │   │   └── dashboard_screen.dart  # Pantalla 1: Grid de parcelas
    │   └── parcela_detail/
    │       └── parcela_detail_screen.dart  # Pantalla 2: Detalle
    └── widgets/
        ├── shared_widgets.dart        # AiBadge, StatusBadge, HumidityBar, BottomNav
        ├── parcela_card.dart          # Card del grid principal
        ├── kpi_card.dart              # Card de métricas
        ├── humidity_chart.dart        # Gráfica con predicción IA (CustomPainter)
        └── risk_week_bar.dart         # Barras de riesgo 7 días
```

---

## 🎨 Design System

| Token         | Valor         | Uso                      |
|---------------|---------------|--------------------------|
| darkGreen     | #1A3A2A       | Headers, nav inferior    |
| primaryGreen  | #2E7D32       | Botones CTA, normal      |
| lightGreen    | #A8D8A8       | Textos sobre verde oscuro|
| waterBlue     | #1565C0       | Humedad, agua            |
| amber         | #FF9800       | Riesgo medio             |
| danger        | #F44336       | Sequía, crítico          |
| background    | #F5F5F0       | Fondo general            |

### Estados hídricos
- 🟢 **Normal** → verde / pastel verde
- 🟠 **Riesgo** → ámbar / pastel ámbar  
- 🔴 **Sequía** → rojo / pastel rojo
- ⚫ **Offline** → gris

---

## 🚀 Setup rápido

```bash
# 1. Clonar e instalar dependencias
flutter pub get

# 2. Ejecutar en modo desarrollo
flutter run

# 3. Build para Android
flutter build apk --release
```

---

## 🔌 Próxima integración — FastAPI + ESP32

### Endpoints que consumirá la app

```
GET  /api/parcelas                    # Lista todas las parcelas
GET  /api/parcelas/{id}               # Detalle de una parcela
GET  /api/parcelas/{id}/humedad       # Historial de humedad
GET  /api/parcelas/{id}/prediccion    # Predicción IA 7 días
POST /api/parcelas/{id}/riego         # Activar/desactivar riego
GET  /api/alertas                     # Alertas activas
```

### Reemplazar mock data

En `lib/data/models/parcela.dart`, reemplaza `mockParcelas` por:

```dart
// lib/data/repositories/parcela_repository.dart
class ParcelaRepository {
  final Dio _dio;
  
  Future<List<Parcela>> getParcelas() async {
    final res = await _dio.get('/api/parcelas');
    return (res.data as List).map((j) => Parcela.fromJson(j)).toList();
  }
}
```

### MQTT para tiempo real (ESP32)

```dart
// lib/services/mqtt_service.dart
client.subscribe('agrotech/sensor/+/humidity', MqttQos.atLeastOnce);
client.updates!.listen((messages) {
  final msg = messages[0].payload as MqttPublishMessage;
  // actualizar estado con Riverpod
});
```

---

## 📱 Pantallas implementadas

- [x] Dashboard — grid de parcelas con estado semántico
- [x] Parcela Detail — métricas, gráfica IA, riesgo 7 días, modos, CTA riego
- [ ] Login / Registro
- [ ] Predicciones IA (pantalla dedicada)
- [ ] Historial detallado
- [ ] Alertas
- [ ] Configuración de umbrales
- [ ] Perfil de usuario

---

## 🧠 Modelo de predicción IA

La gráfica en `humidity_chart.dart` ya soporta puntos con `isPrediction: true`.
Conectar con endpoint `/api/parcelas/{id}/prediccion` que retorne:

```json
{
  "predictions": [
    { "date": "2026-05-04", "humidity": 22, "confidence": 0.87 },
    { "date": "2026-05-05", "humidity": 18, "confidence": 0.81 }
  ]
}
```
