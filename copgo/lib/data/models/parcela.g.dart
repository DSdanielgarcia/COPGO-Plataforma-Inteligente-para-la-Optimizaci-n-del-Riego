// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'parcela.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

DayRisk _$DayRiskFromJson(Map<String, dynamic> json) => DayRisk(
      dayLabel: json['dayLabel'] as String,
      riskPct: (json['riskPct'] as num).toDouble(),
    );

Map<String, dynamic> _$DayRiskToJson(DayRisk instance) => <String, dynamic>{
      'dayLabel': instance.dayLabel,
      'riskPct': instance.riskPct,
    };

HumidityPoint _$HumidityPointFromJson(Map<String, dynamic> json) =>
    HumidityPoint(
      dayLabel: json['dayLabel'] as String,
      humidity: (json['humidity'] as num).toDouble(),
      isPrediction: json['isPrediction'] as bool? ?? false,
    );

Map<String, dynamic> _$HumidityPointToJson(HumidityPoint instance) =>
    <String, dynamic>{
      'dayLabel': instance.dayLabel,
      'humidity': instance.humidity,
      'isPrediction': instance.isPrediction,
    };

Parcela _$ParcelaFromJson(Map<String, dynamic> json) => Parcela(
      id: json['id'] as String,
      name: json['name'] as String,
      hectares: (json['hectares'] as num).toDouble(),
      squareMeters: (json['squareMeters'] as num).toDouble(),
      location: json['location'] as String,
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      humidity: (json['humidity'] as num).toDouble(),
      soilTemp: (json['soilTemp'] as num).toDouble(),
      status: $enumDecode(_$HydricStatusEnumMap, json['status']),
      irrigationActive: json['irrigationActive'] as bool,
      mode: $enumDecode(_$OperationModeEnumMap, json['mode']),
      sensorId: json['sensorId'] as String,
      sensorOnline: json['sensorOnline'] as bool,
      lastReading: DateTime.parse(json['lastReading'] as String),
      weekRisk: (json['weekRisk'] as List<dynamic>)
          .map((e) => DayRisk.fromJson(e as Map<String, dynamic>))
          .toList(),
      humidityHistory: (json['humidityHistory'] as List<dynamic>)
          .map((e) => HumidityPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      weatherTemp: (json['weatherTemp'] as num).toDouble(),
      weatherDesc: json['weatherDesc'] as String,
      predictions: (json['predictions'] as Map<String, dynamic>?)?.map(
        (k, e) => MapEntry(k, (e as num).toDouble()),
      ),
      irrigationRecommendation: json['irrigationRecommendation'] as String?,
      suggestedDurationMin: (json['suggestedDurationMin'] as num?)?.toInt(),
      estimatedLiters: (json['estimatedLiters'] as num?)?.toDouble(),
    );

Map<String, dynamic> _$ParcelaToJson(Parcela instance) => <String, dynamic>{
      'id': instance.id,
      'name': instance.name,
      'hectares': instance.hectares,
      'squareMeters': instance.squareMeters,
      'location': instance.location,
      'latitude': instance.latitude,
      'longitude': instance.longitude,
      'humidity': instance.humidity,
      'soilTemp': instance.soilTemp,
      'status': _$HydricStatusEnumMap[instance.status]!,
      'irrigationActive': instance.irrigationActive,
      'mode': _$OperationModeEnumMap[instance.mode]!,
      'sensorId': instance.sensorId,
      'sensorOnline': instance.sensorOnline,
      'lastReading': instance.lastReading.toIso8601String(),
      'weekRisk': instance.weekRisk,
      'humidityHistory': instance.humidityHistory,
      'weatherTemp': instance.weatherTemp,
      'weatherDesc': instance.weatherDesc,
      'predictions': instance.predictions,
      'irrigationRecommendation': instance.irrigationRecommendation,
      'suggestedDurationMin': instance.suggestedDurationMin,
      'estimatedLiters': instance.estimatedLiters,
    };

const _$HydricStatusEnumMap = {
  HydricStatus.normal: 'normal',
  HydricStatus.riesgo: 'riesgo',
  HydricStatus.sequia: 'sequia',
  HydricStatus.critico: 'critico',
  HydricStatus.offline: 'offline',
};

const _$OperationModeEnumMap = {
  OperationMode.ahorro: 'ahorro',
  OperationMode.normal: 'normal',
  OperationMode.intensivo: 'intensivo',
};
