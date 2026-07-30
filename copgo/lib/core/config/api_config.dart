/// Global API configuration for COPGO.
class ApiConfig {
  /// Cloud Run is the default. Override with:
  /// flutter run --dart-define=API_BASE_URL=http://IP_LOCAL_DE_LA_PC:8000
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://copgo-api-298029391170.us-central1.run.app',
  );

  /// Endpoint for regular predictions.
  static const String predict = '$baseUrl/predict';

  /// Endpoint for IoT predictions from ESP32.
  static const String iotPredict = '$baseUrl/iot/predict';

  /// Parcel endpoints.
  static const String parcels = '$baseUrl/parcels';
  static const String createParcel = '$baseUrl/parcels/create';

  /// Weather endpoints.
  static const String weather = '$baseUrl/weather';

  static String weatherUrl(double lat, double lon) => '$weather/$lat/$lon';

  static const Map<String, String> defaultHeaders = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
  };

  static const int connectTimeout = 15;
  static const int receiveTimeout = 15;

  /// Fixed AP address exposed by the ESP32 while provisioning.
  static const String esp32SetupUrl = String.fromEnvironment(
    'ESP32_SETUP_URL',
    defaultValue: 'http://192.168.4.1',
  );
  static const String esp32ConfigEndpoint = '$esp32SetupUrl/config';
}
