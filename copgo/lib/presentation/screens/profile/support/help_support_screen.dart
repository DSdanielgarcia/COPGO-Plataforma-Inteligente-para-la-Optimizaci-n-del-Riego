import 'package:flutter/material.dart';
import '../../../../core/theme/app_theme.dart';
import '../../../widgets/shared_widgets.dart';

class HelpSupportScreen extends StatelessWidget {
  const HelpSupportScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: const CopgoAppBar(title: 'Ayuda y Soporte'),
      body: SingleChildScrollView(
        child: Column(
          children: [
            _buildSupportHero(context),
            const SectionLabel(text: 'Preguntas Frecuentes'),
            _buildFAQList(),
            const SectionLabel(text: 'Canales de Contacto'),
            _buildContactGrid(),
            const SizedBox(height: 24),
            _buildReportButton(context),
            const SizedBox(height: 40),
          ],
        ),
      ),
    );
  }

  Widget _buildSupportHero(BuildContext context) {
    return Container(
      width: double.infinity,
      color: Colors.white,
      padding: const EdgeInsets.all(24),
      child: Column(
        children: [
          const Icon(Icons.support_agent_rounded, size: 64, color: AppColors.primaryGreen),
          const SizedBox(height: 16),
          Text('¿En qué podemos ayudarte?', style: AppTextStyles.h2(context)),
          const SizedBox(height: 8),
          const Text('Busca en nuestras guías o contacta a un experto.', textAlign: TextAlign.center),
          const SizedBox(height: 20),
          TextField(
            decoration: InputDecoration(
              hintText: 'Buscar ayuda...',
              prefixIcon: const Icon(Icons.search),
              filled: true,
              fillColor: AppColors.background,
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(30), borderSide: BorderSide.none),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFAQList() {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        children: [
          _faqItem('¿Cómo vincular un nuevo sensor ESP32?'),
          _faqItem('Mi sistema no está regando automáticamente'),
          _faqItem('¿Qué significan los colores de humedad?'),
        ],
      ),
    );
  }

  Widget _faqItem(String title) {
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16)),
      child: ListTile(
        title: Text(title, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500)),
        trailing: const Icon(Icons.chevron_right_rounded),
        onTap: () {},
      ),
    );
  }

  Widget _buildContactGrid() {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        children: [
          _contactCard('Chat en Vivo', Icons.chat_bubble_outline_rounded, Colors.blue),
          const SizedBox(width: 12),
          _contactCard('Enviar Email', Icons.alternate_email_rounded, Colors.orange),
        ],
      ),
    );
  }

  Widget _contactCard(String label, IconData icon, Color color) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 20),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20), border: Border.all(color: AppColors.border, width: 0.5)),
        child: Column(
          children: [
            Icon(icon, color: color),
            const SizedBox(height: 8),
            Text(label, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
          ],
        ),
      ),
    );
  }

  Widget _buildReportButton(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: SizedBox(
        width: double.infinity,
        height: 54,
        child: OutlinedButton.icon(
          onPressed: () {},
          icon: const Icon(Icons.bug_report_outlined),
          label: const Text('REPORTAR UN PROBLEMA'),
          style: OutlinedButton.styleFrom(
            side: const BorderSide(color: AppColors.danger),
            foregroundColor: AppColors.danger,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          ),
        ),
      ),
    );
  }
}
