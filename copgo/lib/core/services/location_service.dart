import 'dart:async';
import 'package:geolocator/geolocator.dart';
import 'package:flutter/foundation.dart';

class LocationService {
  /// Obtiene la ubicación actual del dispositivo manejando permisos y estados del servicio.
  Future<Position?> getCurrentLocation() async {
    bool serviceEnabled;
    LocationPermission permission;

    // 1. Verificar si el servicio de ubicación está habilitado
    serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      // El servicio no está habilitado, no podemos continuar.
      throw 'El GPS está desactivado. Por favor, actívalo para detectar la parcela.';
    }

    // 2. Verificar permisos actuales
    permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      // Solicitar permisos si están denegados
      permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied) {
        // Los permisos fueron denegados de nuevo
        throw 'Permiso de ubicación denegado.';
      }
    }

    if (permission == LocationPermission.deniedForever) {
      // Permisos denegados permanentemente, no podemos solicitar.
      // Sugerir abrir la configuración de la app.
      throw 'El permiso de ubicación está bloqueado permanentemente. Por favor, habilítalo en los ajustes del sistema.';
    }

    // 3. Obtener la ubicación con un tiempo límite para evitar carga infinita
    try {
      return await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
        timeLimit: const Duration(seconds: 15),
      );
    } catch (e) {
      // Manejar el timeout específicamente
      if (e.toString().contains('TimeOutException') || e is TimeoutException) {
        // Intentar obtener la última ubicación conocida como fallback si hay timeout
        final lastKnown = await Geolocator.getLastKnownPosition();
        if (lastKnown != null) return lastKnown;
        
        throw 'Tiempo de espera agotado. No se pudo obtener la ubicación exacta del navegador o dispositivo.';
      }
      rethrow;
    }
  }

  /// Abre la configuración de ubicación del dispositivo
  Future<void> openLocationSettings() async {
    await Geolocator.openLocationSettings();
  }

  /// Abre la configuración de la aplicación
  Future<void> openAppSettings() async {
    await Geolocator.openAppSettings();
  }
}
