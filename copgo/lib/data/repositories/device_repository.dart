import 'package:cloud_firestore/cloud_firestore.dart';
import '../../core/config/api_config.dart';
import '../models/parcel_device.dart';

class DeviceRepository {
  final FirebaseFirestore _db = FirebaseFirestore.instance;

  Future<void> registerDevice({
    required String parcelaId,
    required String deviceId,
    required String ssid,
    required double lat,
    required double lon,
  }) async {
    final device = ParcelDevice(
      deviceId: deviceId,
      parcelaId: parcelaId,
      tipo: 'ESP32',
      ssid: ssid,
      apiUrl: ApiConfig.baseUrl,
      lat: lat,
      lon: lon,
      status: 'configurando',
      firmwareVersion: '2.0.0',
      createdAt: DateTime.now(),
      updatedAt: DateTime.now(),
    );

    final deviceRef = _db
        .collection('parcels')
        .doc(parcelaId)
        .collection('devices')
        .doc(deviceId);

    await deviceRef.set(device.toMap());
    
    // También actualizamos el sensor_id en el documento principal de la parcela
    await _db.collection('parcels').doc(parcelaId).update({
      'sensor_id': deviceId,
      'updated_at': FieldValue.serverTimestamp(),
    });
  }
}
