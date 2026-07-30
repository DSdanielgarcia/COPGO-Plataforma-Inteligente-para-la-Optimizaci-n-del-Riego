import 'package:flutter/material.dart';
import '../../../core/theme/app_theme.dart';

class CriticalAlert {
  final String id;
  final String title;
  final String description;
  final String severity; // High, Medium, Info
  final IconData icon;
  bool isResolved;

  CriticalAlert({
    required this.id, 
    required this.title, 
    required this.description, 
    required this.severity, 
    required this.icon,
    this.isResolved = false,
  });
}

class AlertsScreen extends StatefulWidget {
  const AlertsScreen({super.key});

  @override
  State<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends State<AlertsScreen> {
  final List<CriticalAlert> _alerts = [
    CriticalAlert(
      id: '1',
      title: 'Humedad Extrema',
      description: 'La parcela Área Sur reporta 12% de humedad. Peligro de pérdida de cultivo.',
      severity: 'High',
      icon: Icons.water_drop_rounded,
    ),
    CriticalAlert(
      id: '2',
      title: 'Bomba Desconectada',
      description: 'Se ha detectado una pérdida de corriente en el Relay de la bomba principal.',
      severity: 'High',
      icon: Icons.power_off_rounded,
    ),
    CriticalAlert(
      id: '3',
      title: 'Tanque Vacío',
      description: 'El nivel de agua en la reserva está por debajo del 5%.',
      severity: 'Medium',
      icon: Icons.battery_alert_rounded,
    ),
    CriticalAlert(
      id: '4',
      title: 'Temperatura Alta',
      description: 'Suelo detectado a 42°C. Incrementando frecuencia de monitoreo.',
      severity: 'Medium',
      icon: Icons.thermostat_rounded,
    ),
    CriticalAlert(
      id: '5',
      title: 'Riego Detenido',
      description: 'El usuario detuvo el riego manualmente en la Parcela Norte.',
      severity: 'Info',
      icon: Icons.stop_circle_outlined,
    ),
  ];

  String _currentFilter = 'Pendientes';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final filteredAlerts = _alerts.where((a) {
      if (_currentFilter == 'Pendientes') return !a.isResolved;
      if (_currentFilter == 'Resueltas') return a.isResolved;
      return true;
    }).toList();

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      appBar: AppBar(
        title: const Text('Panel de Alertas'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18),
          onPressed: () => Navigator.pop(context),
        ),
      ),
      body: Column(
        children: [
          _buildFilterTabs(),
          Expanded(
            child: filteredAlerts.isEmpty 
              ? _buildEmptyState()
              : ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: filteredAlerts.length,
                  itemBuilder: (context, index) => _buildAlertCard(filteredAlerts[index]),
                ),
          ),
        ],
      ),
    );
  }

  Widget _buildFilterTabs() {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    
    return Container(
      width: double.infinity,
      color: isDark ? Colors.black26 : Colors.white,
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceEvenly,
        children: ['Pendientes', 'Resueltas', 'Todas'].map((f) {
          final isSelected = _currentFilter == f;
          return GestureDetector(
            onTap: () => setState(() => _currentFilter = f),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 10),
              decoration: BoxDecoration(
                border: Border(bottom: BorderSide(color: isSelected ? AppColors.primaryGreen : Colors.transparent, width: 3)),
              ),
              child: Text(
                f,
                style: TextStyle(
                  color: isSelected ? AppColors.primaryGreen : AppColors.textSecondary,
                  fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                  fontSize: 13,
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildAlertCard(CriticalAlert a) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    final isHigh = a.severity == 'High';
    final isMedium = a.severity == 'Medium';
    final severityColor = a.isResolved 
        ? Colors.grey 
        : (isHigh ? AppColors.danger : (isMedium ? AppColors.amber : AppColors.waterBlue));

    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      decoration: BoxDecoration(
        color: isDark ? AppColors.surfaceDark : Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: severityColor.withOpacity(0.3), width: 1),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.02), blurRadius: 10, offset: const Offset(0, 4))],
      ),
      child: Theme(
        data: theme.copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          leading: Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(color: severityColor.withOpacity(0.1), shape: BoxShape.circle),
            child: Icon(a.icon, color: severityColor, size: 22),
          ),
          title: Text(a.title, style: AppTextStyles.h3(context).copyWith(color: a.isResolved ? Colors.grey : (isDark ? Colors.white : AppColors.textPrimary))),
          subtitle: Text(
            a.isResolved ? 'RESUELTA' : 'SEVERIDAD: ${a.severity.toUpperCase()}', 
            style: AppTextStyles.tiny(context).copyWith(color: severityColor, fontWeight: FontWeight.bold)
          ),
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Divider(),
                  const SizedBox(height: 8),
                  Text(a.description, style: AppTextStyles.body(context).copyWith(color: AppColors.textSecondary)),
                  const SizedBox(height: 20),
                  if (!a.isResolved)
                    Row(
                      children: [
                        Expanded(
                          child: ElevatedButton(
                            style: ElevatedButton.styleFrom(
                              backgroundColor: severityColor,
                              foregroundColor: Colors.white,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                              elevation: 0,
                            ),
                            onPressed: () {
                              setState(() => a.isResolved = true);
                              ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Alerta marcada como resuelta')));
                            },
                            child: const Text('MARCAR COMO RESUELTA', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 11)),
                          ),
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.check_circle_outline_rounded, size: 80, color: AppColors.primaryGreen.withOpacity(0.2)),
          const SizedBox(height: 16),
          Text('No hay alertas activas', style: AppTextStyles.h2(context).copyWith(color: AppColors.textSecondary)),
        ],
      ),
    );
  }
}
