import 'package:flutter/material.dart';

class CourtColors {
  static const green = Color(0xff164b35);
  static const greenLight = Color(0xff24704f);
  static const gold = Color(0xffd9a928);
  static const cream = Color(0xfffffbef);
  static const ink = Color(0xff26231d);
  static const red = Color(0xff8b1e24);
}

ThemeData courtroomTheme() => ThemeData(
  useMaterial3: true,
  scaffoldBackgroundColor: const Color(0xfff4efe3),
  colorScheme: ColorScheme.fromSeed(
    seedColor: CourtColors.green,
    primary: CourtColors.green,
  ),
  appBarTheme: const AppBarTheme(
    backgroundColor: CourtColors.green,
    foregroundColor: Colors.white,
  ),
  cardTheme: const CardThemeData(
    color: Colors.white,
    margin: EdgeInsets.symmetric(vertical: 6),
  ),
  inputDecorationTheme: const InputDecorationTheme(
    border: OutlineInputBorder(),
  ),
  textTheme: const TextTheme(
    headlineMedium: TextStyle(
      fontFamily: 'serif',
      fontWeight: FontWeight.w700,
      color: CourtColors.ink,
    ),
    titleLarge: TextStyle(fontFamily: 'serif', fontWeight: FontWeight.w700),
  ),
);
