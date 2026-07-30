import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/theme/app_theme.dart';
import '../../../data/models/parcela.dart';
import '../../../data/providers/parcel_provider.dart';
import '../../widgets/kpi_card.dart';
import '../../widgets/humidity_chart.dart';
import '../../widgets/risk_week_bar.dart';
import '../../widgets/shared_widgets.dart';
import '../provisioning/esp32_provisioning_screen.dart';

class ParcelaDetailScreen extends ConsumerStatefulWidget {
  final String parcelaId;

  const ParcelaDetailScreen({super.key, required this.parcelaId});

  @override
  ConsumerState<ParcelaDetailScreen> createState() => _ParcelaDetailScreenState();
}

class _ParcelaDetailScreenState extends ConsumerState<ParcelaDetailScreen> {
  int _navIndex = 1;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(selectedParcelIdProvider.notifier).state = widget.parcelaId;

      final parcelaAsync = ref.read(parcelDetailProvider(widget.parcelaId));
      parcelaAsync.whenData((p) {
        ref.read(predictionNotifierProvider.notifier).startAutoRefresh(p);
      });
    });
  }

  @override
  void dispose() {
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final parcelaAsync = ref.watch(parcelDetailProvider(widget.parcelaId));
    final predictionStatus = ref.watch(predictionNotifierProvider);
    final theme = Theme.of(context);

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      body: SafeArea(
        child: parcelaAsync.when(
          data: (p) => Column(
            children: [
              _buildHeader(p, predictionStatus.isLoading),
              Expanded(child: _buildBody(p)),
            ],
          ),
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, st) => Center(child: Text('Error: $e')),
        ),
      ),
      bottomNavigationBar: AgrotechBottomNav(
        selectedIndex: _navIndex,
        onTap: (i) => setState(() => _navIndex = i),
        hasAlert: parcelaAsync.maybeWhen(
          data: (p) => p.status != HydricStatus.normal,
          orElse: () => false,
        ),
      ),
    );
  }

  Widget _buildHeader(Parcela p, bool isLoading) {
    return Container(
      color: AppColors.darkGreen,
      padding: const EdgeInsets.fromLTRB(8, 8, 12, 12),
      child: Row(
        children: [
          IconButton(
            icon: const Icon(Icons.arrow_back_ios_new_rounded, color: AppColors.lightGreen, size: 18),
            onPressed: () => Navigator.pop(context),
          ),
          Expanded(
            child: Text(
              '${p.name} — copgo',
              style: const TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          if (isLoading)
            const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(strokeWidth: 2, valueColor: AlwaysStoppedAnimation<Color>(AppColors.lightGreen)),
            ),
          const SizedBox(width: 8),
          IconButton(
            icon: const Icon(Icons.refresh_rounded, color: AppColors.lightGreen, size: 20),
            onPressed: () => ref.read(predictionNotifierProvider.notifier).refreshPrediction(p),
            padding: EdgeInsets.zero,
            constraints: const BoxConstraints(),
          ),
          const SizedBox(width: 12),
          PopupMenuButton<String>(
            icon: const Icon(Icons.more_vert_rounded, color: AppColors.lightGreen, size: 20),
            padding: EdgeInsets.zero,
            constraints: const BoxConstraints(),
            onSelected: (val) {
              if (val == 'delete') _showDeleteConfirmation(p);
            },
            itemBuilder: (context) => [
              const PopupMenuItem(
                value: 'delete',
                child: Row(
                  children: [
                    Icon(Icons.delete_outline_rounded, color: AppColors.danger, size: 18),
                    SizedBox(width: 10),
                    Text('Eliminar Parcela', style: TextStyle(color: AppColors.danger, fontSize: 13, fontWeight: FontWeight.bold)),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildBody(Parcela p) {
    return SingleChildScrollView(
      physics: const BouncingScrollPhysics(),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildStatusBanner(p),
          const SectionLabel(text: 'Clima y Pronóstico'),
          _buildClimatePanel(p),
          const SectionLabel(text: 'Métricas del Suelo'),
          _buildKpiGrid(p),
          const SectionLabel(text: 'Gestión de Riego'),
          _buildManualControls(p),
          const SectionLabel(text: 'IA Forecast (Humedad %)'),
          _buildForecastRow(p),
          const SectionLabel(text: 'Historial de Sensores'),
          Padding(
            padding: AppSpacing.screenPad,
            child: HumidityChart(points: p.humidityHistory, criticalThreshold: 30),
          ),
          _buildTechnicalConfig(p),
          const SectionLabel(text: 'Zona de Peligro'),
          _buildDangerZone(p),
          const SizedBox(height: 48),
        ],
      ),
    );
  }

  Widget _buildDangerZone(Parcela p) {
    return Padding(
      padding: AppSpacing.screenPad,
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: AppColors.danger.withOpacity(0.05),
          borderRadius: AppRadius.cardRRect,
          border: Border.all(color: AppColors.danger.withOpacity(0.2), width: 1.5),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.warning_amber_rounded, color: AppColors.danger, size: 20),
                const SizedBox(width: 8),
                const Text(
                  'Eliminar Parcela',
                  style: TextStyle(
                    color: AppColors.danger,
                    fontWeight: FontWeight.bold,
                    fontSize: 14,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              'Esta acción marcará la parcela "${p.name}" como inactiva.',
              style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                onPressed: () => _showDeleteConfirmation(p),
                icon: const Icon(Icons.delete_forever_rounded, size: 18),
                label: const Text('ELIMINAR ESTA PARCELA'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: AppColors.danger,
                  side: const BorderSide(color: AppColors.danger),
                  padding: const EdgeInsets.symmetric(vertical: 12),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _showDeleteConfirmation(Parcela p) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Row(
          children: [
            Icon(Icons.warning_amber_rounded, color: AppColors.danger),
            SizedBox(width: 10),
            Text('¿Eliminar parcela?'),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('¿Estás seguro de que deseas eliminar "${p.name}"?'),
            const SizedBox(height: 12),
            const Text('• Se detendrán las predicciones automáticas.', style: TextStyle(fontSize: 12)),
            const Text('• Los sensores vinculados quedarán inactivos.', style: TextStyle(fontSize: 12)),
            const SizedBox(height: 16),
            const Text('Esta acción no se puede deshacer.', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('CANCELAR', style: TextStyle(color: AppColors.textSecondary)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.danger,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
              elevation: 0,
            ),
            onPressed: () {
              Navigator.pop(context);
              _performDelete(p);
            },
            child: const Text('ELIMINAR', style: TextStyle(fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }

  Future<void> _performDelete(Parcela p) async {
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (context) => const Center(child: CircularProgressIndicator()),
    );

    try {
      await ref.read(firestoreServiceProvider).softDeleteParcel(p.id);
      
      if (mounted) {
        Navigator.pop(context); 
        Navigator.pop(context); 
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('✅ Parcela eliminada correctamente'),
            backgroundColor: AppColors.primaryGreen,
            behavior: SnackBarBehavior.floating,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        Navigator.pop(context); 
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('❌ Error al eliminar: $e'),
            backgroundColor: AppColors.danger,
            behavior: SnackBarBehavior.floating,
          ),
        );
      }
    }
  }

  Widget _buildClimatePanel(Parcela p) {
    return Padding(
      padding: AppSpacing.screenPad,
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: AppRadius.cardRRect,
          border: Border.all(color: AppColors.primaryGreen.withOpacity(0.08), width: 1.5),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.02),
              blurRadius: 15,
              offset: const Offset(0, 5),
            ),
          ],
        ),
        child: Column(
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(
                          '${p.weatherTemp.toInt()}°C',
                          style: const TextStyle(fontSize: 48, fontWeight: FontWeight.w800, color: AppColors.textPrimary, letterSpacing: -1),
                        ),
                      ),
                      Text(
                        p.weatherDesc.toUpperCase(),
                        style: const TextStyle(fontSize: 12, color: AppColors.primaryGreen, fontWeight: FontWeight.bold, letterSpacing: 0.5),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
                Icon(
                  _getWeatherIcon(p.weatherDesc),
                  size: 54,
                  color: AppColors.amber,
                ),
              ],
            ),
            const SizedBox(height: 24),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                _buildClimateMetric(Icons.water_drop_outlined, '${p.airHumidity?.toInt() ?? 0}%', 'Hum.'),
                _buildClimateMetric(Icons.air_rounded, '${p.windSpeed?.toInt() ?? 0} km/h', 'Viento'),
                _buildClimateMetric(Icons.location_on_outlined, '${p.latitude.toStringAsFixed(1)}', 'Lat.'),
              ],
            ),
            if (p.extendedForecast != null && p.extendedForecast!.isNotEmpty) ...[
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 16),
                child: Divider(color: AppColors.border, height: 1),
              ),
              SizedBox(
                height: 100,
                child: ListView.builder(
                  scrollDirection: Axis.horizontal,
                  itemCount: p.extendedForecast!.length,
                  itemBuilder: (context, i) {
                    final day = p.extendedForecast![i];
                    return Container(
                      width: 80,
                      margin: const EdgeInsets.only(right: 10),
                      padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 6),
                      decoration: BoxDecoration(
                        color: AppColors.pastelGreen.withOpacity(0.2),
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(color: AppColors.primaryGreen.withOpacity(0.1)),
                      ),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Text(
                            day['date'].toString().substring(5),
                            style: const TextStyle(fontSize: 9, color: AppColors.textSecondary, fontWeight: FontWeight.bold),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            '${day['temp_max'].toInt()}°',
                            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: AppColors.textPrimary),
                          ),
                          const SizedBox(height: 4),
                          Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              const Icon(Icons.umbrella_rounded, size: 10, color: AppColors.waterBlue),
                              const SizedBox(width: 3),
                              Text(
                                '${day['rain_prob']}%',
                                style: const TextStyle(fontSize: 10, color: AppColors.waterBlue, fontWeight: FontWeight.w800),
                              ),
                            ],
                          ),
                        ],
                      ),
                    );
                  },
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  IconData _getWeatherIcon(String desc) {
    final d = desc.toLowerCase();
    if (d.contains('lluvia') || d.contains('chubasco')) return Icons.umbrella_rounded;
    if (d.contains('nublado')) return Icons.cloud_queue_rounded;
    if (d.contains('nieve')) return Icons.ac_unit_rounded;
    return Icons.wb_sunny_rounded;
  }

  Widget _buildClimateMetric(IconData icon, String val, String label) {
    return Expanded(
      child: Column(
        children: [
          Icon(icon, color: AppColors.primaryGreen.withOpacity(0.6), size: 20),
          const SizedBox(height: 6),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(val, style: const TextStyle(color: AppColors.textPrimary, fontWeight: FontWeight.bold, fontSize: 14))
          ),
          Text(label, style: const TextStyle(color: AppColors.textSecondary, fontSize: 10, fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }

  Widget _buildManualControls(Parcela p) {
    final isAuto = p.irrigationMode == 'auto';
    final isManualOn = p.irrigationMode == 'manual' && p.irrigationActive;
    final isManualOff = p.irrigationMode == 'manual' && !p.irrigationActive;

    return Padding(
      padding: AppSpacing.screenPad,
      child: Column(
        children: [
          _buildModeToggle(p, isAuto),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: _buildManualActionCard(
                  'ENCENDIDO FORZADO',
                  Icons.play_circle_filled_rounded,
                  isManualOn ? AppColors.amber : Colors.white,
                  isManualOn ? Colors.white : AppColors.amber,
                  () => _updateManualState(p, true),
                  isActive: isManualOn,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: _buildManualActionCard(
                  'APAGADO SEGURO',
                  Icons.pause_circle_filled_rounded,
                  isManualOff ? AppColors.danger : Colors.white,
                  isManualOff ? Colors.white : AppColors.danger,
                  () => _updateManualState(p, false),
                  isActive: isManualOff,
                ),
              ),
            ],
          ),
          if (!isAuto)
            Container(
              margin: const EdgeInsets.only(top: 10),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(color: AppColors.dangerPastel, borderRadius: BorderRadius.circular(10)),
              child: const Row(
                children: [
                  Icon(Icons.warning_amber_rounded, size: 14, color: AppColors.danger),
                  SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Modo Manual Activo: Se ignoran las predicciones de la IA.',
                      style: TextStyle(color: AppColors.danger, fontSize: 9, fontWeight: FontWeight.bold),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildModeToggle(Parcela p, bool isAuto) {
    return Container(
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        children: [
          Expanded(
            child: _buildToggleButton('AUTOMÁTICO (IA)', isAuto, () => _updateIrrigationMode(p, 'auto')),
          ),
          Expanded(
            child: _buildToggleButton('MANUAL', !isAuto, () => _updateIrrigationMode(p, 'manual')),
          ),
        ],
      ),
    );
  }

  Widget _buildToggleButton(String label, bool isSelected, VoidCallback onTap) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 250),
        padding: const EdgeInsets.symmetric(vertical: 12),
        decoration: BoxDecoration(
          color: isSelected ? AppColors.primaryGreen : Colors.transparent,
          borderRadius: BorderRadius.circular(11),
        ),
        child: Center(
          child: FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              label,
              style: TextStyle(
                color: isSelected ? Colors.white : AppColors.textSecondary,
                fontWeight: FontWeight.bold,
                fontSize: 11,
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildManualActionCard(String label, IconData icon, Color bg, Color fg, VoidCallback onTap, {bool isActive = false}) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: isActive ? bg : AppColors.border, width: 1.5),
          boxShadow: isActive ? [BoxShadow(color: bg.withOpacity(0.2), blurRadius: 6, offset: const Offset(0, 3))] : [],
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, color: fg, size: 28),
            const SizedBox(height: 6),
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(
                label, 
                style: TextStyle(color: fg, fontSize: 9, fontWeight: FontWeight.w900), 
                textAlign: TextAlign.center,
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _updateIrrigationMode(Parcela p, String mode) async {
    await ref.read(firestoreServiceProvider).setIrrigationMode(p.id, mode);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Modo de control: ${mode.toUpperCase()}')));
  }

  void _updateManualState(Parcela p, bool active) async {
    await ref.read(firestoreServiceProvider).setManualIrrigationState(p.id, active);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(active ? 'Riego Forzado: ENCENDIDO' : 'Riego Forzado: BLOQUEO APAGADO'),
      backgroundColor: active ? AppColors.amber : AppColors.danger,
    ));
  }

  Widget _buildKpiGrid(Parcela p) {
    return Padding(
      padding: AppSpacing.screenPad,
      child: GridView.count(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        crossAxisCount: 2,
        crossAxisSpacing: 10,
        mainAxisSpacing: 10,
        childAspectRatio: 1.1,
        children: [
          KpiCard(
            icon: Icons.water_drop_outlined,
            iconColor: AppColors.waterBlue,
            label: 'Humedad Suelo',
            value: '${p.humidity.toInt()}%',
            valueColor: _humidityColor(p.humidity),
            barValue: p.humidity,
            subLabel: 'Óptimo: 70%',
            tagText: _humidityTag(p.humidity),
            tagBg: _humidityTagBg(p.humidity),
            tagFg: _humidityColor(p.humidity),
          ),
          KpiCard(
            icon: Icons.opacity_rounded,
            iconColor: AppColors.primaryGreen,
            label: 'Litros Necesarios',
            value: '${p.estimatedLiters?.toInt() ?? 0} L',
            valueColor: AppColors.primaryGreen,
            subLabel: 'Basado en m²',
            tagText: 'IA Calc',
            tagBg: AppColors.pastelGreen,
            tagFg: AppColors.primaryGreen,
          ),
          KpiCard(
            icon: Icons.timer_outlined,
            iconColor: AppColors.amber,
            label: 'Tiempo Riego',
            value: '${p.suggestedDurationMin ?? 0} min',
            valueColor: AppColors.amber,
            subLabel: 'Caudal: 2L/min',
            tagText: 'Sugerido',
            tagBg: AppColors.amberPastel,
            tagFg: AppColors.amber,
          ),
          KpiCard(
            icon: Icons.auto_graph_rounded,
            iconColor: AppColors.textSecondary,
            label: 'Estado Hídrico',
            value: p.status.label.toUpperCase(),
            valueColor: p.status.color,
            subLabel: 'Diagnóstico',
            tagText: 'Sistema',
            tagBg: const Color(0xFFF3F4F6),
            tagFg: AppColors.textSecondary,
          ),
        ],
      ),
    );
  }

  Widget _buildForecastRow(Parcela p) {
    final forecasts = [
      ('3 días', '${p.predictions?['3d']?.toInt() ?? 0}%'),
      ('7 días', '${p.predictions?['7d']?.toInt() ?? 0}%'),
      ('14 días', '${p.predictions?['14d']?.toInt() ?? 0}%'),
      ('30 días', '${p.predictions?['30d']?.toInt() ?? 0}%'),
    ];

    return Padding(
      padding: AppSpacing.screenPad,
      child: Row(
        children: forecasts.map((f) => Expanded(
          child: Container(
            margin: const EdgeInsets.only(right: 6),
            padding: const EdgeInsets.symmetric(vertical: 14),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: AppColors.border, width: 1),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  f.$1, 
                  style: const TextStyle(fontSize: 9, color: AppColors.textSecondary, fontWeight: FontWeight.bold),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 4),
                FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(
                    f.$2, 
                    style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w900, color: AppColors.primaryGreen),
                  ),
                ),
              ],
            ),
          ),
        )).toList(),
      ),
    );
  }

  Widget _buildStatusBanner(Parcela p) {
    return Padding(
      padding: AppSpacing.screenPad.copyWith(top: 16),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: p.status.bgColor,
          borderRadius: AppRadius.cardRRect,
          border: Border.all(color: p.status.borderColor, width: 1),
        ),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('VIGILANCIA IA', style: TextStyle(fontSize: 9, fontWeight: FontWeight.w900, letterSpacing: 1.1, color: AppColors.textSecondary)),
                  const SizedBox(height: 4),
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text(
                      p.status.label, 
                      style: AppTextStyles.h2(context).copyWith(
                        color: p.status.color, 
                        fontWeight: FontWeight.w900,
                        fontSize: 16,
                      ),
                    ),
                  ),
                  const SizedBox(height: 6),
                  AiBadge(label: p.irrigationMode == 'auto' ? 'IA TOMANDO DECISIONES' : 'CONTROL MANUAL'),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(color: Colors.white.withOpacity(0.5), borderRadius: BorderRadius.circular(20)),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      LiveDot(color: p.sensorOnline ? AppColors.primaryGreen : AppColors.danger, size: 6),
                      const SizedBox(width: 5),
                      Text(
                        p.sensorId, 
                        style: const TextStyle(fontSize: 9, fontWeight: FontWeight.bold),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  _formatLastReading(p.lastReading), 
                  style: const TextStyle(fontSize: 9, fontWeight: FontWeight.w600, color: AppColors.textSecondary),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Color _humidityColor(double v) {
    if (v < 30) return AppColors.danger;
    if (v < 50) return AppColors.amber;
    return AppColors.waterBlue;
  }

  String _humidityTag(double v) {
    if (v < 30) return 'Crítico';
    if (v < 50) return 'Riesgo';
    return 'Óptimo';
  }

  Color _humidityTagBg(double v) {
    if (v < 30) return AppColors.dangerPastel;
    if (v < 50) return AppColors.amberPastel;
    return AppColors.waterBluePastel;
  }

  String _formatLastReading(DateTime dt) {
    final diff = DateTime.now().difference(dt);
    if (diff.inSeconds < 10) return 'AHORA';
    if (diff.inMinutes < 1) return 'HACE SEGUNDOS';
    if (diff.inMinutes < 60) return 'HACE ${diff.inMinutes} MIN';
    return 'HACE ${diff.inHours}H';
  }

  Widget _buildTechnicalConfig(Parcela p) {
    return Padding(
      padding: AppSpacing.screenPad,
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: AppRadius.cardRRect, border: Border.all(color: AppColors.border, width: 1)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Text(
                    'VINCULACIÓN ARDUINO', 
                    style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w900, color: AppColors.textSecondary),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                TextButton.icon(
                  onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => Esp32ProvisioningScreen(parcela: p))),
                  icon: const Icon(Icons.add_link_rounded, size: 14),
                  label: const Text('Conectar', style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold)),
                  style: TextButton.styleFrom(
                    foregroundColor: AppColors.primaryGreen,
                    padding: const EdgeInsets.symmetric(horizontal: 6),
                    minimumSize: Size.zero,
                    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            _buildCopyableId('ID Parcela', p.id),
            const SizedBox(height: 8),
            _buildCopyableId('ID Sensor', p.sensorId),
          ],
        ),
      ),
    );
  }

  Widget _buildCopyableId(String label, String value) {
    return Row(
      children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(label, style: const TextStyle(fontSize: 8, fontWeight: FontWeight.bold, color: AppColors.textSecondary)),
            Text(
              value, 
              style: const TextStyle(fontFamily: 'monospace', fontSize: 10, color: AppColors.textPrimary),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ]),
        ),
        IconButton(
          icon: const Icon(Icons.content_copy_rounded, size: 14, color: AppColors.primaryGreen),
          onPressed: () => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$label copiado'))),
          padding: EdgeInsets.zero,
          constraints: const BoxConstraints(),
        ),
      ],
    );
  }
}
