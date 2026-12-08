import 'package:flutter/services.dart';

const courtroomChannel = MethodChannel('pk.nizam/nomosphere');

/// Opens the 3D courtroom app (unity/, package pk.nizam.nomosphere). False when it is not installed
/// or the platform cannot open it, so the caller can show the text hearing instead.
Future<bool> openCourtroom() async {
  try {
    return await courtroomChannel.invokeMethod<bool>('openCourtroom') ?? false;
  } on PlatformException {
    return false;
  } on MissingPluginException {
    return false;
  }
}
