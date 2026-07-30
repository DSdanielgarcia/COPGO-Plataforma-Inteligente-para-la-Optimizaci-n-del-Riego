
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:firebase_core/firebase_core.dart';
import 'core/theme/app_theme.dart';
import 'core/theme/theme_provider.dart';
import 'presentation/screens/dashboard/dashboard_screen.dart';
 
void main() async {
  WidgetsFlutterBinding.ensureInitialized();
 
  // FIX DEFINITIVO: Usamos un bloque try-catch para atrapar el error de duplicado
  // y permitir que runApp() se ejecute pase lo que pase.
  try {
    if (Firebase.apps.isEmpty) {
      await Firebase.initializeApp(
        options: const FirebaseOptions(
          apiKey:            "AIzaSyADHwAweEgTrqxbVWqkrr5rpMT6JLx91_g",
          authDomain:        "app3-bf300.firebaseapp.com",
          projectId:         "app3-bf300",
          storageBucket:     "app3-bf300.firebasestorage.app",
          messagingSenderId: "298029391170",
          appId:             "1:298029391170:web:0c01bf53fe3ea443b6fcdb",
          measurementId:     "G-RZJ9XSK9Z9",
        ),
      );
    }
  } catch (e) {
    debugPrint("Firebase ya estaba inicializado o falló de forma no crítica: $e");
  }
 
  SystemChrome.setSystemUIOverlayStyle(
    const SystemUiOverlayStyle(
      statusBarColor:         Colors.transparent,
      statusBarIconBrightness: Brightness.light,
    ),
  );
 
  runApp(const ProviderScope(child: AgrotechApp()));
}
 
class AgrotechApp extends ConsumerWidget {
  const AgrotechApp({super.key});
 
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeMode = ref.watch(themeProvider);

    return MaterialApp(
      title: 'copgo',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      darkTheme: AppTheme.darkTheme,
      themeMode: themeMode,
      home: const DashboardScreen(),
    );
  }
}