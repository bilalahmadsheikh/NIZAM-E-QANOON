import 'package:flutter/material.dart';
import '../design/components.dart';
import '../design/embroidery.dart';
import '../domain/heritage.dart';
import '../design/theme.dart';

/// Sign in and create an account: a PROPOSED screen (D-343). Accounts are in scope but not built (D-342) and the
/// sign-in method is still to be chosen, so this page is drawn in the app's own style and wired to nothing: every
/// button says so instead of pretending to work. Nothing typed here is stored, sent or logged.
class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});
  @override
  State<SignInScreen> createState() => _SignInState();
}

class _SignInState extends State<SignInScreen> {
  bool _create = false, _hidden = true;

  void _proposed() => ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
      content: Text('Accounts are proposed and not built yet; the sign-in method is still to be chosen.')));

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Account', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700))),
      body: SafeArea(
        child: ReadingWidth(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 40),
            children: [
              // the pine field with brass (docs/12): the one immersive surface on the page
              ClipRRect(
                borderRadius: BorderRadius.circular(20),
                child: Container(
                  color: Stamp.pine,
                  padding: const EdgeInsets.fromLTRB(24, 24, 24, 24),
                  child: Stack(clipBehavior: Clip.none, children: [
                    const Positioned(top: -30, right: -46, child: EmbroideredPatch(Motif.ajrak, size: 120, angle: .16)),
                    Padding(
                      padding: const EdgeInsets.only(right: 64),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        const Text('PROPOSED',
                            style: TextStyle(
                                color: Stamp.brass, fontSize: 11, letterSpacing: 1.8, fontWeight: FontWeight.w700)),
                        const SizedBox(height: 10),
                        Text(_create ? 'Create your account' : 'Sign in to Nizam-e-Qanoon',
                            style: text.headlineMedium?.copyWith(color: Stamp.paper, fontSize: 26)),
                        const SizedBox(height: 8),
                        const Text('Keep your documents, saved laws and questions on every device.',
                            style: TextStyle(color: Color(0xFFD9E3DF), fontSize: 15, height: 1.45)),
                      ]),
                    ),
                  ]),
                ),
              ),
              const SizedBox(height: 24),
              SegmentedButton<bool>(
                segments: const [
                  ButtonSegment(value: false, label: Text('Sign in')),
                  ButtonSegment(value: true, label: Text('Create account')),
                ],
                selected: {_create},
                showSelectedIcon: false,
                onSelectionChanged: (s) => setState(() => _create = s.first),
              ),
              const SizedBox(height: 20),
              if (_create) ...[
                const TextField(
                  textCapitalization: TextCapitalization.words,
                  decoration: InputDecoration(labelText: 'Full name', prefixIcon: Icon(Icons.person_outline)),
                ),
                const SizedBox(height: 16),
              ],
              const TextField(
                keyboardType: TextInputType.emailAddress,
                autocorrect: false,
                decoration: InputDecoration(labelText: 'Email or phone number', prefixIcon: Icon(Icons.alternate_email)),
              ),
              const SizedBox(height: 16),
              TextField(
                obscureText: _hidden,
                autocorrect: false,
                enableSuggestions: false,
                decoration: InputDecoration(
                  labelText: 'Password',
                  prefixIcon: const Icon(Icons.lock_outline),
                  suffixIcon: IconButton(
                    tooltip: _hidden ? 'Show password' : 'Hide password',
                    icon: Icon(_hidden ? Icons.visibility_outlined : Icons.visibility_off_outlined),
                    onPressed: () => setState(() => _hidden = !_hidden),
                  ),
                ),
              ),
              if (!_create)
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton(onPressed: _proposed, child: const Text('Forgot password?')),
                )
              else
                const SizedBox(height: 16),
              FilledButton(onPressed: _proposed, child: Text(_create ? 'Create account' : 'Sign in')),
              const SizedBox(height: 20),
              Row(children: [
                Expanded(child: Divider(color: scheme.outline)),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  child: Text('or', style: TextStyle(color: scheme.onSurface.withValues(alpha: .6))),
                ),
                Expanded(child: Divider(color: scheme.outline)),
              ]),
              const SizedBox(height: 20),
              OutlinedButton.icon(
                onPressed: _proposed,
                icon: const Icon(Icons.account_circle_outlined),
                label: const Text('Continue with Google'),
              ),
              const SizedBox(height: 28),
              const StitchRule(),
              const SizedBox(height: 16),
              Text(
                'Your questions and documents belong to your account and are never shown to anyone else. '
                'Reading laws and judgments does not need an account.',
                style: TextStyle(color: scheme.onSurface.withValues(alpha: .7), fontSize: 13, height: 1.5),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
