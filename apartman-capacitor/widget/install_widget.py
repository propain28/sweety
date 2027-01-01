#!/usr/bin/env python3
"""
Az Apartman Foglalások natív kiegészítéseinek (kezdőképernyős widget, Google Drive
bejelentkezés, rögzített aláírás) beillesztése a Capacitor által generált Android-projektbe. A GitHub fordítás futtatja a `npx cap add android`
után. Többször is lefuttatható, nem duplikál semmit.

Használat (az apartman-capacitor mappából):   python3 widget/install_widget.py
"""
import glob
import os
import re
import shutil
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
MAIN = os.path.join(ROOT, "android", "app", "src", "main")

mains = glob.glob(os.path.join(MAIN, "java", "**", "MainActivity.java"), recursive=True)
if not mains:
    sys.exit("HIBA: nem találom a MainActivity.java fájlt. Előbb futtasd: npx cap add android")
main_java = mains[0]
pkg = re.search(r"^package\s+([\w.]+);", open(main_java, encoding="utf-8").read(), re.M).group(1)
java_dir = os.path.dirname(main_java)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("írva:", os.path.relpath(path, ROOT))


# ---------------------------------------------------------------- Java: logika
LOGIC = """package PKG;

/** A widget szabályai, Android nélkül, hogy külön is tesztelhető legyen. */
final class WidgetLogic {

    static final class Row {
        String name;
        boolean red;
        String text;
        String code;
    }

    /**
     * Piros: aznap érkezik valaki, vagy bent van egy vendég, aki aznap nem távozik.
     * Zöld: minden más. A dátumok "yyyy-MM-dd" alakúak, szövegként összehasonlíthatók.
     */
    static Row[] compute(String today, String[] names, String[] codes, int[] apt, String[] in, String[] out, int[] ppl) {
        Row[] rows = new Row[4];
        for (int a = 0; a < 4; a++) {
            int depN = 0, depP = 0, arrN = 0, arrP = 0;
            boolean stay = false;
            for (int k = 0; k < apt.length; k++) {
                if (apt[k] != a) continue;
                if (out[k].equals(today)) { depN++; depP += ppl[k]; }
                if (in[k].equals(today)) { arrN++; arrP += ppl[k]; }
                if (in[k].compareTo(today) < 0 && out[k].compareTo(today) > 0) stay = true;
            }
            Row r = new Row();
            r.name = (names != null && a < names.length && names[a] != null && !names[a].isEmpty())
                    ? names[a] : "Apartman " + (a + 1);
            r.red = arrN > 0 || stay;
            r.code = (codes != null && a < codes.length && codes[a] != null) ? codes[a] : "";
            String d = depN > 0 ? (depP > 0 ? depP + " f\\u0151 t\\u00e1vozik" : "t\\u00e1vozik") : "";
            String e = arrN > 0 ? (arrP > 0 ? arrP + " f\\u0151 \\u00e9rkezik" : "\\u00e9rkezik") : "";
            if (d.isEmpty() && e.isEmpty()) r.text = "\\u2013";
            else if (d.isEmpty()) r.text = e;
            else if (e.isEmpty()) r.text = d;
            else r.text = d + " \\u00b7 " + e;
            rows[a] = r;
        }
        return rows;
    }
}
"""

