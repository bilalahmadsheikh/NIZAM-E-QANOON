package pk.nizam.nizam_app

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "pk.nizam/nomosphere").setMethodCallHandler { call, result ->
            if (call.method != "openCourtroom") return@setMethodCallHandler result.notImplemented()
            val courtroom = packageManager.getLaunchIntentForPackage("pk.nizam.nomosphere")
            if (courtroom != null) startActivity(courtroom)
            result.success(courtroom != null)
        }
    }
}
