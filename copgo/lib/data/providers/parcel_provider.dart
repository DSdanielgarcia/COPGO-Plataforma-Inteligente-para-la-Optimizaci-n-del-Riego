import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/parcela.dart';
import '../services/api_service.dart';
import '../services/firestore_service.dart';

import '../repositories/device_repository.dart';
import '../services/esp32_provisioning_service.dart';
import '../../core/services/location_service.dart';

final apiServiceProvider = Provider((ref) => ApiService());
final firestoreServiceProvider = Provider((ref) => FirestoreService());
final deviceRepositoryProvider = Provider((ref) => DeviceRepository());
final provisioningServiceProvider = Provider((ref) => Esp32ProvisioningService());
final locationServiceProvider = Provider((ref) => LocationService());

final parcelsStreamProvider = StreamProvider<List<Parcela>>((ref) {
  return ref.watch(firestoreServiceProvider).getParcels();
});

final parcelDetailProvider = StreamProvider.family<Parcela, String>((ref, id) {
  return ref.watch(firestoreServiceProvider).getParcelDetail(id);
});

class PredictionNotifier extends StateNotifier<AsyncValue<void>> {
  final ApiService _api;
  final Ref _ref;
  Timer? _timer;

  PredictionNotifier(this._api, this._ref) : super(const AsyncValue.data(null));

  void startAutoRefresh(Parcela parcela) {
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 30), (_) {
      refreshPrediction(parcela);
    });
    
    // Automatically stop when the provider is destroyed
    _ref.onDispose(() {
      _timer?.cancel();
    });
  }

  void stopAutoRefresh() {
    _timer?.cancel();
  }

  Future<void> refreshPrediction(Parcela parcela) async {
    state = const AsyncValue.loading();
    try {
      await _api.getPrediction(
        sensorId: parcela.sensorId,
        parcelaId: parcela.id,
        humidity: parcela.humidity,
        flowRate: 0.0, // Assuming 0 for manual refresh from app
        pumpActive: false,
        valveActive: parcela.irrigationActive,
        lat: parcela.latitude,
        lon: parcela.longitude,
      );
      state = const AsyncValue.data(null);
    } catch (e, st) {
      state = AsyncValue.error(e, st);
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }
}

final predictionNotifierProvider = StateNotifierProvider<PredictionNotifier, AsyncValue<void>>((ref) {
  return PredictionNotifier(ref.watch(apiServiceProvider), ref);
});

// ─── Selected Parcel & Weather ───────────────────────────────────────────

final selectedParcelIdProvider = StateProvider<String?>((ref) => null);

final weatherLocationProvider = StateProvider<Map<String, double>?>((ref) => null);

// Using a unique String key "lat,lon" to avoid Map equality issues in Riverpod family
final weatherDataProvider = FutureProvider.family<Map<String, dynamic>, String>((ref, coordKey) async {
  final api = ref.watch(apiServiceProvider);
  final parts = coordKey.split(',');
  final lat = double.parse(parts[0]);
  final lon = double.parse(parts[1]);
  return api.getWeather(lat, lon);
});
