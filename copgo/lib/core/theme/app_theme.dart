import 'package:flutter/material.dart';

class AppColors {
  // Brand
  static const darkGreen = Color(0xFF1A3A2A);
  static const primaryGreen = Color(0xFF2E7D32);
  static const lightGreen = Color(0xFFA8D8A8);
  static const pastelGreen = Color(0xFFE8F5E9);

  // Semantic
  static const waterBlue = Color(0xFF1565C0);
  static const waterBluePastel = Color(0xFFE3F2FD);
  static const amber = Color(0xFFFF9800);
  static const amberPastel = Color(0xFFFFF8E1);
  static const danger = Color(0xFFF44336);
  static const dangerPastel = Color(0xFFFCE4EC);
  static const orange = Color(0xFFE65100);
  static const purple = Color(0xFF9C27B0);
  static const purplePastel = Color(0xFFF3E5F5);

  // Neutrals
  static const background = Color(0xFFF5F5F0);
  static const backgroundDark = Color(0xFF121212);
  static const surfaceDark = Color(0xFF1E1E1E);
  static const cardWhite = Color(0xFFFFFFFF);
  static const textPrimary = Color(0xFF1A1A1A);
  static const textPrimaryDark = Color(0xFFF5F5F5);
  static const textSecondary = Color(0xFF888888);
  static const textSecondaryDark = Color(0xFFB0B0B0);
  static const textTertiary = Color(0xFFAAAAAA);
  static const border = Color(0xFFE8E8E4);
  static const borderDark = Color(0xFF333333);
  static const divider = Color(0xFFF0F0F0);

  // AI badge
  static const aiBlueBg = Color(0xFFE8F0FE);
  static const aiBlueBorder = Color(0xFFAAC4F5);
  static const aiBlueText = Color(0xFF1A56B0);
}

class AppTextStyles {
  static TextStyle getBase(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return TextStyle(
      fontFamily: 'Roboto',
      color: isDark ? AppColors.textPrimaryDark : AppColors.textPrimary,
    );
  }

  static TextStyle h1(BuildContext context) => getBase(context).copyWith(fontSize: 22, fontWeight: FontWeight.w700);
  static TextStyle h2(BuildContext context) => getBase(context).copyWith(fontSize: 18, fontWeight: FontWeight.w600);
  static TextStyle h3(BuildContext context) => getBase(context).copyWith(fontSize: 16, fontWeight: FontWeight.w600);
  static TextStyle kpiValue(BuildContext context) => getBase(context).copyWith(fontSize: 26, fontWeight: FontWeight.w700);
  static TextStyle body(BuildContext context) => getBase(context).copyWith(fontSize: 14);
  static TextStyle caption(BuildContext context) => getBase(context).copyWith(fontSize: 12, color: AppColors.textSecondary);
  static TextStyle tiny(BuildContext context) => getBase(context).copyWith(fontSize: 10, color: AppColors.textTertiary);
  
  static const label = TextStyle(
    fontSize: 11,
    fontWeight: FontWeight.w500,
    color: AppColors.textSecondary,
    letterSpacing: 0.5,
  );

  static const labelAllCaps = TextStyle(
    fontSize: 11,
    fontWeight: FontWeight.w900,
    color: AppColors.textSecondary,
    letterSpacing: 1.2,
  );
}

class AppSpacing {
  static const sm = 8.0;
  static const md = 12.0;
  static const lg = 16.0;
  static const screenPad = EdgeInsets.symmetric(horizontal: 16);
}

class AppRadius {
  static const card = Radius.circular(16);
  static const cardRRect = BorderRadius.all(card);
  static const badge = BorderRadius.all(Radius.circular(20));
  static const chartRRect = BorderRadius.all(Radius.circular(14));
}

class AppTheme {
  static ThemeData get lightTheme => ThemeData(
        useMaterial3: true,
        brightness: Brightness.light,
        scaffoldBackgroundColor: AppColors.background,
        colorScheme: ColorScheme.fromSeed(
          seedColor: AppColors.primaryGreen,
          primary: AppColors.primaryGreen,
          surface: AppColors.cardWhite,
          onSurface: AppColors.textPrimary,
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: AppColors.darkGreen,
          foregroundColor: Colors.white,
          elevation: 0,
          centerTitle: true,
          titleTextStyle: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Colors.white),
        ),
        cardTheme: CardThemeData(
          color: AppColors.cardWhite,
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: AppRadius.cardRRect,
            side: const BorderSide(color: AppColors.border, width: 1),
          ),
        ),
        dividerColor: AppColors.divider,
      );

  static ThemeData get darkTheme => ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        scaffoldBackgroundColor: AppColors.backgroundDark,
        colorScheme: ColorScheme.fromSeed(
          seedColor: AppColors.primaryGreen,
          brightness: Brightness.dark,
          primary: AppColors.primaryGreen,
          surface: AppColors.surfaceDark,
          onSurface: AppColors.textPrimaryDark,
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: Color(0xFF0A0A0A),
          foregroundColor: Colors.white,
          elevation: 0,
          centerTitle: true,
          titleTextStyle: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Colors.white),
        ),
        cardTheme: CardThemeData(
          color: AppColors.surfaceDark,
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: AppRadius.cardRRect,
            side: const BorderSide(color: AppColors.borderDark, width: 1),
          ),
        ),
        dividerColor: AppColors.borderDark,
      );
}
