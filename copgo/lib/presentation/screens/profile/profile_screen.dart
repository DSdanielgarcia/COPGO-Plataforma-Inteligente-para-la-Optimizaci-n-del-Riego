import 'package:flutter/material.dart';
import '../../../core/theme/app_theme.dart';
import '../../widgets/shared_widgets.dart';
import 'edit_profile/edit_profile_screen.dart';
import 'devices/my_devices_screen.dart';
import 'billing/billing_screen.dart';
import 'support/help_support_screen.dart';
import 'privacy/privacy_security_screen.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      appBar: AppBar(
        title: const Text('Mi Perfil'),
        elevation: 0,
      ),
      body: SingleChildScrollView(
        physics: const BouncingScrollPhysics(),
        child: Column(
          children: [
            _buildProfileHeader(context),
            const SizedBox(height: 16),
            _buildStatsGrid(context),
            const SectionLabel(text: 'Mi Cuenta'),
            _buildActionsList(context),
            const SizedBox(height: 40),
            _buildFooter(),
            const SizedBox(height: 40),
          ],
        ),
      ),
    );
  }

  Widget _buildProfileHeader(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Container(
      color: isDark ? const Color(0xFF121212) : AppColors.darkGreen,
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(24, 8, 24, 40),
      child: Column(
        children: [
          Stack(
            alignment: Alignment.bottomRight,
            children: [
              Container(
                width: 110,
                height: 110,
                decoration: BoxDecoration(
                  color: Colors.white,
                  shape: BoxShape.circle,
                  border: Border.all(color: AppColors.primaryGreen, width: 4),
                  boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.2), blurRadius: 20)],
                  image: const DecorationImage(
                    image: NetworkImage('https://files.oaiusercontent.com/file-V18n9p5xYat7Yj1eQG6zP6?se=2024-10-24T18%3A26%3A37Z&sp=r&sv=2024-08-04&sr=b&rscc=max-age%3D604800%2C%20immutable%2C%20private&rscd=attachment%3B%20filename%3D738ba51f-5061-460d-8380-4569e403d159.webp&sig=Wv9p9z9xZ9yZ9z9xZ9yZ9z9xZ9yZ9z9xZ9yZ9xZ9y%3D'),
                    fit: BoxFit.cover,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: const BoxDecoration(color: AppColors.primaryGreen, shape: BoxShape.circle),
                child: const Icon(Icons.camera_alt_rounded, color: Colors.white, size: 18),
              ),
            ],
          ),
          const SizedBox(height: 20),
          const Text('Daniel Agrotech', style: TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w900, letterSpacing: -0.5)),
          const SizedBox(height: 6),
          Text('daniel.copgo@example.com', style: TextStyle(color: AppColors.lightGreen.withOpacity(0.9), fontSize: 13, fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }

  Widget _buildStatsGrid(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Row(
        children: [
          _buildStatCard(context, '12.5K L', 'Ahorrados', Icons.eco_rounded, Colors.green),
          const SizedBox(width: 12),
          _buildStatCard(context, '4', 'Parcelas', Icons.landscape_rounded, Colors.blue),
          const SizedBox(width: 12),
          _buildStatCard(context, '128', 'Riegos', Icons.opacity_rounded, Colors.cyan),
        ],
      ),
    );
  }

  Widget _buildStatCard(BuildContext context, String val, String label, IconData icon, Color color) {
    final theme = Theme.of(context);
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 20),
        decoration: BoxDecoration(
          color: theme.cardTheme.color, 
          borderRadius: BorderRadius.circular(24), 
          border: Border.all(color: AppColors.border.withOpacity(theme.brightness == Brightness.dark ? 0.1 : 1), width: 1)
        ),
        child: Column(
          children: [
            Container(padding: const EdgeInsets.all(8), decoration: BoxDecoration(color: color.withOpacity(0.1), shape: BoxShape.circle), child: Icon(icon, color: color, size: 22)),
            const SizedBox(height: 12),
            Text(val, style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 18, letterSpacing: -0.5)),
            const SizedBox(height: 2),
            Text(label, style: AppTextStyles.tiny(context).copyWith(fontWeight: FontWeight.bold)),
          ],
        ),
      ),
    );
  }

  Widget _buildActionsList(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        children: [
          _buildActionItem(context, 'Editar Perfil', Icons.person_outline_rounded, const EditProfileScreen()),
          _buildActionItem(context, 'Mis Dispositivos', Icons.memory_rounded, const MyDevicesScreen()),
          _buildActionItem(context, 'Facturación', Icons.receipt_long_rounded, const BillingScreen()),
          _buildActionItem(context, 'Ayuda y Soporte', Icons.help_outline_rounded, const HelpSupportScreen()),
          _buildActionItem(context, 'Privacidad', Icons.security_rounded, const PrivacySecurityScreen()),
        ],
      ),
    );
  }

  Widget _buildActionItem(BuildContext context, String label, IconData icon, Widget targetScreen) {
    final theme = Theme.of(context);
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      decoration: BoxDecoration(
        color: theme.cardTheme.color, 
        borderRadius: BorderRadius.circular(16), 
        border: Border.all(color: AppColors.border.withOpacity(theme.brightness == Brightness.dark ? 0.1 : 1), width: 1)
      ),
      child: ListTile(
        leading: Icon(icon, color: AppColors.primaryGreen, size: 22),
        title: Text(label, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.bold)),
        trailing: const Icon(Icons.chevron_right_rounded, color: AppColors.textTertiary, size: 20),
        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => targetScreen)),
      ),
    );
  }

  Widget _buildFooter() {
    return Column(
      children: [
        const Text('copgo v1.0.0-prototype', style: TextStyle(color: AppColors.textTertiary, fontSize: 11, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        const Text('Agricultura inteligente para el futuro', style: TextStyle(color: AppColors.textTertiary, fontSize: 10)),
      ],
    );
  }
}
