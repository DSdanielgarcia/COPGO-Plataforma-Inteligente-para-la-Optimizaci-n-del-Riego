import 'package:dio/dio.dart';
import '../../core/config/api_config.dart';

class Esp32ProvisioningService {
  final Dio _dio = Dio(BaseOptions(
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 15),
  ));

  Future<Map<String, dynamic>> sendConfig({
    required String ssid,
    required String password,
    required String parcelaId,
    required double lat,
    required double lon,
  }) async {
    try {
      final response = await _dio.post(
        ApiConfig.esp32ConfigEndpoint,
        data: {
          'ssid': ssid,
          'password': password,
          'parcela_id': parcelaId,
          'api_url': ApiConfig.baseUrl,
          'lat': lat,
          'lon': lon,
        },
        options: Options(
          headers: {'Content-Type': 'application/json'},
        ),
      );

      if (response.statusCode == 200) {
        return Map<String, dynamic>.from(response.data);
      } else {
        throw Exception('El ESP32 respondió con error: ${response.statusCode}');
      }
    } on DioException catch (e) {
      if (e.type == DioExceptionType.connectionTimeout) {
        throw Exception('Tiempo de espera agotado. ¿Estás conectado a la red COPGO-SETUP?');
      }
      throw Exception('No se pudo comunicar con el ESP32: ${e.message}');
    } catch (e) {
      throw Exception('Error inesperado: $e');
    }
  }
}
