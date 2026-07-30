import 'package:cloud_firestore/cloud_firestore.dart';

class ParcelDevice {
  final String deviceId;
  final String parcelaId;
  final String tipo;
  final String ssid;
  final String apiUrl;
  final double lat;
  final double lon;
  final String status;
  final DateTime? ultimaConexion;
  final String firmwareVersion;
  final DateTime createdAt;
  final DateTime updatedAt;

  ParcelDevice({
    required this.deviceId,
    required this.parcelaId,
    required this.tipo,
    required this.ssid,
    required this.apiUrl,
    required this.lat,
    required this.lon,
    required this.status,
    this.ultimaConexion,
    required this.firmwareVersion,
    required this.createdAt,
    required this.updatedAt,
  });

  Map<String, dynamic> toMap() {
    return {
      'device_id': deviceId,
      'parcela_id': parcelaId,
      'tipo': tipo,
      'ssid': ssid,
      'api_url': apiUrl,
      'lat': lat,
      'lon': lon,
      'status': status,
      'ultima_conexion': ultimaConexion != null ? Timestamp.fromDate(ultimaConexion!) : null,
      'firmware_version': firmwareVersion,
      'created_at': Timestamp.fromDate(createdAt),
      'updated_at': Timestamp.fromDate(updatedAt),
    };
  }
}
