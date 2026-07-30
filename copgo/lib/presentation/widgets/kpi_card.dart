import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import 'shared_widgets.dart';

class KpiCard extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final String label;
  final String value;
  final Color valueColor;
  final String? subLabel;
  final String? tagText;
  final Color? tagBg;
  final Color? tagFg;
  final double? barValue; // 0–100, optional

  const KpiCard({
    super.key,
    required this.icon,
    required this.iconColor,
    required this.label,
    required this.value,
    required this.valueColor,
    this.subLabel,
    this.tagText,
    this.tagBg,
    this.tagFg,
    this.barValue,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 10),
      decoration: BoxDecoration(
        color: theme.cardTheme.color,
        borderRadius: AppRadius.cardRRect,
        border: Border.all(color: theme.dividerColor.withOpacity(0.1), width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Icon + label row
          Row(
            children: [
              Icon(icon, size: 12, color: iconColor),
              const SizedBox(width: 4),
              Expanded(
                child: Text(
                  label,
                  style: AppTextStyles.label.copyWith(fontSize: 10),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),

          // Main value
          Expanded(
            child: Align(
              alignment: Alignment.centerLeft,
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(value,
                    style: AppTextStyles.kpiValue(context).copyWith(
                      fontSize: 22,
                      color: valueColor,
                    )),
              ),
            ),
          ),

          // Optional bar
          if (barValue != null) ...[
            const SizedBox(height: 4),
            HumidityBar(value: barValue!, color: valueColor, height: 3),
          ],

          // Sub label
          if (subLabel != null) ...[
            const SizedBox(height: 2),
            Text(
              subLabel!, 
              style: AppTextStyles.tiny(context).copyWith(fontSize: 8),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ],

          // Tag badge
          if (tagText != null) ...[
            const SizedBox(height: 4),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: tagBg ?? AppColors.pastelGreen,
                borderRadius: BorderRadius.circular(8),
              ),
              child: Text(
                tagText!,
                style: TextStyle(
                  fontSize: 8,
                  fontWeight: FontWeight.w600,
                  color: tagFg ?? AppColors.primaryGreen,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