# ------------------------------------------------------------- Java: widget
PROVIDER = """package PKG;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Mai nap, apartmanonként: ki távozik, ki érkezik. Az adatot az app írja a Capacitor Preferences-be. */
public class ApartmanWidget extends AppWidgetProvider {

    private static final int[] ROW = {R.id.aw_r1, R.id.aw_r2, R.id.aw_r3, R.id.aw_r4};
    private static final int[] NAME = {R.id.aw_n1, R.id.aw_n2, R.id.aw_n3, R.id.aw_n4};
    private static final int[] INFO = {R.id.aw_i1, R.id.aw_i2, R.id.aw_i3, R.id.aw_i4};
    private static final int[] CODE = {R.id.aw_c1, R.id.aw_c2, R.id.aw_c3, R.id.aw_c4};

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        RemoteViews views = build(context);
        for (int id : ids) {
            manager.updateAppWidget(id, views);
        }
    }

    static RemoteViews build(Context context) {
        RemoteViews v = new RemoteViews(context.getPackageName(), R.layout.aw_widget);
        String today = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());

        WidgetLogic.Row[] rows = null;
        try {
            SharedPreferences sp = context.getSharedPreferences("CapacitorStorage", Context.MODE_PRIVATE);
            String raw = sp.getString("apartmanWidget", null);
            if (raw != null) {
                JSONObject o = new JSONObject(raw);
                JSONArray n = o.optJSONArray("names");
                String[] names = new String[4];
                for (int i = 0; i < 4; i++) {
                    names[i] = n != null ? n.optString(i, "") : "";
                }
                JSONArray c = o.optJSONArray("codes");
                String[] codes = new String[4];
                for (int i = 0; i < 4; i++) {
                    codes[i] = c != null ? c.optString(i, "") : "";
                }
                JSONArray b = o.optJSONArray("b");
                int len = b == null ? 0 : b.length();
                int[] apt = new int[len];
                String[] in = new String[len];
                String[] out = new String[len];
                int[] ppl = new int[len];
                for (int k = 0; k < len; k++) {
                    JSONObject x = b.getJSONObject(k);
                    apt[k] = x.optInt("a", -1);
                    in[k] = x.optString("i", "");
                    out[k] = x.optString("o", "");
                    ppl[k] = x.optInt("p", 0);
                }
                rows = WidgetLogic.compute(today, names, codes, apt, in, out, ppl);
            }
        } catch (Exception ignored) {
            rows = null;
        }

        for (int a = 0; a < 4; a++) {
            boolean red = rows != null && rows[a].red;
            String name = rows != null ? rows[a].name : "Apartman " + (a + 1);
            String text = rows != null ? rows[a].text : (a == 0 ? "Nyisd meg az appot" : "\\u2013");
            v.setTextViewText(NAME[a], name);
            v.setTextViewText(INFO[a], text);
            String code = rows != null ? rows[a].code : "";
            v.setTextViewText(CODE[a], code);
            v.setViewVisibility(CODE[a], code.isEmpty() ? View.GONE : View.VISIBLE);
            v.setInt(ROW[a], "setBackgroundResource", red ? R.drawable.aw_bg_red : R.drawable.aw_bg_green);
        }

        Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (launch != null) {
            int flags = PendingIntent.FLAG_UPDATE_CURRENT;
            if (Build.VERSION.SDK_INT >= 23) {
                flags |= PendingIntent.FLAG_IMMUTABLE;
            }
            v.setOnClickPendingIntent(R.id.aw_root, PendingIntent.getActivity(context, 0, launch, flags));
        }
        return v;
    }
}
"""

# --------------------------------------------------------------- erőforrások
def layout():
    rows = ""
    for i in range(1, 5):
        rows += f"""
    <LinearLayout
        android:id="@+id/aw_r{i}"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:layout_margin="2dp"
        android:paddingLeft="10dp"
        android:paddingRight="10dp"
        android:gravity="center_vertical"
        android:orientation="horizontal"
        android:background="@drawable/aw_bg_green">

        <LinearLayout
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:orientation="vertical">

            <TextView
                android:id="@+id/aw_n{i}"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:maxLines="1"
                android:includeFontPadding="false"
                android:textColor="#FFFFFF"
                android:textSize="14sp"
                android:textStyle="bold" />

            <TextView
                android:id="@+id/aw_c{i}"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="2dp"
                android:paddingLeft="6dp"
                android:paddingRight="6dp"
                android:includeFontPadding="false"
                android:background="@drawable/aw_bg_code"
                android:textColor="#231A00"
                android:textSize="14sp"
                android:textStyle="bold"
                android:letterSpacing="0.12"
                android:visibility="gone" />
        </LinearLayout>

        <TextView
            android:id="@+id/aw_i{i}"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:paddingLeft="8dp"
            android:gravity="end"
            android:maxLines="2"
            android:textColor="#FFFFFF"
            android:textSize="13sp" />
    </LinearLayout>
"""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/aw_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="4dp">
{rows}</LinearLayout>
"""


def shape(color, radius="14dp"):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="{color}" />
    <corners android:radius="{radius}" />
</shape>
"""


