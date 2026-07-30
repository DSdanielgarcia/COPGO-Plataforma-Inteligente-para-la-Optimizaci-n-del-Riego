import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import '../../data/models/parcela.dart';
import 'shared_widgets.dart';

class ParcelaCard extends StatelessWidget {
  final Parcela parcela;
  final VoidCallback onTap;

  const ParcelaCard({super.key, required this.parcela, required this.onTap});

  Color get _skyColor {
    switch (parcela.status) {
      case HydricStatus.sequia:
      case HydricStatus.critico:
        return const Color(0xFFD4A5A5);
      case HydricStatus.riesgo:
        return const Color(0xFFB8C8B0);
      default:
        return const Color(0xFF87CEEB);
    }
  }

  Color get _groundColor {
    switch (parcela.status) {
      case HydricStatus.sequia:
      case HydricStatus.critico:
        return const Color(0xFF8A6A30);
      case HydricStatus.riesgo:
        return const Color(0xFF8A7A40);
      default:
        return const Color(0xFF5A8A5A);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        decoration: BoxDecoration(
          color: theme.cardTheme.color,
          borderRadius: AppRadius.cardRRect,
          border: Border.all(
            color: parcela.status == HydricStatus.normal
                ? (isDark ? AppColors.borderDark : AppColors.border)
                : parcela.status.borderColor,
            width: 1,
          ),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.04),
              blurRadius: 8,
              offset: const Offset(0, 4),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Field illustration (Responsive height)
            Flexible(
              flex: 3,
              child: ClipRRect(
                borderRadius: const BorderRadius.vertical(top: AppRadius.card),
                child: Stack(
                  children: [
                    // Sky
                    Container(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          colors: [_skyColor, _skyColor.withOpacity(0.7)],
                        ),
                      ),
                    ),
                    // Ground
                    Positioned(
                      bottom: 0,
                      left: 0,
                      right: 0,
                      child: Container(
                        height: 36,
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [
                              _groundColor.withOpacity(0.8),
                              _groundColor,
                            ],
                          ),
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.elliptical(80, 16),
                          ),
                        ),
                      ),
                    ),
                    // Clouds
                    Positioned(
                      top: 8,
                      left: 16,
                      child: _Cloud(opacity: 0.8),
                    ),
                    // Status dot top-right
                    Positioned(
                      top: 8,
                      right: 10,
                      child: Container(
                        width: 10,
                        height: 10,
                        decoration: BoxDecoration(
                          color: parcela.status.dotColor,
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.white, width: 1.5),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),

            // Card body
            Flexible(
              flex: 4,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(10, 8, 10, 8),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            parcela.name, 
                            style: AppTextStyles.h3(context).copyWith(fontSize: 13),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                        if (!parcela.sensorOnline)
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
                            decoration: BoxDecoration(
                              color: isDark ? Colors.white12 : const Color(0xFFF3F4F6),
                              borderRadius: AppRadius.badge,
                            ),
                            child: Text('Offline',
                                style: AppTextStyles.tiny(context).copyWith(color: AppColors.textSecondary, fontSize: 8)),
                          ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    StatusBadge(status: parcela.status, fontSize: 9),
                    const Spacer(),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Hum. ${parcela.humidity.toInt()}%',
                          style: AppTextStyles.tiny(context).copyWith(fontWeight: FontWeight.bold, fontSize: 9),
                        ),
                        Text(
                          '${parcela.hectares.toStringAsFixed(1)} ha',
                          style: AppTextStyles.tiny(context).copyWith(fontSize: 9),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    HumidityBar(value: parcela.humidity, height: 4),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Cloud extends StatelessWidget {
  final double opacity;

  const _Cloud({this.opacity = 0.8});

  @override
  Widget build(BuildContext context) {
    return Opacity(
      opacity: opacity,
      child: Row(
        children: [
          Container(
            width: 28,
            height: 14,
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(10),
            ),
          ),

          Transform.translate(
            offset: const Offset(-6, 0),
            child: Container(
              width: 22,
              height: 12,
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(10),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
