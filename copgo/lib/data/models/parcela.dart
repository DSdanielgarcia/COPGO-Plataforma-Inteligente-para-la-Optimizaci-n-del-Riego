import 'package:flutter/material.dart';
import 'package:json_annotation/json_annotation.dart';
import '../../core/theme/app_theme.dart';

part 'parcela.g.dart';

// ─── Enums ────────────────────────────────────────────────────────────────────

enum HydricStatus { normal, riesgo, sequia, critico, offline }

enum OperationMode { ahorro, normal, intensivo }

// ─── HydricStatus helpers ─────────────────────────────────────────────────────

extension HydricStatusExt on HydricStatus {
  String get label {
    switch (this) {
      case HydricStatus.normal:   return 'Normal';
      case HydricStatus.riesgo:   return 'Riesgo';
      case HydricStatus.sequia:   return 'Sequía activa';
      case HydricStatus.critico:  return 'Crítico';
      case HydricStatus.offline:  return 'Offline';
    }
  }

  Color get color {
    switch (this) {
      case HydricStatus.normal:   return AppColors.primaryGreen;
      case HydricStatus.riesgo:   return AppColors.amber;
      case HydricStatus.sequia:   return AppColors.danger;
      case HydricStatus.critico:  return AppColors.danger;
      case HydricStatus.offline:  return AppColors.textSecondary;
    }
  }

  Color get bgColor {
    switch (this) {
      case HydricStatus.normal:   return AppColors.pastelGreen;
      case HydricStatus.riesgo:   return AppColors.amberPastel;
      case HydricStatus.sequia:   return AppColors.dangerPastel;
      case HydricStatus.critico:  return AppColors.dangerPastel;
      case HydricStatus.offline:  return const Color(0xFFF3F4F6);
    }
  }

  Color get borderColor {
    switch (this) {
      case HydricStatus.normal:   return const Color(0xFFA5D6A7);
      case HydricStatus.riesgo:   return const Color(0xFFFFE082);
      case HydricStatus.sequia:   return const Color(0xFFEF9A9A);
      case HydricStatus.critico:  return const Color(0xFFEF9A9A);
      case HydricStatus.offline:  return AppColors.border;
    }
  }

  Color get dotColor {
    switch (this) {
      case HydricStatus.normal:   return AppColors.primaryGreen;
      case HydricStatus.riesgo:   return AppColors.amber;
      case HydricStatus.sequia:   return AppColors.danger;
      case HydricStatus.critico:  return AppColors.danger;
      case HydricStatus.offline:  return AppColors.textSecondary;
    }
  }
}

// ─── Models ───────────────────────────────────────────────────────────────────

@JsonSerializable()
class DayRisk {
  final String dayLabel;
  final double riskPct; // 0.0 – 1.0

  const DayRisk({required this.dayLabel, required this.riskPct});

  Color get color {
    if (riskPct >= 0.7) return AppColors.danger;
    if (riskPct >= 0.45) return AppColors.amber;
    return AppColors.primaryGreen;
  }

  factory DayRisk.fromJson(Map<String, dynamic> json) => _$DayRiskFromJson(json);
  Map<String, dynamic> toJson() => _$DayRiskToJson(this);
}

@JsonSerializable()
class HumidityPoint {
  final String dayLabel;
  final double humidity;     // 0–100
  final bool isPrediction;

  const HumidityPoint({
    required this.dayLabel,
    required this.humidity,
    this.isPrediction = false,
  });

  factory HumidityPoint.fromJson(Map<String, dynamic> json) => _$HumidityPointFromJson(json);
  Map<String, dynamic> toJson() => _$HumidityPointToJson(this);
}

