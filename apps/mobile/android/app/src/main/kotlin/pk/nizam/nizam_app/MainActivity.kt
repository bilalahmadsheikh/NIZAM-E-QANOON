package pk.nizam.nizam_app

import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.provider.CalendarContract
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "pk.nizam/nomosphere").setMethodCallHandler { call, result ->
            when (call.method) {
                // D-421: whether the courtroom app is installed, and its version code, so the app offers an update
                "courtroomInstalled" -> result.success(installed())
                // opens it with the courtroom service's address, so the phone has one setting, not two
                "openCourtroom" -> {
                    val courtroom = packageManager.getLaunchIntentForPackage(COURTROOM)
                    if (courtroom != null) {
                        call.argument<String>("backendUrl")?.let { courtroom.putExtra("nq_backend_url", it) }
                        startActivity(courtroom)
                    }
                    result.success(courtroom != null)
                }
                else -> result.notImplemented()
            }
        }
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "pk.nizam/calendar").setMethodCallHandler { call, result ->
            if (call.method == "addDay") result.success(addDay(call)) else result.notImplemented()
        }
    }

    /** D-480: the phone's own calendar, opened with a day filled in. The reader saves it there; no permission is needed. */
    private fun addDay(call: MethodCall): Boolean = try {
        startActivity(
            Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI)
                .putExtra(CalendarContract.Events.TITLE, call.argument<String>("title"))
                .putExtra(CalendarContract.Events.EVENT_LOCATION, call.argument<String>("where"))
                .putExtra(CalendarContract.Events.DESCRIPTION, call.argument<String>("note"))
                .putExtra(CalendarContract.EXTRA_EVENT_ALL_DAY, true)
                .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, call.argument<Number>("begins")!!.toLong())
                .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, call.argument<Number>("ends")!!.toLong())
        )
        true
    } catch (e: ActivityNotFoundException) {
        false
    }

    private fun installed(): Map<String, Any?> = try {
        val info = if (Build.VERSION.SDK_INT >= 33) {
            packageManager.getPackageInfo(COURTROOM, PackageManager.PackageInfoFlags.of(0))
        } else {
            @Suppress("DEPRECATION") packageManager.getPackageInfo(COURTROOM, 0)
        }
        val code = if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else @Suppress("DEPRECATION") info.versionCode.toLong()
        mapOf("installed" to true, "versionCode" to code, "version" to info.versionName)
    } catch (e: PackageManager.NameNotFoundException) {
        mapOf("installed" to false)
    }

    companion object {
        const val COURTROOM = "pk.nizam.nomosphere"
    }
}
