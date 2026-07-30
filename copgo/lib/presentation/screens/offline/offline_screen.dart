import 'package:flutter/material.dart';
import '../../../core/theme/app_theme.dart';

class OfflineStatusScreen extends StatefulWidget {
  const OfflineStatusScreen({super.key});

  @override
  State<OfflineStatusScreen> createState() => _OfflineStatusScreenState();
}

class _OfflineStatusScreenState extends State<OfflineStatusScreen> {
  bool _isRetrying = false;

  Future<void> _simulateRetry() async {
    setState(() => _isRetrying = true);
    await Future.delayed(const Duration(seconds: 2));
    if (mounted) {
      setState(() => _isRetrying = false);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Servidor no disponible. Reintente más tarde.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      appBar: AppBar(
        title: const Text('Estado de Conexión'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18),
          onPressed: () => Navigator.pop(context),
        ),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const SizedBox(height: 20),
              _buildStatusIcon(),
              const SizedBox(height: 32),
              Text(
                'Estás en Modo Offline', 
                style: AppTextStyles.h1(context).copyWith(fontSize: 20),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 12),
              Text(
                'No se ha podido establecer comunicación con el servidor central o el dispositivo ESP32.',
                textAlign: TextAlign.center,
                style: AppTextStyles.body(context).copyWith(
                  color: AppColors.textSecondary,
                  fontSize: 13,
                ),
              ),
              const SizedBox(height: 40),
              _buildConnectionDetails(isDark),
              const SizedBox(height: 40),
              _buildRetryButton(),
              const SizedBox(height: 16),
              Text(
                'Última sincronización: Hoy, 10:45 AM',
                style: AppTextStyles.tiny(context),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStatusIcon() {
    return Stack(
      alignment: Alignment.center,
      children: [
        Container(
          width: 100,
          height: 100,
          decoration: BoxDecoration(
            color: AppColors.amber.withOpacity(0.1),
            shape: BoxShape.circle,
          ),
        ),
        const Icon(Icons.wifi_off_rounded, size: 54, color: AppColors.amber),
        if (_isRetrying)
          const SizedBox(
            width: 115,
            height: 115,
            child: CircularProgressIndicator(
              strokeWidth: 2,
              valueColor: AlwaysStoppedAnimation<Color>(AppColors.amber),
            ),
          ),
      ],
    );
  }

  Widget _buildConnectionDetails(bool isDark) {
    return Column(
      children: [
        _buildDetailTile('Internet', 'Conectado', Icons.language_rounded, Colors.green, isDark),
        const SizedBox(height: 12),
        _buildDetailTile('Servidor API', 'Sin respuesta', Icons.cloud_off_rounded, AppColors.danger, isDark),
        const SizedBox(height: 12),
        _buildDetailTile('Dispositivo ESP32', 'Desconectado', Icons.memory_rounded, AppColors.amber, isDark),
      ],
    );
  }

  Widget _buildDetailTile(String label, String status, IconData icon, Color color, bool isDark) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: isDark ? AppColors.surfaceDark : Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: isDark ? Colors.white10 : AppColors.border, width: 0.5),
      ),
      child: Row(
        children: [
          Icon(icon, color: color, size: 18),
          const SizedBox(width: 14),
          Expanded(
            child: Text(
              label, 
              style: AppTextStyles.body(context).copyWith(
                fontWeight: FontWeight.bold,
                fontSize: 13,
              ),
            ),
          ),
          Text(
            status, 
            style: AppTextStyles.caption(context).copyWith(
              color: color, 
              fontWeight: FontWeight.bold,
              fontSize: 11,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildRetryButton() {
    return SizedBox(
      width: double.infinity,
      height: 52,
      child: ElevatedButton(
        onPressed: _isRetrying ? null : _simulateRetry,
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.primaryGreen,
          foregroundColor: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          elevation: 0,
        ),
        child: _isRetrying 
            ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
            : const Text('REINTENTAR CONEXIÓN', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13, letterSpacing: 0.5)),
      ),
    );
  }
}
