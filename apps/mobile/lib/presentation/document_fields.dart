/// One form control per field type of a document template.
library;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../domain/documents_models.dart';
import '../domain/documents_validators.dart';

/// Turns typed digits into 12345-1234567-1, adding the dashes.
class CnicFormatter extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(TextEditingValue oldValue, TextEditingValue newValue) {
    var digits = newValue.text.replaceAll(RegExp(r'\D'), '');
    if (digits.length > 13) digits = digits.substring(0, 13);
    final out = StringBuffer();
    for (var i = 0; i < digits.length; i++) {
      if (i == 5 || i == 12) out.write('-');
      out.write(digits[i]);
    }
    final text = out.toString();
    // Keep the cursor after the same number of digits.
    final cursor = newValue.selection.end.clamp(0, newValue.text.length);
    var before = newValue.text.substring(0, cursor).replaceAll(RegExp(r'\D'), '').length;
    var offset = 0;
    while (offset < text.length && before > 0) {
      if (text[offset] != '-') before--;
      offset++;
    }
    return TextEditingValue(text: text, selection: TextSelection.collapsed(offset: offset));
  }
}

/// A field's name above its box, whole however long it is (a name inside the box was cut on a phone, D-468); a screen reader
/// hears it with the box.
class _Named extends StatelessWidget {
  final FieldSpec field;
  final Widget child;
  const _Named({required this.field, required this.child});
  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ExcludeSemantics(
            child: Text.rich(TextSpan(children: [
              TextSpan(text: field.label, style: const TextStyle(fontWeight: FontWeight.w700)),
              TextSpan(
                  text: field.required ? ' *' : '  optional',
                  style: TextStyle(fontSize: field.required ? null : 13, color: Theme.of(context).colorScheme.secondary)),
            ])),
          ),
          const SizedBox(height: 6),
          Semantics(label: field.required ? '${field.label}, needed' : '${field.label}, optional', child: child),
        ],
      );
}

class DocumentFieldInput extends StatelessWidget {
  const DocumentFieldInput({
    super.key,
    required this.field,
    required this.controller,
    this.serverError,
    this.onChanged,
  });

  final FieldSpec field;

  /// Holds the typed text. For dates it holds YYYY-MM-DD while the box shows DD-MM-YYYY.
  final TextEditingController controller;
  final String? serverError;
  final VoidCallback? onChanged;

  InputDecoration _decoration({String? hint, Widget? suffix}) => InputDecoration(
        isDense: true,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        helperText: field.help,
        helperMaxLines: 3,
        errorMaxLines: 3,
        errorText: serverError,
        hintText: hint,
        suffixIcon: suffix,
      );

  @override
  Widget build(BuildContext context) {
    if (field.type == FieldType.date) {
      return _Named(
          field: field,
          child: _DateInput(field: field, controller: controller, decoration: _decoration, onChanged: onChanged));
    }
    final multiline = field.type == FieldType.multiline;
    return _Named(field: field, child: TextFormField(
      controller: controller,
      decoration: _decoration(
        hint: switch (field.type) {
          FieldType.cnic => '12345-1234567-1',
          FieldType.phone => '03001234567',
          _ => null,
        },
      ),
      keyboardType: switch (field.type) {
        FieldType.cnic || FieldType.number => TextInputType.number,
        FieldType.phone => TextInputType.phone,
        FieldType.multiline => TextInputType.multiline,
        _ => TextInputType.text,
      },
      inputFormatters: [
        if (field.type == FieldType.cnic) CnicFormatter(),
        if (field.type == FieldType.phone) FilteringTextInputFormatter.allow(RegExp(r'[0-9+]')),
        if (field.type == FieldType.number) FilteringTextInputFormatter.allow(RegExp(r'[0-9.]')),
      ],
      minLines: multiline ? 2 : 1,
      maxLines: multiline ? 5 : 1,
      textInputAction: multiline ? TextInputAction.newline : TextInputAction.next,
      textCapitalization: field.type == FieldType.text ? TextCapitalization.sentences : TextCapitalization.none,
      // The keyboard must not learn or suggest names, CNIC numbers or addresses.
      autocorrect: false,
      enableSuggestions: false,
      enableIMEPersonalizedLearning: false,
      autovalidateMode: AutovalidateMode.onUserInteraction,
      validator: (value) => validateField(field, value),
      onChanged: (_) => onChanged?.call(),
    ));
  }
}

class _DateInput extends StatefulWidget {
  const _DateInput({required this.field, required this.controller, required this.decoration, this.onChanged});

  final FieldSpec field;
  final TextEditingController controller;
  final InputDecoration Function({String? hint, Widget? suffix}) decoration;
  final VoidCallback? onChanged;

  @override
  State<_DateInput> createState() => _DateInputState();
}

class _DateInputState extends State<_DateInput> {
  late final TextEditingController _shown = TextEditingController(text: _display());

  String _display() {
    final date = isoDate(widget.controller.text);
    return date == null ? '' : formatDisplay(date);
  }

  @override
  void dispose() {
    _shown.dispose();
    super.dispose();
  }

  void _set(String iso, FormFieldState<String> state) {
    widget.controller.text = iso;
    setState(() => _shown.text = _display());
    state.didChange(iso);
    widget.onChanged?.call();
  }

  Future<void> _pick(FormFieldState<String> state) async {
    final chosen = await showDatePicker(
      context: context,
      initialDate: isoDate(widget.controller.text) ?? DateTime.now(),
      firstDate: DateTime(1900),
      lastDate: DateTime(2100),
      helpText: widget.field.label,
    );
    if (chosen != null && mounted) _set(formatIso(chosen), state);
  }

  @override
  Widget build(BuildContext context) => FormField<String>(
        initialValue: widget.controller.text,
        autovalidateMode: AutovalidateMode.onUserInteraction,
        validator: (_) => validateField(widget.field, widget.controller.text),
        builder: (state) => TextField(
          controller: _shown,
          readOnly: true,
          onTap: () => _pick(state),
          decoration: widget
              .decoration(
                hint: 'DD-MM-YYYY',
                suffix: _shown.text.isEmpty
                    ? const Icon(Icons.calendar_today)
                    : IconButton(tooltip: 'Clear date', icon: const Icon(Icons.clear), onPressed: () => _set('', state)),
              )
              .copyWith(errorText: state.errorText ?? widget.decoration().errorText),
        ),
      );
}
