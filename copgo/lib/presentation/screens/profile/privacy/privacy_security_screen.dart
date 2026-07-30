import 'package:flutter/material.dart';
import '../../../../core/theme/app_theme.dart';
import '../../../widgets/shared_widgets.dart';

class PrivacySecurityScreen extends StatelessWidget {
  const PrivacySecurityScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: const CopgoAppBar(title: 'Privacidad y Seguridad'),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _buildSectionHeader('SEGURIDAD'),
          _buildSecurityTile('Cambiar Contraseña', 'Actualizada hace 3 meses', Icons.lock_outline_rounded),
          _buildSecurityTile('Verificación en dos pasos', 'Desactivado', Icons.security_rounded, trailing: _buildStatusBadge('Recomendado')),
          _buildSecurityTile('Sesiones Activas', '3 dispositivos conectados', Icons.devices_other_rounded),
          _buildSecurityTile('Historial de Accesos', 'Ver inicios de sesión recientes', Icons.history_rounded),
          
          const SizedBox(height: 24),
          _buildSectionHeader('PRIVACIDAD'),
          _buildSecurityTile('Gestión de Permisos', 'Ubicación, Cámara, Notificaciones', Icons.settings_accessibility_rounded),
          _buildSecurityTile('Compartir Datos', 'Anonimizar estadísticas', Icons.data_usage_rounded, trailing: Switch(value: true, onChanged: (v) {}, activeColor: AppColors.primaryGreen)),
          _buildSecurityTile('Exportar mis Datos', 'Descarga un archivo con toda tu info', Icons.download_rounded),
          
          const SizedBox(height: 40),
          _buildDangerZone(),
          const SizedBox(height: 40),
        ],
      ),
    );
  }

  Widget _buildSectionHeader(String title) {
    return Padding(
      padding: const EdgeInsets.only(left: 8, bottom: 12),
      child: Text(title, style: AppTextStyles.labelAllCaps),
    );
  }

  Widget _buildSecurityTile(String title, String sub, IconData icon, {Widget? trailing}) {
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16), border: Border.all(color: AppColors.border, width: 0.5)),
      child: ListTile(
        leading: Icon(icon, color: AppColors.primaryGreen, size: 20),
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
        subtitle: Text(sub, style: const TextStyle(fontSize: 12)),
        trailing: trailing ?? const Icon(Icons.chevron_right_rounded, color: AppColors.textTertiary),
        onTap: () {},
      ),
    );
  }

  Widget _buildStatusBadge(String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(color: AppColors.amber.withOpacity(0.1), borderRadius: BorderRadius.circular(8)),
      child: Text(text, style: const TextStyle(color: AppColors.amber, fontSize: 9, fontWeight: FontWeight.bold)),
    );
  }

  Widget _buildDangerZone() {
    return Column(
      children: [
        const Divider(),
        const SizedBox(height: 20),
        TextButton(
          onPressed: () {},
          child: const Text('Eliminar cuenta permanentemente', style: TextStyle(color: AppColors.danger, fontWeight: FontWeight.bold)),
        ),
      ],
    );
  }
}
