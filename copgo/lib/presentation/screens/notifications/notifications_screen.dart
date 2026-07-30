import 'package:flutter/material.dart';
import '../../../core/theme/app_theme.dart';

enum NotificationType { alert, success, weather, offline, info }

class AppNotification {
  final String id;
  final String title;
  final String body;
  final DateTime timestamp;
  final NotificationType type;
  bool isRead;

  AppNotification({
    required this.id,
    required this.title,
    required this.body,
    required this.timestamp,
    required this.type,
    this.isRead = false,
  });
}

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  final List<AppNotification> _notifications = [
    AppNotification(
      id: '1',
      title: 'Humedad Crítica',
      body: 'La parcela "Huerto Norte" ha bajado del 25% de humedad.',
      timestamp: DateTime.now().subtract(const Duration(minutes: 15)),
      type: NotificationType.alert,
    ),
    AppNotification(
      id: '2',
      title: 'Riego Finalizado',
      body: 'Se aplicaron 450L en "Área A" exitosamente.',
      timestamp: DateTime.now().subtract(const Duration(hours: 2)),
      type: NotificationType.success,
    ),
    AppNotification(
      id: '3',
      title: 'Tormenta Eléctrica',
      body: 'Se detecta alta probabilidad de lluvia para mañana. Riego automático pausado.',
      timestamp: DateTime.now().subtract(const Duration(hours: 5)),
      type: NotificationType.weather,
    ),
    AppNotification(
      id: '4',
      title: 'Sensor Offline',
      body: 'El dispositivo ESP32_01 ha perdido conexión.',
      timestamp: DateTime.now().subtract(const Duration(days: 1)),
      type: NotificationType.offline,
    ),
    AppNotification(
      id: '5',
      title: 'Ahorro de Agua',
      body: 'Este mes has ahorrado un 15% comparado con el anterior.',
      timestamp: DateTime.now().subtract(const Duration(days: 2)),
      type: NotificationType.info,
    ),
  ];

  String _filter = 'All';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final filteredList = _notifications.where((n) {
      if (_filter == 'All') return true;
      if (_filter == 'Critical') return n.type == NotificationType.alert || n.type == NotificationType.offline;
      if (_filter == 'Info') return n.type == NotificationType.info || n.type == NotificationType.success;
      return true;
    }).toList();

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      appBar: AppBar(
        title: const Text('Notificaciones'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18),
          onPressed: () => Navigator.pop(context),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.done_all_rounded, size: 20),
            onPressed: () => setState(() {
              for (var n in _notifications) {
                n.isRead = true;
              }
            }),
          )
        ],
      ),
      body: Column(
        children: [
          _buildFilters(),
          Expanded(
            child: filteredList.isEmpty
                ? _buildEmptyState()
                : ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: filteredList.length,
                    itemBuilder: (context, index) {
                      final n = filteredList[index];
                      return _buildNotificationCard(n);
                    },
                  ),
          ),
        ],
      ),
    );
  }

  Widget _buildFilters() {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12),
      color: theme.appBarTheme.backgroundColor?.withOpacity(0.05) ?? Colors.white,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceEvenly,
        children: ['All', 'Critical', 'Info'].map((f) {
          final isSelected = _filter == f;
          return GestureDetector(
            onTap: () => setState(() => _filter = f),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 8),
              decoration: BoxDecoration(
                color: isSelected ? AppColors.primaryGreen : Colors.transparent,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: isSelected ? AppColors.primaryGreen : AppColors.border),
              ),
              child: Text(
                f,
                style: TextStyle(
                  color: isSelected ? Colors.white : AppColors.textSecondary,
                  fontWeight: FontWeight.bold,
                  fontSize: 12,
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildNotificationCard(AppNotification n) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Dismissible(
      key: Key(n.id),
      direction: DismissDirection.endToStart,
      background: Container(
        alignment: Alignment.centerRight,
        padding: const EdgeInsets.only(right: 20),
        decoration: BoxDecoration(
          color: AppColors.danger,
          borderRadius: BorderRadius.circular(16),
        ),
        child: const Icon(Icons.delete_outline_rounded, color: Colors.white),
      ),
      onDismissed: (direction) {
        setState(() => _notifications.removeWhere((item) => item.id == n.id));
      },
      child: GestureDetector(
        onTap: () => setState(() => n.isRead = true),
        child: Container(
          margin: const EdgeInsets.only(bottom: 12),
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: isDark ? AppColors.surfaceDark : (n.isRead ? Colors.white : AppColors.pastelGreen.withOpacity(0.1)),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: n.isRead ? AppColors.border : AppColors.primaryGreen.withOpacity(0.3),
              width: 1,
            ),
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildIcon(n.type),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(n.title, style: AppTextStyles.h3(context).copyWith(fontSize: 15)),
                        Text(
                          _formatTime(n.timestamp),
                          style: AppTextStyles.tiny(context),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(n.body, style: AppTextStyles.body(context).copyWith(fontSize: 13, color: AppColors.textSecondary)),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildIcon(NotificationType type) {
    IconData icon;
    Color color;
    switch (type) {
      case NotificationType.alert:
        icon = Icons.warning_amber_rounded;
        color = AppColors.danger;
        break;
      case NotificationType.success:
        icon = Icons.check_circle_outline_rounded;
        color = AppColors.primaryGreen;
        break;
      case NotificationType.weather:
        icon = Icons.cloud_queue_rounded;
        color = AppColors.waterBlue;
        break;
      case NotificationType.offline:
        icon = Icons.wifi_off_rounded;
        color = AppColors.amber;
        break;
      case NotificationType.info:
        icon = Icons.info_outline_rounded;
        color = AppColors.textSecondary;
        break;
    }

    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: color.withOpacity(0.1), shape: BoxShape.circle),
      child: Icon(icon, color: color, size: 20),
    );
  }

  String _formatTime(DateTime dt) {
    final diff = DateTime.now().difference(dt);
    if (diff.inMinutes < 60) return '${diff.inMinutes}m';
    if (diff.inHours < 24) return '${diff.inHours}h';
    return '${diff.inDays}d';
  }

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.notifications_none_rounded, size: 80, color: AppColors.textSecondary.withOpacity(0.2)),
          const SizedBox(height: 16),
          Text('No hay notificaciones', style: AppTextStyles.h2(context).copyWith(color: AppColors.textSecondary)),
        ],
      ),
    );
  }
}
