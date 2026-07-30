import 'package:flutter/material.dart';
import '../../../../core/theme/app_theme.dart';
import '../../../widgets/shared_widgets.dart';

class EditProfileScreen extends StatefulWidget {
  const EditProfileScreen({super.key});

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  final _formKey = GlobalKey<FormState>();
  
  // Controllers
  late TextEditingController _nameController;
  late TextEditingController _emailController;
  late TextEditingController _phoneController;
  late TextEditingController _addressController;
  late TextEditingController _cityController;
  late TextEditingController _stateController;
  late TextEditingController _zipController;

  @override
  void initState() {
    super.initState();
    _nameController = TextEditingController(text: 'Daniel Agrotech');
    _emailController = TextEditingController(text: 'daniel.copgo@example.com');
    _phoneController = TextEditingController(text: '+52 662 123 4567');
    _addressController = TextEditingController(text: 'Blvd. Luis Encinas J. S/N');
    _cityController = TextEditingController(text: 'Hermosillo');
    _stateController = TextEditingController(text: 'Sonora');
    _zipController = TextEditingController(text: '83000');
  }

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _phoneController.dispose();
    _addressController.dispose();
    _cityController.dispose();
    _stateController.dispose();
    _zipController.dispose();
    super.dispose();
  }

  void _saveChanges() {
    if (_formKey.currentState!.validate()) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('✅ Perfil actualizado correctamente'), backgroundColor: AppColors.primaryGreen),
      );
      Navigator.pop(context);
    }
  }

  void _restoreData() {
    setState(() {
      _nameController.text = 'Daniel Agrotech';
      _emailController.text = 'daniel.copgo@example.com';
      // ... restore others
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      appBar: const CopgoAppBar(title: 'Editar Perfil'),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildPhotoSection(),
              const SizedBox(height: 32),
              const SectionLabel(text: 'Información Personal'),
              _buildTextField(_nameController, 'Nombre Completo', Icons.person_outline),
              _buildTextField(_emailController, 'Correo Electrónico', Icons.email_outlined, keyboardType: TextInputType.emailAddress),
              _buildTextField(_phoneController, 'Teléfono', Icons.phone_android_outlined, keyboardType: TextInputType.phone),
              const SizedBox(height: 16),
              const SectionLabel(text: 'Dirección'),
              _buildTextField(_addressController, 'Calle y Número', Icons.home_outlined),
              Row(
                children: [
                  Expanded(child: _buildTextField(_cityController, 'Ciudad', Icons.location_city_outlined)),
                  const SizedBox(width: 12),
                  Expanded(child: _buildTextField(_stateController, 'Estado', Icons.map_outlined)),
                ],
              ),
              _buildTextField(_zipController, 'Código Postal', Icons.markunread_mailbox_outlined, keyboardType: TextInputType.number),
              const SizedBox(height: 24),
              const SectionLabel(text: 'Información de Cuenta'),
              _buildAccountInfoTile('Fecha de Registro', '15 de Mayo, 2024'),
              _buildAccountInfoTile('Estado', 'Activo', color: AppColors.primaryGreen),
              _buildAccountInfoTile('Tipo de Cuenta', 'Premium (Anual)'),
              const SizedBox(height: 40),
              _buildActionButtons(),
              const SizedBox(height: 40),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildPhotoSection() {
    return Center(
      child: Column(
        children: [
          Stack(
            alignment: Alignment.bottomRight,
            children: [
              const CircleAvatar(
                radius: 50,
                backgroundImage: NetworkImage('https://i.pravatar.cc/300'),
              ),
              GestureDetector(
                onTap: () {},
                child: Container(
                  padding: const EdgeInsets.all(8),
                  decoration: const BoxDecoration(color: AppColors.primaryGreen, shape: BoxShape.circle),
                  child: const Icon(Icons.camera_alt_rounded, color: Colors.white, size: 20),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          TextButton(onPressed: () {}, child: const Text('Cambiar Foto', style: TextStyle(fontWeight: FontWeight.bold))),
        ],
      ),
    );
  }

  Widget _buildTextField(TextEditingController controller, String label, IconData icon, {TextInputType keyboardType = TextInputType.text}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: TextFormField(
        controller: controller,
        keyboardType: keyboardType,
        decoration: InputDecoration(
          labelText: label,
          prefixIcon: Icon(icon, size: 20, color: AppColors.primaryGreen),
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        ),
        validator: (value) => value == null || value.isEmpty ? 'Este campo es requerido' : null,
      ),
    );
  }

  Widget _buildAccountInfoTile(String label, String value, {Color? color}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: AppTextStyles.body(context).copyWith(color: AppColors.textSecondary)),
          Text(value, style: AppTextStyles.body(context).copyWith(fontWeight: FontWeight.bold, color: color)),
        ],
      ),
    );
  }

  Widget _buildActionButtons() {
    return Column(
      children: [
        SizedBox(
          width: double.infinity,
          height: 54,
          child: ElevatedButton(
            onPressed: _saveChanges,
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.primaryGreen,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            ),
            child: const Text('GUARDAR CAMBIOS', style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 1)),
          ),
        ),
        const SizedBox(height: 12),
        TextButton(
          onPressed: _restoreData,
          child: const Text('Restaurar datos originales', style: TextStyle(color: AppColors.textSecondary)),
        ),
      ],
    );
  }
}