INFO_XML = """<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="250dp"
    android:minHeight="200dp"
    android:updatePeriodMillis="1800000"
    android:initialLayout="@layout/aw_widget"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen"
    android:description="@string/aw_desc" />
"""

STRINGS = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="aw_label">Apartmanok ma</string>
    <string name="aw_desc">Mai érkezések és távozások apartmanonként. Piros: érkezik vagy bent van vendég.</string>
</resources>
"""

RECEIVER = """
        <receiver
            android:name="PKG.ApartmanWidget"
            android:exported="false"
            android:label="@string/aw_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/aw_widget_info" />
        </receiver>
"""

write(os.path.join(java_dir, "WidgetLogic.java"), LOGIC.replace("PKG", pkg))
write(os.path.join(java_dir, "ApartmanWidget.java"), PROVIDER.replace("PKG", pkg))
write(os.path.join(MAIN, "res", "layout", "aw_widget.xml"), layout())
write(os.path.join(MAIN, "res", "drawable", "aw_bg_red.xml"), shape("#B3261E"))
write(os.path.join(MAIN, "res", "drawable", "aw_bg_green.xml"), shape("#1B6B43"))
write(os.path.join(MAIN, "res", "drawable", "aw_bg_code.xml"), shape("#FFD54A", "6dp"))
write(os.path.join(MAIN, "res", "xml", "aw_widget_info.xml"), INFO_XML)
write(os.path.join(MAIN, "res", "values", "aw_strings.xml"), STRINGS)


# ------------------------------------------- Google Drive engedély (helyi bővítmény)
DRIVE = """package PKG;

import android.app.Activity;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.IntentSenderRequest;
import androidx.activity.result.contract.ActivityResultContracts;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.android.gms.auth.api.identity.AuthorizationRequest;
import com.google.android.gms.auth.api.identity.AuthorizationResult;
import com.google.android.gms.auth.api.identity.ClearTokenRequest;
import com.google.android.gms.auth.api.identity.Identity;
import com.google.android.gms.common.api.Scope;

import java.util.Collections;

/** Hozzáférési jegyet kér az app saját, rejtett Drive mappájához. */
@CapacitorPlugin(name = "DriveAuth")
public class DriveAuthPlugin extends Plugin {

    private static final String SCOPE = "https://www.googleapis.com/auth/drive.appdata";

    private ActivityResultLauncher<IntentSenderRequest> launcher;
    private PluginCall waiting;

    @Override
    public void load() {
        launcher = getActivity().getActivityResultRegistry().register(
                "sweety-drive-auth",
                new ActivityResultContracts.StartIntentSenderForResult(),
                result -> {
                    PluginCall call = waiting;
                    waiting = null;
                    if (call == null) {
                        return;
                    }
                    if (result.getResultCode() != Activity.RESULT_OK || result.getData() == null) {
                        call.reject("A bejelentkezés megszakadt (kód: " + result.getResultCode() + ")");
                        return;
                    }
                    try {
                        deliver(call, Identity.getAuthorizationClient(getActivity())
                                .getAuthorizationResultFromIntent(result.getData()));
                    } catch (Exception e) {
                        call.reject("A bejelentkezés nem sikerült: " + e.getMessage());
                    }
                });
    }

    private void deliver(PluginCall call, AuthorizationResult r) {
        JSObject o = new JSObject();
        o.put("token", r.getAccessToken());
        call.resolve(o);
    }

    @PluginMethod
    public void authorize(PluginCall call) {
        final boolean interactive = Boolean.TRUE.equals(call.getBoolean("interactive", false));
        AuthorizationRequest request = AuthorizationRequest.builder()
                .setRequestedScopes(Collections.singletonList(new Scope(SCOPE)))
                .build();
        Identity.getAuthorizationClient(getActivity())
                .authorize(request)
                .addOnSuccessListener(r -> {
                    if (!r.hasResolution()) {
                        deliver(call, r);
                        return;
                    }
                    if (!interactive) {
                        JSObject o = new JSObject();
                        o.put("needsSignIn", true);
                        call.resolve(o);
                        return;
                    }
                    waiting = call;
                    launcher.launch(new IntentSenderRequest.Builder(r.getPendingIntent().getIntentSender()).build());
                })
                .addOnFailureListener(e -> call.reject("A bejelentkezés nem sikerült: " + e.getMessage()));
    }

