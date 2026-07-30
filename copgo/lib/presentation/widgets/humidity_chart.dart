import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import '../../data/models/parcela.dart';
import 'shared_widgets.dart';

class HumidityChart extends StatefulWidget {
  final List<HumidityPoint> points;
  final double criticalThreshold;

  const HumidityChart({
    super.key,
    required this.points,
    this.criticalThreshold = 30,
  });

  @override
  State<HumidityChart> createState() => _HumidityChartState();
}

class _HumidityChartState extends State<HumidityChart> {
  String _selected = '7D';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: theme.cardTheme.color,
        borderRadius: AppRadius.chartRRect,
        border: Border.all(color: theme.dividerColor.withOpacity(0.1), width: 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('Historial de humedad',
                  style: AppTextStyles.body(context).copyWith(fontWeight: FontWeight.w500)),
              _ToggleGroup(
                options: const ['7D', '30D', '3M'],
                selected: _selected,
                onSelect: (v) => setState(() => _selected = v),
              ),
            ],
          ),
          const SizedBox(height: 12),

          // Chart
          SizedBox(
            height: 120,
            child: CustomPaint(
              painter: _ChartPainter(
                points: widget.points,
                threshold: widget.criticalThreshold,
                dividerColor: theme.dividerColor,
              ),
              child: Container(),
            ),
          ),
          const SizedBox(height: 8),

          // X labels
          _XLabels(points: widget.points),
          const SizedBox(height: 14),

          // Legend
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: [
                _LegendItem(
                    color: AppColors.waterBlue,
                    label: 'Real',
                    isDashed: false),
                const SizedBox(width: 12),
                _LegendItem(
                    color: AppColors.purple,
                    label: 'IA Predicción',
                    isDashed: true),
                const SizedBox(width: 12),
                _LegendItem(
                    color: AppColors.danger,
                    label: 'Crítico',
                    isDashed: true),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ChartPainter extends CustomPainter {
  final List<HumidityPoint> points;
  final double threshold;
  final Color dividerColor;

  _ChartPainter({required this.points, required this.threshold, required this.dividerColor});

  @override
  void paint(Canvas canvas, Size size) {
    if (points.isEmpty) return;

    const leftPad = 28.0;
    const rightPad = 8.0;
    const topPad = 8.0;
    const bottomPad = 0.0;

    final chartW = size.width - leftPad - rightPad;
    final chartH = size.height - topPad - bottomPad;
    final minH = 0.0;
    final maxH = 100.0;

    double xOf(int i) => leftPad + (i / (points.length - 1)) * chartW;
    double yOf(double h) => topPad + chartH - ((h - minH) / (maxH - minH)) * chartH;

    // Grid + Y labels
    final gridPaint = Paint()
      ..color = dividerColor.withOpacity(0.5)
      ..strokeWidth = 0.5;
    final gridLabels = [80.0, 60.0, 40.0, 20.0];
    for (final v in gridLabels) {
      final y = yOf(v);
      canvas.drawLine(Offset(leftPad, y), Offset(size.width - rightPad, y), gridPaint);
      final tp = TextPainter(
        text: TextSpan(
          text: '${v.toInt()}%',
          style: const TextStyle(fontSize: 8, color: AppColors.textTertiary),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      tp.paint(canvas, Offset(0, y - 5));
    }

    // Threshold line
    final thPaint = Paint()
      ..color = AppColors.danger
      ..strokeWidth = 0.5
      ..style = PaintingStyle.stroke;
    final thY = yOf(threshold);
    _drawDashed(canvas, Offset(leftPad, thY), Offset(size.width - rightPad, thY), thPaint);

    // Split real vs predicted
    final realPoints = <HumidityPoint>[];
    final predPoints = <HumidityPoint>[];
    for (final p in points) {
      if (p.isPrediction) {
        predPoints.add(p);
      } else {
        realPoints.add(p);
      }
    }

    // Real area fill
    if (realPoints.length > 1) {
      final areaPath = Path();
      for (int i = 0; i < realPoints.length; i++) {
        final gi = points.indexOf(realPoints[i]);
        final x = xOf(gi);
        final y = yOf(realPoints[i].humidity);
        if (i == 0) areaPath.moveTo(x, y);
        else areaPath.lineTo(x, y);
      }
      areaPath.lineTo(xOf(points.indexOf(realPoints.last)), size.height);
      areaPath.lineTo(xOf(points.indexOf(realPoints.first)), size.height);
      areaPath.close();
      canvas.drawPath(
        areaPath,
        Paint()
          ..shader = LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              AppColors.waterBlue.withOpacity(0.15),
              AppColors.waterBlue.withOpacity(0.01),
            ],
          ).createShader(Rect.fromLTWH(0, 0, size.width, size.height)),
      );
    }

    // Real line
    final realLinePaint = Paint()
      ..color = AppColors.waterBlue
      ..strokeWidth = 2
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    if (realPoints.length > 1) {
      final path = Path();
      for (int i = 0; i < realPoints.length; i++) {
        final gi = points.indexOf(realPoints[i]);
        final x = xOf(gi);
        final y = yOf(realPoints[i].humidity);
        if (i == 0) path.moveTo(x, y);
        else path.lineTo(x, y);
      }
      canvas.drawPath(path, realLinePaint);
    }

    // Prediction area fill
    if (predPoints.isNotEmpty && realPoints.isNotEmpty) {
      final connectX = xOf(points.indexOf(realPoints.last));
      final connectY = yOf(realPoints.last.humidity);
      final predPath = Path()..moveTo(connectX, connectY);
      for (final p in predPoints) {
        predPath.lineTo(xOf(points.indexOf(p)), yOf(p.humidity));
      }
      predPath.lineTo(xOf(points.indexOf(predPoints.last)), size.height);
      predPath.lineTo(connectX, size.height);
      predPath.close();
      canvas.drawPath(
        predPath,
        Paint()
          ..shader = LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              AppColors.purple.withOpacity(0.12),
              AppColors.purple.withOpacity(0.01),
            ],
          ).createShader(Rect.fromLTWH(0, 0, size.width, size.height)),
      );
    }

    // Prediction dashed line
    if (predPoints.isNotEmpty && realPoints.isNotEmpty) {
      final predLinePaint = Paint()
        ..color = AppColors.purple
        ..strokeWidth = 1.5
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round;
      final connectX = xOf(points.indexOf(realPoints.last));
      final connectY = yOf(realPoints.last.humidity);
      Offset prev = Offset(connectX, connectY);
      for (final p in predPoints) {
        final x = xOf(points.indexOf(p));
        final y = yOf(p.humidity);
        _drawDashed(canvas, prev, Offset(x, y), predLinePaint);
        prev = Offset(x, y);
      }
    }

    // Data dots — real
    for (int i = 0; i < realPoints.length; i++) {
      final gi = points.indexOf(realPoints[i]);
      final x = xOf(gi);
      final y = yOf(realPoints[i].humidity);
      final isLast = i == realPoints.length - 1;
      canvas.drawCircle(
        Offset(x, y),
        isLast ? 4.5 : 3,
        Paint()..color = isLast ? AppColors.waterBlue : Colors.white,
      );
      canvas.drawCircle(
        Offset(x, y),
        isLast ? 4.5 : 3,
        Paint()
          ..color = AppColors.waterBlue
          ..strokeWidth = 1.5
          ..style = PaintingStyle.stroke,
      );
    }

    // Data dots — prediction
    for (final p in predPoints) {
      final x = xOf(points.indexOf(p));
      final y = yOf(p.humidity);
      canvas.drawCircle(Offset(x, y), 3, Paint()..color = Colors.white);
      canvas.drawCircle(
        Offset(x, y),
        3,
        Paint()
          ..color = AppColors.purple
          ..strokeWidth = 1.5
          ..style = PaintingStyle.stroke,
      );
    }

    // "Hoy" separator
    if (realPoints.isNotEmpty) {
      final gi = points.indexOf(realPoints.last);
      final x = xOf(gi);
      _drawDashed(
        canvas,
        Offset(x, topPad),
        Offset(x, size.height),
        Paint()
          ..color = dividerColor.withOpacity(0.5)
          ..strokeWidth = 0.5,
      );
    }
  }

  void _drawDashed(Canvas canvas, Offset p1, Offset p2, Paint paint) {
    const dashLen = 4.0;
    const gapLen = 3.0;
    final dist = (p2 - p1).distance;
    final dir = (p2 - p1) / dist;
    double drawn = 0;
    bool drawing = true;
    while (drawn < dist) {
      final len = drawing ? dashLen : gapLen;
      final end = drawn + len > dist ? dist : drawn + len;
      if (drawing) canvas.drawLine(p1 + dir * drawn, p1 + dir * end, paint);
      drawn = end;
      drawing = !drawing;
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}

class _XLabels extends StatelessWidget {
  final List<HumidityPoint> points;
  const _XLabels({required this.points});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: points.map((p) {
        final isToday = !p.isPrediction &&
            points.where((x) => !x.isPrediction).last == p;
        return Expanded(
          child: Text(
            p.dayLabel,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 9,
              color: p.isPrediction
                  ? AppColors.purple
                  : isToday
                      ? AppColors.primaryGreen
                      : AppColors.textTertiary,
              fontWeight: isToday ? FontWeight.w900 : FontWeight.normal,
            ),
          ),
        );
      }).toList(),
    );
  }
}

