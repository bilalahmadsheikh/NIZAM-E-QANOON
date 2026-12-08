import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// Design-system port of the HTML prototype's styles.css
/// Brand: deep Islamic green, legal gold, warm cream paper.
class AppColors {
  // Brand
  static const green = Color(0xFF1B5E20);
  static const greenLight = Color(0xFF2E7D32);
  static const greenDeep = Color(0xFF103E15);
  static const gold = Color(0xFFFFB300);
  static const goldSoft = Color(0xFFE8A100);
  static const cream = Color(0xFFFFFBF0);
  static const prosecution = Color(0xFFB71C1C);
  static const defense = Color(0xFF1B5E20);
  static const witnessBlue = Color(0xFF1D4E7A);

  // Category hues
  static const catCriminal = Color(0xFFB71C1C);
  static const catFamily = Color(0xFF7B3FA0);
  static const catCivil = Color(0xFF1565C0);
  static const catConstitution = Color(0xFFC28A00);
  static const catLabour = Color(0xFF00796B);

  // Difficulty
  static const diffBeginner = Color(0xFF2E7D32);
  static const diffIntermediate = Color(0xFFE08600);
  static const diffAdvanced = Color(0xFFB71C1C);
}

/// Light & dark surface tokens, mirroring the CSS custom properties.
class AppScheme {
  final Color bg, bg2, surface, surface2, text, text2, text3, border;
  const AppScheme({
    required this.bg,
    required this.bg2,
    required this.surface,
    required this.surface2,
    required this.text,
    required this.text2,
    required this.text3,
    required this.border,
  });

  static const light = AppScheme(
    bg: Color(0xFFFFFBF0),
    bg2: Color(0xFFF4ECD9),
    surface: Color(0xFFFFFFFF),
    surface2: Color(0xFFFBF6EA),
    text: Color(0xFF221F17),
    text2: Color(0xFF4A453A),
    text3: Color(0xFF8A8270),
    border: Color(0xFFE7DEC9),
  );

  static const dark = AppScheme(
    bg: Color(0xFF14142A),
    bg2: Color(0xFF1A1A2E),
    surface: Color(0xFF20203C),
    surface2: Color(0xFF1A1A32),
    text: Color(0xFFF3EFE2),
    text2: Color(0xFFC9C3B0),
    text3: Color(0xFF8A8474),
    border: Color(0xFF34345A),
  );
}

/// Radii used across the app.
class AppRadii {
  static const card = 12.0;
  static const bubble = 20.0;
  static const pill = 999.0;
}

/// Typography helpers. Playfair Display for headings, Inter for body,
/// Noto Nastaliq Urdu for Urdu strings.
class AppType {
  static TextStyle serif(
          {double size = 18, FontWeight weight = FontWeight.w700, Color? color}) =>
      GoogleFonts.playfairDisplay(
          fontSize: size, fontWeight: weight, color: color, height: 1.15);

  static TextStyle sans(
          {double size = 14, FontWeight weight = FontWeight.w400, Color? color}) =>
      GoogleFonts.inter(fontSize: size, fontWeight: weight, color: color, height: 1.5);

  static TextStyle urdu({double size = 14, Color? color}) => GoogleFonts.notoNastaliqUrdu(
      fontSize: size, color: color, height: 2.0);
}

ThemeData buildTheme(Brightness brightness) {
  final s = brightness == Brightness.dark ? AppScheme.dark : AppScheme.light;
  return ThemeData(
    useMaterial3: true,
    brightness: brightness,
    scaffoldBackgroundColor: s.bg,
    colorScheme: ColorScheme.fromSeed(
      seedColor: AppColors.green,
      brightness: brightness,
      primary: AppColors.green,
      secondary: AppColors.gold,
    ),
    textTheme: GoogleFonts.interTextTheme(
      brightness == Brightness.dark ? ThemeData.dark().textTheme : ThemeData.light().textTheme,
    ),
  );
}