    @PluginMethod
    public void clearToken(PluginCall call) {
        String token = call.getString("token", "");
        Identity.getAuthorizationClient(getActivity())
                .clearToken(ClearTokenRequest.builder().setToken(token).build())
                .addOnSuccessListener(x -> call.resolve())
                .addOnFailureListener(e -> call.reject(e.getMessage()));
    }
}
"""

write(os.path.join(java_dir, "DriveAuthPlugin.java"), DRIVE.replace("PKG", pkg))

activity = open(main_java, encoding="utf-8").read()
if "DriveAuthPlugin" not in activity:
    registered = (
        "public class MainActivity extends BridgeActivity {\n"
        "    @Override\n"
        "    public void onCreate(android.os.Bundle savedInstanceState) {\n"
        "        registerPlugin(DriveAuthPlugin.class);\n"
        "        super.onCreate(savedInstanceState);\n"
        "    }\n"
        "}"
    )
    activity, n = re.subn(r"public class MainActivity extends BridgeActivity\s*\{\s*\}", lambda m: registered, activity)
    if n != 1:
        sys.exit("HIBA: a MainActivity.java nem a várt alakú, a Drive bővítményt nem tudtam bejegyezni")
    write(main_java, activity)

# ------------------------------------------- aláírás és Google könyvtár
APP = os.path.join(ROOT, "android", "app")
keystore = os.path.join(ROOT, "apartman.keystore")
if not os.path.isfile(keystore) or os.path.getsize(keystore) < 500:
    sys.exit("HIBA: hiányzik az aláírókulcs (apartman.keystore). Ellenőrizd a KEYSTORE_BASE64 titkot a GitHubon.")
shutil.copyfile(keystore, os.path.join(APP, "apartman.keystore"))

gradle_path = os.path.join(APP, "build.gradle")
gradle = open(gradle_path, encoding="utf-8").read()
if "// sweety" not in gradle:
    gradle += (
        "\n// sweety: rögzített aláírás és Google bejelentkezés\n"
        "android {\n"
        "    signingConfigs {\n"
        "        debug {\n"
        "            storeFile file('apartman.keystore')\n"
        "            storePassword 'android'\n"
        "            keyAlias 'androiddebugkey'\n"
        "            keyPassword 'android'\n"
        "        }\n"
        "    }\n"
        "}\n"
        "dependencies {\n"
        "    implementation 'com.google.android.gms:play-services-auth:21.4.0'\n"
        "}\n"
    )
    write(gradle_path, gradle)

manifest_path = os.path.join(MAIN, "AndroidManifest.xml")
manifest = open(manifest_path, encoding="utf-8").read()
changed = False
if "ApartmanWidget" in manifest:
    print("manifest: a widget már be van jegyezve")
else:
    if "</application>" not in manifest:
        sys.exit("HIBA: az AndroidManifest.xml-ben nincs </application>")
    manifest = manifest.replace("</application>", RECEIVER.replace("PKG", pkg) + "    </application>", 1)
    changed = True

# A Számlázás gomb megnyithassa a NAV Online Számlázó appot (Android 11+ csak így látja a másik appot).
QUERIES = '    <queries>\n        <package android:name="hu.gov.nav.szamlazo" />\n    </queries>\n'
if "hu.gov.nav.szamlazo" in manifest:
    print("manifest: a NAV app láthatósága már be van jegyezve")
else:
    m = re.search(r"^[ \t]*<application", manifest, re.M)
    if not m:
        sys.exit("HIBA: az AndroidManifest.xml-ben nincs <application")
    manifest = manifest[:m.start()] + QUERIES + manifest[m.start():]
    changed = True

if changed:
    write(manifest_path, manifest)
print("Widget, Drive bejelentkezés és aláírás beillesztve, csomag:", pkg)