class _LegendItem extends StatelessWidget {
  final Color color;
  final String label;
  final bool isDashed;

  const _LegendItem(
      {required this.color, required this.label, required this.isDashed});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        SizedBox(
          width: 14,
          child: isDashed
              ? CustomPaint(painter: _DashLinePainter(color: color))
              : Container(height: 2, color: color),
        ),
        const SizedBox(width: 5),
        Text(label, style: AppTextStyles.tiny(context)),
      ],
    );
  }
}

class _DashLinePainter extends CustomPainter {
  final Color color;
  const _DashLinePainter({required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.5;
    double x = 0;
    while (x < size.width) {
      canvas.drawLine(Offset(x, size.height / 2), Offset(x + 3, size.height / 2), paint);
      x += 5;
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter o) => false;
}

class _ToggleGroup extends StatelessWidget {
  final List<String> options;
  final String selected;
  final ValueChanged<String> onSelect;

  const _ToggleGroup(
      {required this.options, required this.selected, required this.onSelect});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Container(
      decoration: BoxDecoration(
        color: isDark ? Colors.white10 : AppColors.background,
        borderRadius: BorderRadius.circular(8),
      ),
      padding: const EdgeInsets.all(2),
      child: Row(
        children: options.map((o) {
          final isActive = o == selected;
          return GestureDetector(
            onTap: () => onSelect(o),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: isActive ? (isDark ? Colors.white24 : Colors.white) : Colors.transparent,
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                o,
                style: TextStyle(
                  fontSize: 10,
                  color: isActive ? (isDark ? Colors.white : AppColors.primaryGreen) : AppColors.textSecondary,
                  fontWeight: isActive ? FontWeight.bold : FontWeight.normal,
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }
}
