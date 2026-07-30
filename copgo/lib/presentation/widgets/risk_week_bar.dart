import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import '../../data/models/parcela.dart';

class RiskWeekBar extends StatelessWidget {
  final List<DayRisk> days;

  const RiskWeekBar({super.key, required this.days});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: days.map((d) => Expanded(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 2),
          child: _RiskDayItem(day: d),
        ),
      )).toList(),
    );
  }
}

class _RiskDayItem extends StatelessWidget {
  final DayRisk day;
  const _RiskDayItem({required this.day});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Container(
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
      decoration: BoxDecoration(
        color: theme.cardTheme.color,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: theme.dividerColor.withOpacity(0.1), width: 1),
      ),
      child: Column(
        children: [
          Text(
            day.dayLabel,
            style: AppTextStyles.tiny(context).copyWith(fontSize: 9),
          ),
          const SizedBox(height: 6),
          SizedBox(
            height: 44,
            child: Column(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                Expanded(
                  child: Container(
                    decoration: BoxDecoration(
                      color: isDark ? Colors.white10 : AppColors.background,
                      borderRadius: BorderRadius.circular(4),
                    ),
                    child: Align(
                      alignment: Alignment.bottomCenter,
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 700),
                        curve: Curves.easeOut,
                        width: double.infinity,
                        height: 44 * day.riskPct,
                        decoration: BoxDecoration(
                          color: day.color,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(4),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 5),
          Text(
            '${(day.riskPct * 100).toInt()}%',
            style: TextStyle(
              fontSize: 9,
              color: day.color,
              fontWeight: FontWeight.bold,
            ),
          ),
        ],
      ),
    );
  }
}
