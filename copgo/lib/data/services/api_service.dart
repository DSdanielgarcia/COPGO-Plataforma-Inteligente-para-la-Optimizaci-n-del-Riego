import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import '../../core/config/api_config.dart';

/// Servicio encargado de la comunicación con la API de copgo desplegada en Cloud Run.
class ApiService {
  late final Dio _dio;

  ApiService() {
    _dio = Dio(BaseOptions(
      baseUrl: ApiConfig.baseUrl,
      connectTimeout: const Duration(seconds: ApiConfig.connectTimeout),
      receiveTimeout: const Duration(seconds: ApiConfig.receiveTimeout),
      headers: ApiConfig.defaultHeaders,
    ));

    // Añadimos interceptor para debugging en consola
    if (kDebugMode) {
      _dio.interceptors.add(LogInterceptor(
        requestBody: true,
        responseBody: true,
        logPrint: (obj) => debugPrint('🌐 API_LOG: $obj'),
      ));
    }
  }

  /// Obtiene una predicción enriquecida para el tablero y el ESP32.
  Future<Map<String, dynamic>> getPrediction({
    required String sensorId,
    required String parcelaId,
    required double humidity,
    required double flowRate,
    required bool pumpActive,
    required bool valveActive,
    required double lat,
    required double lon,
  }) async {
    try {
      final response = await _dio.post('/iot/predict', data: {
        'sensor_id':      sensorId,
        'parcela_id':     parcelaId,
        'humedad_mm':     humidity,
        'caudal_l_min':   flowRate,
        'bomba_activa':   pumpActive,
        'valvula_activa': valveActive,
        'timestamp':      DateTime.now().millisecondsSinceEpoch,
        'lat':            lat,
        'lon':            lon,
      });

      if (response.statusCode == 200) {
        return response.data;
      } else {
        throw Exception('Error del servidor (${response.statusCode}): No se pudo obtener la predicción');
      }
    } on DioException catch (e) {
      throw _handleDioError(e);
    } catch (e) {
      throw Exception('Error inesperado: $e');
    }
  }

  /// Obtiene los datos del clima real desde la API basados en coordenadas.
  Future<Map<String, dynamic>> getWeather(double lat, double lon) async {
    try {
      final response = await _dio.get('/weather/$lat/$lon');
      if (response.statusCode == 200) {
        return response.data;
      } else {
        throw Exception('Error del servidor: No se pudieron obtener los datos climáticos');
      }
    } on DioException catch (e) {
      throw _handleDioError(e);
    } catch (e) {
      throw Exception('Error al conectar con el servicio de clima: $e');
    }
  }

  /// Registra una nueva parcela en el sistema.
  Future<String> createParcel(Map<String, dynamic> data) async {
    try {
      // DEBUG: Validamos que la URL sea la correcta antes de disparar
      debugPrint('🌐 API_CALL: Registrando parcela en ${ApiConfig.baseUrl}/parcels/create');
      
      final response = await _dio.post('/parcels/create', data: {
        'nombre': data['nombre'],
        'metros_cuadrados': data['square_meters'],
        'lat': data['lat'],
        'lon': data['lon'],
        'foto_url': data['foto_url'],
        'sensor_id': data['sensor_id'],
      });
      
      if (response.statusCode == 200 && response.data['ok'] == true) {
        return response.data['parcel_id'];
      } else {
        throw Exception('Error al registrar parcela: Respuesta inválida del servidor');
      }
    } on DioException catch (e) {
      // Si hay un error de CORS o conexión en Web, esto lo capturará
      throw _handleDioError(e);
    } catch (e) {
      throw Exception('Error al crear la parcela: $e');
    }
  }

  /// Manejador centralizado de errores de red (Dio).
  Exception _handleDioError(DioException e) {
    if (e.type == DioExceptionType.connectionTimeout || 
        e.type == DioExceptionType.receiveTimeout) {
      return Exception('Tiempo de espera agotado. Verifique su conexión a internet.');
    } else if (e.type == DioExceptionType.badResponse) {
      final detail = e.response?.data?['detail'] ?? 'Error desconocido';
      return Exception('Error del servidor (${e.response?.statusCode}): $detail');
    } else if (e.type == DioExceptionType.connectionError) {
      return Exception('No se pudo establecer conexión con copgo Cloud API. Verifique que la URL sea correcta.');
    } else if (e.response?.statusCode == 0) {
       return Exception('Fallo de conexión (CORS o red). Verifique el despliegue de la API.');
    }
    return Exception('Error de red: ${e.message}');
  }
}
