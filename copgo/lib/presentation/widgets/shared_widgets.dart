import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import '../../data/models/parcela.dart';
import '../screens/notifications/notifications_screen.dart';
import '../screens/history/history_screen.dart';
import '../screens/profile/profile_screen.dart';
import '../screens/dashboard/dashboard_screen.dart';
import '../screens/weather/weather_dashboard_screen.dart';

// ─── AI Badge ─────────────────────────────────────────────────────────────────

class AiBadge extends StatelessWidget {
  final String label;
  const AiBadge({super.key, this.label = 'Predicción IA'});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      constraints: const BoxConstraints(maxWidth: 160),
      decoration: BoxDecoration(
        color: isDark ? AppColors.aiBlueText.withOpacity(0.1) : AppColors.aiBlueBg,
        border: Border.all(color: isDark ? AppColors.aiBlueText.withOpacity(0.5) : AppColors.aiBlueBorder, width: 0.5),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.auto_awesome, size: 10, color: isDark ? AppColors.lightGreen : AppColors.aiBlueText),
          const SizedBox(width: 4),
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 9,
                fontWeight: FontWeight.w500,
                color: isDark ? AppColors.lightGreen : AppColors.aiBlueText,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// ─── Status Badge ─────────────────────────────────────────────────────────────

class StatusBadge extends StatelessWidget {
  final HydricStatus status;
  final double fontSize;

  const StatusBadge({super.key, required this.status, this.fontSize = 11});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: status.bgColor,
        border: Border.all(color: status.borderColor, width: 0.5),
        borderRadius: AppRadius.badge,
      ),
      child: Text(
        status.label,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontSize: fontSize,
          fontWeight: FontWeight.w500,
          color: status.color,
        ),
      ),
    );
  }
}

// ─── Humidity Bar ─────────────────────────────────────────────────────────────

class HumidityBar extends StatelessWidget {
  final double value; // 0–100
  final double height;
  final Color? color;

  const HumidityBar({
    super.key,
    required this.value,
    this.height = 5,
    this.color,
  });

  Color get _barColor {
    if (color != null) return color!;
    if (value < 30) return AppColors.danger;
    if (value < 50) return AppColors.amber;
    return AppColors.primaryGreen;
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        return ClipRRect(
          borderRadius: BorderRadius.circular(height),
          child: Stack(
            children: [
              Container(
                height: height,
                width: constraints.maxWidth,
                color: AppColors.divider,
              ),
              AnimatedContainer(
                duration: const Duration(milliseconds: 600),
                curve: Curves.easeOut,
                height: height,
                width: constraints.maxWidth * (value / 100).clamp(0.0, 1.0),
                decoration: BoxDecoration(
                  color: _barColor,
                  borderRadius: BorderRadius.circular(height),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

// ─── Section Label ────────────────────────────────────────────────────────────

class SectionLabel extends StatelessWidget {
  final String text;
  final Widget? trailing;

  const SectionLabel({super.key, required this.text, this.trailing});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: AppSpacing.screenPad.copyWith(top: 16, bottom: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Text(
              text, 
              style: AppTextStyles.labelAllCaps,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          if (trailing != null) trailing!,
        ],
      ),
    );
  }
}

// ─── Live Dot ─────────────────────────────────────────────────────────────────

class LiveDot extends StatefulWidget {
  final Color color;
  final double size;
  const LiveDot({super.key, this.color = AppColors.primaryGreen, this.size = 7});

  @override
  State<LiveDot> createState() => _LiveDotState();
}

class _LiveDotState extends State<LiveDot> with SingleTickerProviderStateMixin {
  late AnimationController _ctrl;
  late Animation<double> _anim;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1600),
    )..repeat(reverse: true);
    _anim = Tween<double>(begin: 1.0, end: 0.25).animate(
      CurvedAnimation(parent: _ctrl, curve: Curves.easeInOut),
    );
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _anim,
      builder: (_, __) => Opacity(
        opacity: _anim.value,
        child: Container(
          width: widget.size,
          height: widget.size,
          decoration: BoxDecoration(
            color: widget.color,
            shape: BoxShape.circle,
          ),
        ),
      ),
    );
  }
}

// ─── copgo App Bar ─────────────────────────────────────────────────────────────

class CopgoAppBar extends StatelessWidget implements PreferredSizeWidget {
  final String title;
  final List<Widget>? actions;
  final bool showBack;