@JsonSerializable()
class Parcela {
  final String id;
  final String name;
  final double hectares;
  final double squareMeters;
  final String location;
  final double latitude;
  final double longitude;
  final double humidity;        // 0–100
  final double soilTemp;
  final HydricStatus status;
  final bool irrigationActive;
  final String? irrigationMode;
  final OperationMode mode;
  final String sensorId;
  final bool sensorOnline;
  final DateTime lastReading;
  final List<DayRisk> weekRisk;
  final List<HumidityPoint> humidityHistory;
  final double weatherTemp;
  final String weatherDesc;
  final double? airHumidity;
  final double? windSpeed;
  final List<Map<String, dynamic>>? extendedForecast;
  
  // Prediction fields
  final Map<String, double>? predictions;
  final String? irrigationRecommendation;
  final int? suggestedDurationMin;
  final double? estimatedLiters;

  const Parcela({
    required this.id,
    required this.name,
    required this.hectares,
    required this.squareMeters,
    required this.location,
    required this.latitude,
    required this.longitude,
    required this.humidity,
    required this.soilTemp,
    required this.status,
    required this.irrigationActive,
    this.irrigationMode,
    required this.mode,
    required this.sensorId,
    required this.sensorOnline,
    required this.lastReading,
    required this.weekRisk,
    required this.humidityHistory,
    required this.weatherTemp,
    required this.weatherDesc,
    this.airHumidity,
    this.windSpeed,
    this.extendedForecast,
    this.predictions,
    this.irrigationRecommendation,
    this.suggestedDurationMin,
    this.estimatedLiters,
  });

  factory Parcela.fromJson(Map<String, dynamic> json) => _$ParcelaFromJson(json);
  Map<String, dynamic> toJson() => _$ParcelaToJson(this);

  Parcela copyWith({
    String? id,
    String? name,
    double? hectares,
    double? squareMeters,
    String? location,
    double? latitude,
    double? longitude,
    double? humidity,
    double? soilTemp,
    HydricStatus? status,
    bool? irrigationActive,
    String? irrigationMode,
    OperationMode? mode,
    String? sensorId,
    bool? sensorOnline,
    DateTime? lastReading,
    List<DayRisk>? weekRisk,
    List<HumidityPoint>? humidityHistory,
    double? weatherTemp,
    String? weatherDesc,
    double? airHumidity,
    double? windSpeed,
    List<Map<String, dynamic>>? extendedForecast,
    Map<String, double>? predictions,
    String? irrigationRecommendation,
    int? suggestedDurationMin,
    double? estimatedLiters,
  }) {
    return Parcela(
      id: id ?? this.id,
      name: name ?? this.name,
      hectares: hectares ?? this.hectares,
      squareMeters: squareMeters ?? this.squareMeters,
      location: location ?? this.location,
      latitude: latitude ?? this.latitude,
      longitude: longitude ?? this.longitude,
      humidity: humidity ?? this.humidity,
      soilTemp: soilTemp ?? this.soilTemp,
      status: status ?? this.status,
      irrigationActive: irrigationActive ?? this.irrigationActive,
      irrigationMode: irrigationMode ?? this.irrigationMode,
      mode: mode ?? this.mode,
      sensorId: sensorId ?? this.sensorId,
      sensorOnline: sensorOnline ?? this.sensorOnline,
      lastReading: lastReading ?? this.lastReading,
      weekRisk: weekRisk ?? this.weekRisk,
      humidityHistory: humidityHistory ?? this.humidityHistory,
      weatherTemp: weatherTemp ?? this.weatherTemp,
      weatherDesc: weatherDesc ?? this.weatherDesc,
      airHumidity: airHumidity ?? this.airHumidity,
      windSpeed: windSpeed ?? this.windSpeed,
      extendedForecast: extendedForecast ?? this.extendedForecast,
      predictions: predictions ?? this.predictions,
      irrigationRecommendation: irrigationRecommendation ?? this.irrigationRecommendation,
      suggestedDurationMin: suggestedDurationMin ?? this.suggestedDurationMin,
      estimatedLiters: estimatedLiters ?? this.estimatedLiters,
    );
  }
}
