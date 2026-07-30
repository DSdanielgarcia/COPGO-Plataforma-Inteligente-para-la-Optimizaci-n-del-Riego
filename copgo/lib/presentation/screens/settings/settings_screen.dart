import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/theme_provider.dart';

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  bool _autoMode = true;
  bool _notifications = true;
  bool _waterSaving = false;
  bool _offlineMode = false;
  double _sensitivity = 0.7;
  double _frequency = 15;

  @override
  Widget build(BuildContext context) {
    final themeMode = ref.watch(themeProvider);

    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      appBar: AppBar(
        title: const Text('Configuración'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18),
          onPressed: () => Navigator.pop(context),
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _buildSection('MODO DE OPERACIÓN'),
          _buildSwitchTile(
            'Riego Automático',
            'Permite que la IA tome decisiones basadas en el suelo.',
            _autoMode,
            (v) => setState(() => _autoMode = v),
            Icons.auto_fix_high_rounded,
          ),
          _buildSwitchTile(
            'Ahorro de Agua',
            'Prioriza el consumo mínimo necesario.',
            _waterSaving,
            (v) => setState(() => _waterSaving = v),
            Icons.opacity_rounded,
          ),
          
          const SizedBox(height: 24),
          _buildSection('UMBRALES Y FRECUENCIA'),
          _buildSliderTile(
            'Sensibilidad de Riego',
            '${(_sensitivity * 100).toInt()}%',
            _sensitivity,
            (v) => setState(() => _sensitivity = v),
            Icons.tune_rounded,
          ),
          _buildSliderTile(
            'Frecuencia de Actualización',
            '${_frequency.toInt()} min',
            _frequency / 60,
            (v) => setState(() => _frequency = v * 60),
            Icons.timer_outlined,
          ),

          const SizedBox(height: 24),
          _buildSection('SISTEMA'),
          _buildSwitchTile(
            'Notificaciones Push',
            'Alertas críticas y resúmenes diarios.',
            _notifications,
            (v) => setState(() => _notifications = v),
            Icons.notifications_active_outlined,
          ),
          _buildSwitchTile(
            'Modo Offline',
            'Almacena datos localmente sin conexión.',
            _offlineMode,
            (v) => setState(() => _offlineMode = v),
            Icons.cloud_off_rounded,
          ),
          
          const SizedBox(height: 24),
          _buildSection('APARIENCIA'),
          _buildThemeSelector(themeMode),
          
          const SizedBox(height: 40),
          _buildLogoutButton(),
        ],
      ),
    );
  }

  Widget _buildSection(String title) {
    return Padding(
      padding: const EdgeInsets.only(left: 8, bottom: 12),
      child: Text(
        title,
        style: AppTextStyles.labelAllCaps,
      ),
    );
  }

  Widget _buildSwitchTile(String title, String sub, bool val, Function(bool) onChanged, IconData icon) {
    final theme = Theme.of(context);
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      decoration: BoxDecoration(
        color: theme.cardTheme.color,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: theme.dividerColor.withOpacity(0.1)),
      ),
      child: SwitchListTile(
        value: val,
        onChanged: onChanged,
        activeColor: AppColors.primaryGreen,
        secondary: Container(
          padding: const EdgeInsets.all(8),
          decoration: BoxDecoration(color: AppColors.primaryGreen.withOpacity(0.1), borderRadius: BorderRadius.circular(10)),
          child: Icon(icon, color: AppColors.primaryGreen, size: 20),
        ),
        title: Text(
          title, 
          style: AppTextStyles.h3(context).copyWith(fontSize: 14),
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        subtitle: Text(
          sub, 
          style: AppTextStyles.tiny(context),
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
      ),
    );
  }

  Widget _buildSliderTile(String title, String valText, double val, Function(double) onChanged, IconData icon) {
    final theme = Theme.of(context);
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: theme.cardTheme.color,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: theme.dividerColor.withOpacity(0.1)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Row(
                  children: [
                    Icon(icon, color: AppColors.primaryGreen, size: 18),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        title, 
                        style: AppTextStyles.h3(context).copyWith(fontSize: 14),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Text(valText, style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.primaryGreen)),
            ],
          ),
          const SizedBox(height: 8),
          Slider(
            value: val,
            onChanged: onChanged,
            activeColor: AppColors.primaryGreen,
            inactiveColor: AppColors.primaryGreen.withOpacity(0.2),
          ),
        ],
      ),
    );
  }

  Widget _buildThemeSelector(ThemeMode currentMode) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.all(6),
      decoration: BoxDecoration(
        color: theme.cardTheme.color,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: theme.dividerColor.withOpacity(0.1)),
      ),
      child: Row(
        children: [
          _buildThemeOption(ThemeMode.light, 'Claro', Icons.wb_sunny_outlined, currentMode),
          _buildThemeOption(ThemeMode.dark, 'Oscuro', Icons.nightlight_round_outlined, currentMode),
          _buildThemeOption(ThemeMode.system, 'Auto', Icons.brightness_auto_outlined, currentMode),
        ],
      ),
    );
  }

  Widget _buildThemeOption(ThemeMode mode, String label, IconData icon, ThemeMode currentMode) {
    final isSelected = currentMode == mode;
    return Expanded(
      child: GestureDetector(
        onTap: () => ref.read(themeProvider.notifier).setTheme(mode),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          padding: const EdgeInsets.symmetric(vertical: 12),
          decoration: BoxDecoration(
            color: isSelected ? AppColors.primaryGreen : Colors.transparent,
            borderRadius: BorderRadius.circular(12),
          ),
          child: Column(
            children: [
              Icon(icon, size: 18, color: isSelected ? Colors.white : AppColors.textSecondary),
              const SizedBox(height: 4),
              FittedBox(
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
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildLogoutButton() {
    return Center(
      child: TextButton.icon(
        onPressed: () {},
        icon: const Icon(Icons.logout_rounded, color: AppColors.danger),
        label: const Text('Cerrar Sesión', style: TextStyle(color: AppColors.danger, fontWeight: FontWeight.bold)),
      ),
    );
  }
}
