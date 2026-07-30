import 'package:cloud_firestore/cloud_firestore.dart';
import '../models/parcela.dart';

class FirestoreService {
  final FirebaseFirestore _db = FirebaseFirestore.instance;

  Stream<List<Parcela>> getParcels() {
    return _db.collection('parcels').snapshots().map((snapshot) {
      return snapshot.docs
          .where((doc) => (doc.data() as Map)['deleted'] != true)
          .map((doc) {
        final data = doc.data() as Map<String, dynamic>;
        data['id'] = doc.id;
        return _mapToParcela(data);
      }).toList();
    });
  }

  Stream<Parcela> getParcelDetail(String id) {
    return _db.collection('parcels').doc(id).snapshots().map((doc) {
      final data = doc.data() ?? {};
      if (data['deleted'] == true) {
        throw Exception('Parcela eliminada');
      }
      data['id'] = doc.id;
      return _mapToParcela(data);
    });
  }

  Future<void> softDeleteParcel(String parcelId) async {
    await _db.collection('parcels').doc(parcelId).update({
      'deleted': true,
      'status': 'deleted',
      'deleted_at': FieldValue.serverTimestamp(),
    });
  }

  Future<void> sendIrrigationCommand(String parcelId, bool activate) async {
    await _db.collection('parcels').doc(parcelId).update({
      'manual_irrigation_command': activate,
    });
  }

  Future<void> setIrrigationMode(String parcelId, String mode) async {
    await _db.collection('parcels').doc(parcelId).update({
      'irrigation_mode': mode,
    });
  }

  Future<void> setManualIrrigationState(String parcelId, bool active) async {
    await _db.collection('parcels').doc(parcelId).update({
      'manual_irrigation_state': active,
      'irrigation_mode': 'manual',
    });
  }

  Parcela _mapToParcela(Map<String, dynamic> data) {
    final lat = (data['location']?['lat'] ?? 0.0).toDouble();
    final lon = (data['location']?['lon'] ?? 0.0).toDouble();
    final squareMeters = (data['square_meters'] ?? 100.0).toDouble();

    return Parcela(
      id: data['id'] ?? '',
      name: data['name'] ?? data['nombre'] ?? 'Sin nombre',
      hectares: squareMeters / 10000.0,
      squareMeters: squareMeters,
      location: '$lat, $lon',
      latitude: lat,
      longitude: lon,
      humidity: (data['humedad_actual'] ?? 0.0).toDouble(),
      soilTemp: (data['temperatura'] ?? 0.0).toDouble(),
      status: _mapStatus(data['estado_actual'] ?? 'normal'),
      irrigationActive: data['riego_activo'] ?? false,
      irrigationMode: data['irrigation_mode'] ?? 'auto',
      mode: _mapMode(data['mode'] ?? 'normal'),
      sensorId: data['sensor_id'] ?? '',
      sensorOnline: data['sensor_online'] ?? false,
      lastReading: data['ultima_actualizacion'] != null 
          ? (data['ultima_actualizacion'] as Timestamp).toDate() 
          : DateTime.now(),
      weekRisk: _mapWeekRisk(data['riesgo_sequia'] as List?),
      humidityHistory: _mapHistory(data['historico'] as List?),
      weatherTemp: (data['temperatura'] ?? 0.0).toDouble(),
      weatherDesc: data['condicion_clima'] ?? 'Despejado',
      airHumidity: (data['humedad_aire'] ?? 0.0).toDouble(),
      windSpeed: (data['viento'] ?? 0.0).toDouble(),
      extendedForecast: (data['pronostico_extendido'] as List?)?.map((e) => Map<String, dynamic>.from(e)).toList(),
      predictions: _mapPredictions(data['predictions'] as Map?),
      irrigationRecommendation: data['riego']?['recommendation'],
      suggestedDurationMin: data['riego']?['duration_min'],
      estimatedLiters: (data['riego']?['estimated_liters'] ?? 0.0).toDouble(),
    );
  }

  HydricStatus _mapStatus(String status) {
    switch (status) {
      case 'estrés_hídrico':
      case 'water_stress':
        return HydricStatus.riesgo;
      case 'sequia':
        return HydricStatus.sequia;
      case 'critico':
        return HydricStatus.critico;
      case 'offline':
        return HydricStatus.offline;
      default:
        return HydricStatus.normal;
    }
  }

  OperationMode _mapMode(String mode) {
    switch (mode) {
      case 'ahorro':
        return OperationMode.ahorro;
      case 'intensivo':
        return OperationMode.intensivo;
      default:
        return OperationMode.normal;
    }
  }

  List<DayRisk> _mapWeekRisk(List? risks) {
    if (risks == null) return [];
    final days = ['Hoy', 'L', 'M', 'X', 'J', 'V', 'S'];
    return List.generate(risks.length, (i) {
      return DayRisk(
        dayLabel: days[i % days.length],
        riskPct: (risks[i] as num).toDouble() / 100.0,
      );
    });
  }

  List<HumidityPoint> _mapHistory(List? history) {
    if (history == null) return [];
    final days = ['L', 'M', 'X', 'J', 'V', 'S', 'D'];
    return List.generate(history.length, (i) {
      return HumidityPoint(
        dayLabel: days[i % days.length],
        humidity: (history[i] as num).toDouble(),
      );
    });
  }

  Map<String, double>? _mapPredictions(Map? preds) {
    if (preds == null) return null;
    return preds.map((k, v) => MapEntry(k.toString(), (v as num).toDouble()));
  }
}
