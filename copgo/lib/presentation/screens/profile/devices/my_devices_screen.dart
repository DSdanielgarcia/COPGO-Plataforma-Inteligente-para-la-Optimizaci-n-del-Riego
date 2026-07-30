import 'package:flutter/material.dart';
import '../../../../core/theme/app_theme.dart';
import '../../../widgets/shared_widgets.dart';

class DeviceModel {
  final String name;
  final String id;
  final String type;
  final String status; // Connected, Disconnected, Syncing
  final int battery;
  final String lastSync;

  DeviceModel({required this.name, required this.id, required this.type, required this.status, required this.battery, required this.lastSync});
}

class MyDevicesScreen extends StatefulWidget {
  const MyDevicesScreen({super.key});

  @override
  State<MyDevicesScreen> createState() => _MyDevicesScreenState();
}

class _MyDevicesScreenState extends State<MyDevicesScreen> {
  final List<DeviceModel> _devices = [
    DeviceModel(name: 'Sensor Huerto A', id: 'ESP32_01_X4', type: 'Moisture v2', status: 'Connected', battery: 85, lastSync: '10 min ago'),
    DeviceModel(name: 'Válvula Principal', id: 'VALVE_CTR_09', type: 'Control Hub', status: 'Connected', battery: 100, lastSync: '2 min ago'),
    DeviceModel(name: 'Sensor Área B', id: 'ESP32_03_Z1', type: 'Moisture v2', status: 'Disconnected', battery: 12, lastSync: '2 days ago'),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: const CopgoAppBar(title: 'Mis Dispositivos'),
      body: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _devices.length,
        itemBuilder: (context, index) => _buildDeviceCard(_devices[index]),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () {},
        backgroundColor: AppColors.primaryGreen,
        icon: const Icon(Icons.add, color: Colors.white),
        label: const Text('Vincular Nuevo', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
      ),
    );
  }

  Widget _buildDeviceCard(DeviceModel device) {
    final bool isConnected = device.status == 'Connected';
    final Color statusColor = isConnected ? AppColors.primaryGreen : AppColors.danger;

    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AppColors.border, width: 0.5),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.02), blurRadius: 10, offset: const Offset(0, 4))],
      ),
      child: Column(
        children: [
          ListTile(
            contentPadding: const EdgeInsets.all(16),
            leading: Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: statusColor.withOpacity(0.1), shape: BoxShape.circle),
              child: Icon(isConnected ? Icons.memory : Icons.cloud_off, color: statusColor),
            ),
            title: Text(device.name, style: AppTextStyles.h3(context)),
            subtitle: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const SizedBox(height: 4),
                Text('ID: ${device.id}', style: AppTextStyles.tiny(context)),
                Text(device.type, style: AppTextStyles.caption(context)),
              ],
            ),
            trailing: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(
                  device.battery > 20 ? Icons.battery_charging_full_rounded : Icons.battery_alert_rounded,
                  color: device.battery > 20 ? Colors.green : Colors.red,
                  size: 20,
                ),
                Text('${device.battery}%', style: const TextStyle(fontSize: 10, fontWeight: FontWeight.bold)),
              ],
            ),
          ),
          const Divider(height: 1),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    const LiveDot(color: Colors.green, size: 6),
                    const SizedBox(width: 8),
                    Text('Sincronizado: ${device.lastSync}', style: AppTextStyles.tiny(context)),
                  ],
                ),
                TextButton(
                  onPressed: () {},
                  child: const Text('GESTIONAR', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
