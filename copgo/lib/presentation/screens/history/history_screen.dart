import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';
import '../../../core/theme/app_theme.dart';
import '../../widgets/shared_widgets.dart';

class HistoryEntry {
  final DateTime date;
  final double liters;
  final int minutes;
  final double humidity;
  final String weather;

  HistoryEntry({required this.date, required this.liters, required this.minutes, required this.humidity, required this.weather});
}

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> with SingleTickerProviderStateMixin {
  late TabController _tabController;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 3, vsync: this);
  }

  @override
  void dispose() {
    _tabController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        title: const Text('Historial de Riego'),
        bottom: TabBar(
          controller: _tabController,
          indicatorColor: AppColors.lightGreen,
          labelColor: Colors.white,
          unselectedLabelColor: AppColors.lightGreen.withOpacity(0.6),
          tabs: const [
            Tab(text: 'Hoy'),
            Tab(text: 'Semanal'),
            Tab(text: 'Mensual'),
          ],
        ),
      ),
      body: TabBarView(
        controller: _tabController,
        children: [
          _buildDailyView(),
          _buildWeeklyView(),
          _buildMonthlyView(),
        ],
      ),
    );
  }

  Widget _buildDailyView() {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _buildSummaryCard('450L', '22 min', '3 eventos'),
        const SectionLabel(text: 'Línea de Tiempo'),
        _buildTimelineItem('08:00 AM', '150L', 'Normal', Icons.wb_sunny_rounded),
        _buildTimelineItem('02:30 PM', '200L', 'Crítico', Icons.thermostat_rounded, isCritical: true),
        _buildTimelineItem('07:15 PM', '100L', 'Mantenimiento', Icons.cloud_rounded),
      ],
    );
  }

  Widget _buildWeeklyView() {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _buildSummaryCard('2,450L', '125 min', 'Media: 350L/día'),
        const SectionLabel(text: 'Tendencia Semanal'),
        _buildMockChart('L', 'M', 'M', 'J', 'V', 'S', 'D'),
        const SectionLabel(text: 'Resumen Diario'),
        _buildHistoryListItem('Lunes', '450L', '92% Eficiencia'),
        _buildHistoryListItem('Martes', '320L', '88% Eficiencia'),
        _buildHistoryListItem('Miércoles', '510L', '95% Eficiencia'),
      ],
    );
  }

  Widget _buildMonthlyView() {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _buildSummaryCard('9,800L', '480 min', 'Ahorro: 12%'),
        const SectionLabel(text: 'Análisis Mensual'),
        _buildMockChart('S1', 'S2', 'S3', 'S4', '', '', ''),
        const SizedBox(height: 20),
        _buildActionCard('Exportar Reporte PDF', Icons.picture_as_pdf_rounded, Colors.red),
        _buildActionCard('Exportar Excel (.xlsx)', Icons.table_chart_rounded, Colors.green),
      ],
    );
  }

  Widget _buildSummaryCard(String val1, String val2, String label) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: AppColors.darkGreen,
        borderRadius: BorderRadius.circular(24),
        boxShadow: [BoxShadow(color: AppColors.darkGreen.withOpacity(0.2), blurRadius: 15)],
      ),
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              _summaryItem(val1, 'Agua'),
              Container(width: 1, height: 30, color: Colors.white24),
              _summaryItem(val2, 'Tiempo'),
            ],
          ),
          const SizedBox(height: 16),
          Text(label, style: const TextStyle(color: AppColors.lightGreen, fontSize: 12, fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }

  Widget _summaryItem(String val, String label) {
    return Column(
      children: [
        Text(val, style: const TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.bold)),
        Text(label, style: const TextStyle(color: Colors.white70, fontSize: 10)),
      ],
    );
  }

  Widget _buildTimelineItem(String time, String amount, String status, IconData icon, {bool isCritical = false}) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16), border: Border.all(color: isCritical ? AppColors.danger.withOpacity(0.3) : AppColors.border)),
      child: Row(
        children: [
          Text(time, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
          const SizedBox(width: 16),
          Icon(icon, size: 18, color: isCritical ? AppColors.danger : AppColors.primaryGreen),
          const SizedBox(width: 12),
          Expanded(child: Text('Riego $status', style: const TextStyle(fontSize: 13))),
          Text(amount, style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.primaryGreen)),
        ],
      ),
    );
  }

  Widget _buildMockChart(String c1, String c2, String c3, String c4, String c5, String c6, String c7) {
    return Container(
      height: 150,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20), border: Border.all(color: AppColors.border)),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [0.6, 0.4, 0.8, 0.5, 0.7, 0.9, 0.3].map((h) => Container(width: 12, height: 100 * h, decoration: BoxDecoration(color: AppColors.primaryGreen.withOpacity(0.6), borderRadius: BorderRadius.circular(4)))).toList(),
      ),
    );
  }

  Widget _buildHistoryListItem(String title, String val, String sub) {
    return ListTile(
      title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold)),
      subtitle: Text(sub),
      trailing: Text(val, style: const TextStyle(color: AppColors.primaryGreen, fontWeight: FontWeight.bold)),
    );
  }

  Widget _buildActionCard(String label, IconData icon, Color color) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16), border: Border.all(color: AppColors.border)),
      child: ListTile(
        leading: Icon(icon, color: color),
        title: Text(label, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500)),
        trailing: const Icon(Icons.download_rounded),
        onTap: () {},
      ),
    );
  }
}
