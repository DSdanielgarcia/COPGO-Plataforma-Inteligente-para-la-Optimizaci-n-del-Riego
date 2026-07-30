import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import '../../../core/theme/app_theme.dart';
import '../../../data/models/parcela.dart';
import '../../../data/providers/parcel_provider.dart';
import '../../widgets/shared_widgets.dart';

class WeatherDashboardScreen extends ConsumerWidget {
  const WeatherDashboardScreen({super.key});

  Future<void> _detectCurrentLocation(BuildContext context, WidgetRef ref) async {
    try {
      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
        if (permission == LocationPermission.denied) {
          throw 'Permiso de ubicación denegado';
        }
      }
      
      if (permission == LocationPermission.deniedForever) {
        throw 'Permiso denegado permanentemente';
      }

      Position position = await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high
      );
      
      ref.read(weatherLocationProvider.notifier).state = {
        'lat': position.latitude,
        'lon': position.longitude,
      };
      
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('✅ Clima actualizado a tu ubicación actual')),
      );
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('❌ Error GPS: $e')),
      );
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final parcelsAsync = ref.watch(parcelsStreamProvider);
    final manualLocation = ref.watch(weatherLocationProvider);
    
    return parcelsAsync.when(
      data: (parcels) {
        double targetLat, targetLon;
        String locationName;

        if (manualLocation != null) {
          targetLat = manualLocation['lat']!;
          targetLon = manualLocation['lon']!;
          locationName = "Tu Ubicación";
        } else if (parcels.isNotEmpty) {
          final selectedId = ref.watch(selectedParcelIdProvider) ?? parcels.first.id;
          final parcel = parcels.firstWhere((p) => p.id == selectedId, orElse: () => parcels.first);
          targetLat = parcel.latitude;
          targetLon = parcel.longitude;
          locationName = parcel.name.isEmpty ? "Huerto" : parcel.name;
        } else {
          return Scaffold(
            backgroundColor: AppColors.background,
            appBar: const CopgoAppBar(title: 'Clima', showBack: true),
            body: Center(
              child: Padding(
                padding: const EdgeInsets.all(24.0),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Icon(Icons.cloud_off_rounded, size: 64, color: AppColors.textTertiary),
                    const SizedBox(height: 16),
                    const Text('No hay parcelas registradas para obtener clima.', textAlign: TextAlign.center),
                    const SizedBox(height: 24),
                    ElevatedButton.icon(
                      onPressed: () => _detectCurrentLocation(context, ref),
                      icon: const Icon(Icons.my_location_rounded),
                      label: const Text('Detectar mi ubicación'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppColors.primaryGreen,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        }
        
        final weatherAsync = ref.watch(weatherDataProvider('$targetLat,$targetLon'));

        return Scaffold(
          backgroundColor: AppColors.background,
          body: SafeArea(
            child: CustomScrollView(
              physics: const BouncingScrollPhysics(),
              slivers: [
                _buildSliverAppBar(context, ref, locationName),
                SliverToBoxAdapter(
                  child: weatherAsync.when(
                    data: (data) => Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _buildCurrentWeatherCard(context, data, locationName),
                        const SectionLabel(text: 'Detalles del Día'),
                        _buildWeatherMetricsGrid(data),
                        const SectionLabel(text: 'Pronóstico 7 Días'),
                        _buildExtendedForecastList(context, data['forecast'] ?? []),
                        const SizedBox(height: 100), 
                      ],
                    ),
                    loading: () => const SizedBox(
                      height: 400,
                      child: Center(child: CircularProgressIndicator()),
                    ),
                    error: (e, __) => Center(
                      child: Padding(
                        padding: const EdgeInsets.all(40.0),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.error_outline_rounded, color: AppColors.danger, size: 48),
                            const SizedBox(height: 16),
                            Text('Error cargando clima: $e', textAlign: TextAlign.center),
                            const SizedBox(height: 20),
                            ElevatedButton(
                              onPressed: () => ref.invalidate(weatherDataProvider('$targetLat,$targetLon')),
                              child: const Text('Reintentar'),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
          bottomNavigationBar: AgrotechBottomNav(
            selectedIndex: 3,
            onTap: (i) {
              if (i == 3) return;
              Navigator.of(context).popUntil((route) => route.isFirst);
            },
          ),
        );
      },
      loading: () => const Scaffold(body: Center(child: CircularProgressIndicator())),
      error: (e, __) => Scaffold(body: Center(child: Text('Error: $e'))),
    );
  }

  Widget _buildSliverAppBar(BuildContext context, WidgetRef ref, String locationName) {
    return SliverAppBar(
      expandedHeight: 120,
      pinned: true,
      backgroundColor: AppColors.darkGreen,
      leading: IconButton(
        icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18, color: Colors.white),
        onPressed: () => Navigator.pop(context),
      ),
      actions: [
        IconButton(
          icon: const Icon(Icons.my_location_rounded, color: Colors.white),
          onPressed: () => _detectCurrentLocation(context, ref),
          tooltip: 'Detectar mi ubicación',
        ),
      ],
      flexibleSpace: FlexibleSpaceBar(
        title: Text('copgo Weather ($locationName)', 
          style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14, color: Colors.white),
          overflow: TextOverflow.ellipsis,
        ),
        centerTitle: true,
      ),
    );
  }

  Widget _buildCurrentWeatherCard(BuildContext context, Map<String, dynamic> data, String location) {
    return Container(
      margin: const EdgeInsets.all(16),
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: Theme.of(context).cardTheme.color,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: AppColors.primaryGreen.withOpacity(0.1)),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.03), blurRadius: 20, offset: const Offset(0, 10))],
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(location, style: AppTextStyles.caption(context).copyWith(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text('${data['temp']?.toInt() ?? 0}°C', 
                    style: const TextStyle(fontSize: 48, fontWeight: FontWeight.w900, letterSpacing: -2)),
                ),
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(color: AppColors.pastelGreen, borderRadius: BorderRadius.circular(20)),
                  child: Text((data['condition'] ?? 'Despejado').toUpperCase(), 
                    style: const TextStyle(color: AppColors.primaryGreen, fontWeight: FontWeight.w900, fontSize: 10, letterSpacing: 0.5)),
                ),
              ],
            ),
          ),
          Icon(_getWeatherIcon(data['condition'] ?? ''), size: 70, color: AppColors.amber),
        ],
      ),
    );
  }

  Widget _buildWeatherMetricsGrid(Map<String, dynamic> data) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: GridView.count(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        crossAxisCount: 2,
        crossAxisSpacing: 12,
        mainAxisSpacing: 12,
        childAspectRatio: 2.2, 
        children: [
          _buildMetricCard('Humedad', '${data['humidity'] ?? 0}%', Icons.water_drop_outlined, Colors.blue),
          _buildMetricCard('Viento', '${data['ws'] ?? 0} km/h', Icons.air_rounded, Colors.teal),
          _buildMetricCard('Prob. Lluvia', '${data['precip'] ?? 0}%', Icons.umbrella_outlined, Colors.indigo),
          _buildMetricCard('Radiación', '${data['rs'] ?? 0} W/m²', Icons.wb_sunny_outlined, Colors.orange),
        ],
      ),
    );
  }

  Widget _buildMetricCard(String label, String val, IconData icon, Color color) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white, 
        borderRadius: BorderRadius.circular(20), 
        border: Border.all(color: AppColors.border.withOpacity(0.5), width: 0.5)
      ),
      child: Row(
        children: [
          Container(padding: const EdgeInsets.all(6), decoration: BoxDecoration(color: color.withOpacity(0.1), shape: BoxShape.circle), child: Icon(icon, color: color, size: 16)),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                FittedBox(fit: BoxFit.scaleDown, child: Text(val, style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 14))),
                Text(label, style: const TextStyle(color: AppColors.textSecondary, fontSize: 9, fontWeight: FontWeight.bold)),
              ],
            ),
          )
        ],
      ),
    );
  }

  Widget _buildExtendedForecastList(BuildContext context, List forecast) {
    return ListView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      padding: const EdgeInsets.symmetric(horizontal: 16),
      itemCount: forecast.length,
      itemBuilder: (context, i) {
        final day = forecast[i];
        return Container(
          margin: const EdgeInsets.only(bottom: 8),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: BoxDecoration(
            color: Colors.white, 
            borderRadius: BorderRadius.circular(16), 
            border: Border.all(color: AppColors.border.withOpacity(0.5), width: 0.5)
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(day['date'] ?? '', style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
              Row(
                children: [
                  Icon(_getWeatherIcon(day['condition'] ?? ''), color: AppColors.primaryGreen, size: 18),
                  const SizedBox(width: 12),
                  Text('${day['temp_max']?.toInt() ?? 0}°', style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 14)),
                  const SizedBox(width: 8),
                  Text('${day['temp_min']?.toInt() ?? 0}°', style: const TextStyle(color: AppColors.textSecondary, fontSize: 12)),
                ],
              ),
            ],
          ),
        );
      },
    );
  }

  IconData _getWeatherIcon(String desc) {
    final d = desc.toLowerCase();
    if (d.contains('lluvia') || d.contains('chubasco')) return Icons.umbrella_rounded;
    if (d.contains('nublado')) return Icons.cloud_queue_rounded;
    if (d.contains('nieve')) return Icons.ac_unit_rounded;
    return Icons.wb_sunny_rounded;
  }
}
