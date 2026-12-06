/// Disclaimer texts by their versioned id (docs/05 §8; nizam.generation.t4.DISCLAIMER). The server names the
/// version; the client renders its words, never the model. An unknown id still shows the plain statement, so a
/// generated surface is never without one.
///
/// nizam.disclaimer/1 is provisional wording until counsel approves the text (docs/05 §8.1, D-293).
const _texts = {
  'nizam.disclaimer/1': 'Legal information, not legal advice. Nizam-e-Qanoon is not a lawyer and does not act for '
      'you. For advice on your own matter, consult an advocate.',
};

const _fallback = 'Legal information, not legal advice. For advice on your own matter, consult an advocate.';

String disclaimerText(String id) => _texts[id] ?? _fallback;
