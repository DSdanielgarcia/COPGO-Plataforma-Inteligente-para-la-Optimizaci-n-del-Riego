import 'package:flutter/material.dart';
import '../../../../core/theme/app_theme.dart';
import '../../../widgets/shared_widgets.dart';

class BillingScreen extends StatelessWidget {
  const BillingScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: const CopgoAppBar(title: 'Facturación'),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildPlanSummary(context),
            const SizedBox(height: 24),
            const SectionLabel(text: 'Métodos de Pago'),
            _buildPaymentMethods(context),
            const SizedBox(height: 24),
            const SectionLabel(text: 'Historial de Pagos'),
            _buildPaymentHistory(context),
            const SizedBox(height: 32),
          ],
        ),
      ),
    );
  }

  Widget _buildPlanSummary(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        gradient: const LinearGradient(colors: [AppColors.darkGreen, AppColors.primaryGreen], begin: Alignment.topLeft, end: Alignment.bottomRight),
        borderRadius: BorderRadius.circular(24),
        boxShadow: [BoxShadow(color: AppColors.primaryGreen.withOpacity(0.3), blurRadius: 20, offset: const Offset(0, 8))],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text('Plan Actual', style: TextStyle(color: Colors.white70, fontSize: 12)),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(color: Colors.white24, borderRadius: BorderRadius.circular(20)),
                child: const Text('ACTIVO', style: TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.bold)),
              ),
            ],
          ),
          const SizedBox(height: 8),
          const Text('Premium Anual', style: TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.bold)),
          const SizedBox(height: 24),
          const Divider(color: Colors.white24),
          const SizedBox(height: 16),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              _buildMiniInfo('Próximo Pago', '15 Jul, 2024'),
              _buildMiniInfo('Monto', '\$1,200 MXN'),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildMiniInfo(String label, String val) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(color: Colors.white70, fontSize: 11)),
        Text(val, style: const TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.bold)),
      ],
    );
  }

  Widget _buildPaymentMethods(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20), border: Border.all(color: AppColors.border, width: 0.5)),
      child: Column(
        children: [
          const ListTile(
            leading: Icon(Icons.credit_card_rounded, color: AppColors.primaryGreen),
            title: Text('•••• 4242', style: TextStyle(fontWeight: FontWeight.bold)),
            subtitle: Text('Visa - Expira 12/26'),
            trailing: Icon(Icons.check_circle, color: AppColors.primaryGreen),
          ),
          const Divider(),
          TextButton.icon(
            onPressed: () {},
            icon: const Icon(Icons.add_rounded),
            label: const Text('Agregar nuevo método'),
          ),
        ],
      ),
    );
  }

  Widget _buildPaymentHistory(BuildContext context) {
    return ListView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: 3,
      itemBuilder: (context, index) => Container(
        margin: const EdgeInsets.only(bottom: 12),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16), border: Border.all(color: AppColors.border, width: 0.5)),
        child: ListTile(
          leading: Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(color: AppColors.pastelGreen, shape: BoxShape.circle),
            child: const Icon(Icons.receipt_long_rounded, color: AppColors.primaryGreen, size: 20),
          ),
          title: const Text('Renovación Premium', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
          subtitle: const Text('15 Mayo, 2024 • PDF', style: TextStyle(fontSize: 12)),
          trailing: const Text('\$1,200', style: TextStyle(fontWeight: FontWeight.bold)),
          onTap: () {},
        ),
      ),
    );
  }
}
