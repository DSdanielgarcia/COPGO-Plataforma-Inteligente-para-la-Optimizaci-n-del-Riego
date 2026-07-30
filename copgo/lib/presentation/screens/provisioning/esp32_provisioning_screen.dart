import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/theme/app_theme.dart';
import '../../../data/models/parcela.dart';
import '../../../data/providers/parcel_provider.dart';
import '../../widgets/shared_widgets.dart';

class Esp32ProvisioningScreen extends ConsumerStatefulWidget {
  final Parcela parcela;

  const Esp32ProvisioningScreen({super.key, required this.parcela});

  @override
  ConsumerState<Esp32ProvisioningScreen> createState() => _Esp32ProvisioningScreenState();
}

class _Esp32ProvisioningScreenState extends ConsumerState<Esp32ProvisioningScreen> {
  int _currentStep = 0;
  bool _isSending = false;
  bool _isSuccess = false;
  
  final _ssidController = TextEditingController();
  final _passController = TextEditingController();
  final _formKey = GlobalKey<FormState>();

  String? _deviceId;
  String? _errorMessage;

  @override
  void dispose() {
    _ssidController.dispose();
    _passController.dispose();
    super.dispose();
  }

  Future<void> _sendConfig() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _isSending = true;
      _errorMessage = null;
    });

    try {
      final provisioning = ref.read(provisioningServiceProvider);
      final repo = ref.read(deviceRepositoryProvider);

      final res = await provisioning.sendConfig(
        ssid: _ssidController.text.trim(),
        password: _passController.text,
        parcelaId: widget.parcela.id,
        lat: widget.parcela.latitude,
        lon: widget.parcela.longitude,
      );

      if (res['success'] == true) {
        _deviceId = res['device_id'];

        await repo.registerDevice(
          parcelaId: widget.parcela.id,
          deviceId: _deviceId!,
          ssid: _ssidController.text.trim(),
          lat: widget.parcela.latitude,
          lon: widget.parcela.longitude,
        );

        if (mounted) {
          setState(() {
            _isSuccess = true;
          });
        }
      } else {
        throw Exception(res['message'] ?? 'Error desconocido del ESP32');
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorMessage = e.toString().replaceAll('Exception: ', '');
        });
      }
    } finally {
      if (mounted) {
        setState(() => _isSending = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: const CopgoAppBar(title: 'Vincular ESP32'),
      body: _isSuccess ? _buildSuccessBody() : _buildStepperBody(),
    );
  }

  Widget _buildSuccessBody() {
    return SafeArea(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.check_circle_rounded, size: 80, color: AppColors.primaryGreen),
              const SizedBox(height: 24),
              Text('¡Vinculación Exitosa!', style: AppTextStyles.h1(context)),
              const SizedBox(height: 12),
              Text(
                'El dispositivo $_deviceId ha sido configurado y registrado en la parcela ${widget.parcela.name}.',
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 14),
              ),
              const SizedBox(height: 48),
              SizedBox(
                width: double.infinity,
                height: 54,
                child: ElevatedButton(
                  onPressed: () => Navigator.pop(context),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primaryGreen,
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                  ),
                  child: const Text('FINALIZAR Y VOLVER', style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 1)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStepperBody() {
    return SafeArea(
      child: Stepper(
        type: StepperType.vertical, 
        currentStep: _currentStep,
        onStepCancel: _currentStep > 0 && !_isSending ? () => setState(() => _currentStep--) : null,
        onStepContinue: () {
          if (_currentStep < 3) {
            setState(() => _currentStep++);
          } else if (_currentStep == 3) {
            _sendConfig();
          }
        },
        controlsBuilder: (context, details) {
          return Padding(
            padding: const EdgeInsets.only(top: 24),
            child: Column(
              children: [
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: ElevatedButton(
                    onPressed: _isSending ? null : details.onStepContinue,
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primaryGreen,
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    child: _isSending 
                      ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                      : Text(_currentStep == 3 ? 'ENVIAR CONFIGURACIÓN' : 'CONTINUAR'),
                  ),
                ),
                if (_currentStep > 0 && !_isSending) ...[
                  const SizedBox(height: 12),
                  SizedBox(
                    width: double.infinity,
                    height: 48,
                    child: OutlinedButton(
                      onPressed: details.onStepCancel,
                      style: OutlinedButton.styleFrom(
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                      child: const Text('ATRÁS'),
                    ),
                  ),
                ],
              ],
            ),
          );
        },
        steps: [
          Step(
            title: const Text('Inicio', style: TextStyle(fontWeight: FontWeight.bold)),
            isActive: _currentStep >= 0,
            state: _currentStep > 0 ? StepState.complete : StepState.indexed,
            content: _buildStep1(),
          ),
          Step(
            title: const Text('Conexión', style: TextStyle(fontWeight: FontWeight.bold)),
            isActive: _currentStep >= 1,
            state: _currentStep > 1 ? StepState.complete : StepState.indexed,
            content: _buildStep2(),
          ),
          Step(
            title: const Text('Configuración WiFi', style: TextStyle(fontWeight: FontWeight.bold)),
            isActive: _currentStep >= 2,
            state: _currentStep > 2 ? StepState.complete : StepState.indexed,
            content: _buildStep3(),
          ),
          Step(
            title: const Text('Finalizar', style: TextStyle(fontWeight: FontWeight.bold)),
            isActive: _currentStep >= 3,
            state: _errorMessage != null ? StepState.error : StepState.indexed,
            content: _buildStep4(),
          ),
        ],
      ),
    );
  }

  Widget _buildStep1() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Icon(Icons.power_settings_new_rounded, size: 40, color: AppColors.primaryGreen),
        const SizedBox(height: 12),
        Text('Enciende tu dispositivo', style: AppTextStyles.h3(context)),
        const SizedBox(height: 8),
        const Text(
          'Conecta el ESP32 a la corriente. El LED debe parpadear lentamente.',
          style: TextStyle(fontSize: 13, height: 1.4),
        ),
      ],
    );
  }

  Widget _buildStep2() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Icon(Icons.wifi_tethering_rounded, size: 40, color: AppColors.primaryGreen),
        const SizedBox(height: 12),
        Text('Conéctate a la red temporal', style: AppTextStyles.h3(context)),
        const SizedBox(height: 8),
        const Text('Busca esta red en los ajustes WiFi de tu móvil:', style: TextStyle(fontSize: 13)),
        Container(
          margin: const EdgeInsets.symmetric(vertical: 12),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: AppColors.primaryGreen.withOpacity(0.3)),
          ),
          child: const Row(
            children: [
              Icon(Icons.wifi, color: AppColors.primaryGreen, size: 18),
              SizedBox(width: 10),
              Text('COPGO-SETUP-XXXXXX', style: TextStyle(fontFamily: 'monospace', fontWeight: FontWeight.bold, fontSize: 13)),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildStep3() {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Indica el WiFi permanente de tu parcela:', style: TextStyle(fontSize: 13)),
          const SizedBox(height: 16),
          TextFormField(
            controller: _ssidController,
            style: const TextStyle(fontSize: 14),
            decoration: InputDecoration(
              labelText: 'Nombre de Red (SSID)',
              prefixIcon: const Icon(Icons.wifi_rounded, size: 20),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
              contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
            ),
            validator: (v) => v == null || v.isEmpty ? 'Requerido' : null,
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _passController,
            obscureText: true,
            style: const TextStyle(fontSize: 14),
            decoration: InputDecoration(
              labelText: 'Contraseña WiFi',
              prefixIcon: const Icon(Icons.lock_outline_rounded, size: 20),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
              contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
            ),
            validator: (v) => v == null || v.isEmpty ? 'Requerido' : null,
          ),
        ],
      ),
    );
  }

  Widget _buildStep4() {
    if (_errorMessage != null) {
      return Column(
        children: [
          const Icon(Icons.error_outline_rounded, size: 54, color: AppColors.danger),
          const SizedBox(height: 12),
          const Text('Error de Comunicación', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
          const SizedBox(height: 8),
          Text(_errorMessage!, textAlign: TextAlign.center, style: const TextStyle(color: AppColors.textSecondary, fontSize: 12)),
          const SizedBox(height: 20),
          OutlinedButton(
            onPressed: () => setState(() {
              _errorMessage = null;
              _currentStep = 1;
            }),
            child: const Text('REINTENTAR PASOS'),
          ),
        ],
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Revisa los datos antes de enviar:', style: TextStyle(fontSize: 13)),
        const SizedBox(height: 16),
        _buildInfoRow('Parcela:', widget.parcela.name),
        _buildInfoRow('WiFi:', _ssidController.text),
        const SizedBox(height: 16),
        const Text(
          'Se enviarán los datos al ESP32. El dispositivo se reiniciará automáticamente.',
          style: TextStyle(fontSize: 11, color: AppColors.textSecondary, fontStyle: FontStyle.italic),
        ),
      ],
    );
  }

  Widget _buildInfoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          Text(label, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
          const SizedBox(width: 8),
          Expanded(child: Text(value, style: const TextStyle(fontSize: 13), overflow: TextOverflow.ellipsis)),
        ],
      ),
    );
  }
}