  const CopgoAppBar({
    super.key,
    required this.title,
    this.actions,
    this.showBack = true,
  });

  @override
  Widget build(BuildContext context) {
    return AppBar(
      title: Text(title),
      leading: showBack
          ? IconButton(
              icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18),
              onPressed: () => Navigator.pop(context),
            )
          : null,
      actions: actions,
    );
  }

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);
}

// ─── App Bottom Nav ───────────────────────────────────────────────────────────

class AgrotechBottomNav extends StatelessWidget {
  final int selectedIndex;
  final ValueChanged<int> onTap;
  final bool hasAlert;

  const AgrotechBottomNav({
    super.key,
    required this.selectedIndex,
    required this.onTap,
    this.hasAlert = false,
  });

  @override
  Widget build(BuildContext context) {
    final items = [
      {'icon': Icons.grid_view_rounded, 'label': 'Campos'},
      {'icon': Icons.show_chart_rounded, 'label': 'Historial'},
      {'icon': Icons.notifications_outlined, 'label': 'Alertas'},
      {'icon': Icons.wb_sunny_outlined, 'label': 'Clima'},
      {'icon': Icons.person_outline_rounded, 'label': 'Perfil'},
    ];

    return Container(
      decoration: BoxDecoration(
        color: Theme.of(context).appBarTheme.backgroundColor ?? AppColors.darkGreen,
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.2),
            blurRadius: 10,
            offset: const Offset(0, -2),
          ),
        ],
      ),
      padding: EdgeInsets.only(
        top: 10,
        bottom: MediaQuery.of(context).padding.bottom + 10,
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        children: List.generate(items.length, (i) {
          final isSelected = i == selectedIndex;
          final isAlerts = i == 2;
          return GestureDetector(
            onTap: () {
              if (i == selectedIndex) return;
              
              Widget screen;
              switch (i) {
                case 0: screen = const DashboardScreen(); break;
                case 1: screen = const HistoryScreen(); break;
                case 2: screen = const NotificationsScreen(); break;
                case 3: screen = const WeatherDashboardScreen(); break;
                case 4: screen = const ProfileScreen(); break;
                default: screen = const DashboardScreen();
              }

              // Navigation Fix: 
              // If going to Dashboard, pop until root.
              // If going elsewhere, push.
              if (i == 0) {
                Navigator.of(context).popUntil((route) => route.isFirst);
              } else {
                Navigator.of(context).push(
                  PageRouteBuilder(
                    pageBuilder: (context, anim, __) => screen,
                    transitionsBuilder: (context, anim, __, child) => FadeTransition(opacity: anim, child: child),
                    transitionDuration: const Duration(milliseconds: 200),
                  ),
                );
              }
            },
            behavior: HitTestBehavior.opaque,
            child: Stack(
              clipBehavior: Clip.none,
              children: [
                Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      items[i]['icon'] as IconData,
                      size: 20,
                      color: isSelected ? Colors.white : AppColors.lightGreen,
                    ),
                    const SizedBox(height: 3),
                    Text(
                      items[i]['label'] as String,
                      style: TextStyle(
                        fontSize: 10,
                        color: isSelected ? Colors.white : AppColors.lightGreen,
                        fontWeight: isSelected ? FontWeight.w500 : FontWeight.normal,
                      ),
                    ),
                  ],
                ),
                if (isAlerts && hasAlert)
                  Positioned(
                    top: -2,
                    right: -2,
                    child: Container(
                      width: 7,
                      height: 7,
                      decoration: const BoxDecoration(
                        color: AppColors.danger,
                        shape: BoxShape.circle,
                      ),
                    ),
                  ),
              ],
            ),
          );
        }),
      ),
    );
  }
}
