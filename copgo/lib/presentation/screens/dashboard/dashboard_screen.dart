import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/theme/app_theme.dart';
import '../../../data/models/parcela.dart';
import '../../../data/providers/parcel_provider.dart';
import '../../widgets/parcela_card.dart';
import '../../widgets/shared_widgets.dart';
import '../parcela_detail/parcela_detail_screen.dart';
import '../add_parcel/add_parcel_screen.dart';
import '../settings/settings_screen.dart';
import '../alerts/alerts_screen.dart';
import '../notifications/notifications_screen.dart';
import '../offline/offline_screen.dart';

class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen> {
  int _navIndex = 0;

  @override
  Widget build(BuildContext context) {
    final parcelsAsync = ref.watch(parcelsStreamProvider);
    final theme = Theme.of(context);

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      body: SafeArea(
        child: Column(
          children: [
            _buildHeader(parcelsAsync),
            _buildOfflineBanner(),
            Expanded(
              child: parcelsAsync.when(
                data: (parcels) => _buildBody(parcels),
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (e, st) => Center(child: Text('Error: $e')),
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: AgrotechBottomNav(
        selectedIndex: _navIndex,
        onTap: (i) => setState(() => _navIndex = i),
        hasAlert: parcelsAsync.maybeWhen(
          data: (parcels) => parcels.any((p) => p.status != HydricStatus.normal),
          orElse: () => false,
        ),
      ),
      floatingActionButton: _buildFab(),
      floatingActionButtonLocation: FloatingActionButtonLocation.centerDocked,
    );
  }

  Widget _buildHeader(AsyncValue<List<Parcela>> parcelsAsync) {
    final parcels = parcelsAsync.value ?? [];
    
    final criticalCount = parcels.where((p) =>
          p.status == HydricStatus.critico || p.status == HydricStatus.sequia).length;

    final offlineCount = parcels.where((p) => !p.sensorOnline).length;

    final alertCount = parcels.where((p) => p.status != HydricStatus.normal && p.status != HydricStatus.offline).length;

    return Container(
      color: Theme.of(context).appBarTheme.backgroundColor ?? AppColors.darkGreen,
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
      child: Column(
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'copgo',
                  style: TextStyle(
                    color: AppColors.lightGreen,
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                    letterSpacing: 2.0,
                  ),
                ),
              ),
              IconButton(
                icon: const Icon(Icons.notifications_outlined, color: AppColors.lightGreen, size: 22),
                onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen())),
                padding: EdgeInsets.zero,
                constraints: const BoxConstraints(),
              ),
              const SizedBox(width: 14),
              IconButton(
                icon: const Icon(Icons.settings_outlined, color: AppColors.lightGreen, size: 22),
                onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
                padding: EdgeInsets.zero,
                constraints: const BoxConstraints(),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              _buildStatPill(criticalCount, 'Crítico', AppColors.danger, () => Navigator.push(context, MaterialPageRoute(builder: (_) => const AlertsScreen()))),
              const SizedBox(width: 8),
              _buildStatPill(offlineCount, 'Offline', AppColors.amber, () => Navigator.push(context, MaterialPageRoute(builder: (_) => const OfflineStatusScreen()))),
              const SizedBox(width: 8),
              _buildStatPill(alertCount, 'Alertas', AppColors.waterBlue, () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen()))),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildStatPill(int val, String label, Color color, VoidCallback onTap) {
    return Expanded(
      child: GestureDetector(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.08),
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: Colors.white.withOpacity(0.1)),
          ),
          child: Column(
            children: [
              Text('$val', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: color)),
              const SizedBox(height: 2),
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  label.toUpperCase(), 
                  style: const TextStyle(fontSize: 9, fontWeight: FontWeight.bold, color: AppColors.lightGreen, letterSpacing: 0.5),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildBody(List<Parcela> parcels) {
    if (parcels.isEmpty) {
      return Center(
        child: SingleChildScrollView(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.landscape_rounded, size: 64, color: AppColors.textTertiary.withOpacity(0.3)),
              const SizedBox(height: 16),
              Text('No hay parcelas registradas', style: AppTextStyles.h2(context).copyWith(color: AppColors.textSecondary)),
              const SizedBox(height: 8),
              Text('Añade una para comenzar el monitoreo.', style: AppTextStyles.body(context).copyWith(color: AppColors.textTertiary)),
            ],
          ),
        ),
      );
    }

    return SingleChildScrollView(
      physics: const BouncingScrollPhysics(),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SectionLabel(text: 'Mis Parcelas'),
          Padding(
            padding: AppSpacing.screenPad,
            child: GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                childAspectRatio: 0.82, // Fixed aspect ratio slightly smaller to avoid internal overflows
              ),
              itemCount: parcels.length,
              itemBuilder: (context, index) {
                final parcela = parcels[index];
                return ParcelaCard(
                  parcela: parcela,
                  onTap: () => _openParcela(parcela),
                );
              },
            ),
          ),
          const SizedBox(height: 100),
        ],
      ),
    );
  }

  Widget _buildFab() {
    return FloatingActionButton(
      onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const AddParcelScreen())),
      backgroundColor: AppColors.primaryGreen,
      elevation: 4,
      shape: const CircleBorder(),
      child: const Icon(Icons.add_rounded, color: Colors.white, size: 32),
    );
  }

  Widget _buildOfflineBanner() {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return GestureDetector(
      onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const OfflineStatusScreen())),
      child: Container(
        width: double.infinity,
        color: isDark ? Colors.amber.withOpacity(0.15) : AppColors.amberPastel.withOpacity(0.8),
        padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 16),
        child: Row(
          children: [
            const Icon(Icons.wifi_off_rounded, size: 18, color: AppColors.amber),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'Modo Offline Activo. Pulsa para más info.',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: isDark ? AppColors.amber : const Color(0xFF856404)),
              ),
            ),
            Icon(Icons.chevron_right_rounded, size: 18, color: isDark ? AppColors.amber : const Color(0xFF856404)),
          ],
        ),
      ),
    );
  }

  void _openParcela(Parcela parcela) {
    ref.read(selectedParcelIdProvider.notifier).state = parcela.id;
    Navigator.push(context, MaterialPageRoute(builder: (_) => ParcelaDetailScreen(parcelaId: parcela.id)));
  }
}
