import 'dart:io';
import 'package:just_audio/just_audio.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';
import 'package:permission_handler/permission_handler.dart';
import 'agent_service.dart';

/// Handles microphone recording (push-to-talk) and TTS playback.
class VoiceService {
  final AgentService agent;
  VoiceService(this.agent);

  final AudioRecorder _recorder = AudioRecorder();
  final AudioPlayer _player = AudioPlayer();
  String? _tempPath;
  bool _recording = false;

  bool get isRecording => _recording;
  bool get isPlaying => _player.playing;

  /// Request microphone permission. Returns true if granted.
  Future<bool> requestMicPermission() async {
    final status = await Permission.microphone.request();
    return status.isGranted;
  }

  /// Start recording the user's voice (push-to-talk).
  Future<void> startRecording() async {
    if (_recording) return;
    final dir = await getTemporaryDirectory();
    _tempPath = '${dir.path}/nq_recording.wav';
    await _recorder.start(
      const RecordConfig(
          encoder: AudioEncoder.wav, numChannels: 1, sampleRate: 16000),
      path: _tempPath!,
    );
    _recording = true;
  }

  /// Stop recording and transcribe the audio via the backend.
  /// Returns the transcribed text.
  Future<String> stopAndTranscribe() async {
    if (!_recording) return '';
    final path = await _recorder.stop();
    _recording = false;
    if (path == null) return '';
    final bytes = await File(path).readAsBytes();
    return agent.transcribeAudio(bytes);
  }

  /// Play a character's spoken line. [audioBytes] is WAV/MP3 data
  /// from the TTS endpoint.
  Future<void> playAudio(List<int> audioBytes) async {
    if (audioBytes.isEmpty) return;
    final dir = await getTemporaryDirectory();
    final file = File('${dir.path}/nq_tts.wav');
    await file.writeAsBytes(audioBytes);
    await _player.setFilePath(file.path);
    await _player.play();
  }

  /// Speak a line: call TTS on the backend, then play it.
  Future<void> speak(String text, String voice) async {
    final bytes = await agent.synthesize(text: text, voice: voice);
    await playAudio(bytes);
  }

  /// Stop any current playback.
  Future<void> stopPlayback() async {
    await _player.stop();
  }

  void dispose() {
    _recorder.dispose();
    _player.dispose();
  }
}
