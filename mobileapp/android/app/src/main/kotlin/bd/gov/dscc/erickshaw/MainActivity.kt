package bd.gov.dscc.erickshaw

import android.content.Intent
import android.provider.Settings
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        // lib/core/nfc/tag_reader.dart: the page where the phone's NFC is switched on
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "bd.gov.dscc.erickshaw/nfc")
            .setMethodCallHandler { call, result ->
                if (call.method == "openSettings") {
                    startActivity(Intent(Settings.ACTION_NFC_SETTINGS))
                    result.success(null)
                } else {
                    result.notImplemented()
                }
            }
    }
}
