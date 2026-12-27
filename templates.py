# Android Project templates for Web-to-Android App Converter (Java & Direct Compiler Edition)

MANIFEST_TEMPLATE = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package_name}">

    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="35" />

    <!-- Permissions requested by user -->
{permissions}

    <application
        android:allowBackup="true"
        android:icon="@drawable/ic_launcher"
        android:label="{app_name}"
        android:supportsRtl="true"
        android:theme="@android:style/Theme.DeviceDefault.NoActionBar">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:screenOrientation="{orientation}"
            android:configChanges="orientation|screenSize|keyboardHidden">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>

</manifest>
"""

MAIN_ACTIVITY_JAVA_TEMPLATE = """package {package_name};

import android.app.Activity;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.webkit.ConsoleMessage;
import android.webkit.MimeTypeMap;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import android.content.pm.PackageManager;
import android.os.Build;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.Collections;
import java.util.ArrayList;

public class MainActivity extends Activity {{

    private static final String APP_ASSET_HOST = "appassets.androidplatform.net";
    private WebView webView;
    private final int permissionRequestCode = 1001;
    private PermissionRequest pendingPermissionRequest = null;

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);

        webView = new WebView(this);
        webView.clearCache(true);
        setContentView(webView);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        
        webView.setLayerType(WebView.LAYER_TYPE_HARDWARE, null);

        webView.setWebViewClient(new WebViewClient() {{
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {{
                return openPackagedAsset(request.getUrl());
            }}

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {{
                return false;
            }
        }});

        webView.setWebChromeClient(new WebChromeClient() {{
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {{
                Log.d("WebViewConsole", message.message() + " (" + message.sourceId() + ":" + message.lineNumber() + ")");
                return true;
            }}

            @Override
            public void onPermissionRequest(PermissionRequest request) {{
                if (request == null) return;
                
                String[] resources = request.getResources();
                ArrayList<String> permissionsToRequest = new ArrayList<>();

                for (String res : resources) {{
                    if (res.equals(PermissionRequest.RESOURCE_VIDEO_CAPTURE)) {{
                        permissionsToRequest.add("android.permission.CAMERA");
                    }} else if (res.equals(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) {{
                        permissionsToRequest.add("android.permission.RECORD_AUDIO");
                    }}
                }}

                if (permissionsToRequest.isEmpty()) {{
                    request.grant(resources);
                    return;
                }}

                pendingPermissionRequest = request;
                
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {{
                    ArrayList<String> ungranted = new ArrayList<>();
                    for (String perm : permissionsToRequest) {{
                        if (checkSelfPermission(perm) != PackageManager.PERMISSION_GRANTED) {{
                            ungranted.add(perm);
                        }}
                    }}

                    if (ungranted.isEmpty()) {{
                        request.grant(resources);
                    }} else {{
                        requestPermissions(ungranted.toArray(new String[0]), permissionRequestCode);
                    }}
                }} else {{
                    request.grant(resources);
                }}
            }
        }});

        // Serve packaged files through an HTTPS origin. Browsers block ES modules loaded
        // directly from file:// URLs because they do not have a usable CORS origin.
        webView.loadUrl("https://" + APP_ASSET_HOST + "/index.html");
    }}

    private WebResourceResponse openPackagedAsset(Uri uri) {{
        if (!"https".equalsIgnoreCase(uri.getScheme()) || !APP_ASSET_HOST.equalsIgnoreCase(uri.getHost())) {{
            return null;
        }}

        String path = uri.getPath();
        if (path == null || path.length() == 0 || "/".equals(path)) {{
            path = "/index.html";
        }}
        if (path.startsWith("/")) {{
            path = path.substring(1);
        }}
        if (path.contains("..") || path.indexOf('\\\\') >= 0) {{
            return missingAssetResponse();
        }}

        try {{
            return new WebResourceResponse(getMimeType(path), "UTF-8", getAssets().open(path));
        }} catch (IOException e) {{
            Log.e("WebViewAssets", "Unable to open packaged asset: " + path, e);
            return missingAssetResponse();
        }}
    }}

    private String getMimeType(String path) {{
        String extension = MimeTypeMap.getFileExtensionFromUrl(path).toLowerCase();
        if ("js".equals(extension) || "mjs".equals(extension)) return "application/javascript";
        if ("json".equals(extension) || "map".equals(extension)) return "application/json";
        if ("wasm".equals(extension)) return "application/wasm";
        if ("svg".equals(extension)) return "image/svg+xml";

        String mimeType = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension);
        return mimeType != null ? mimeType : "application/octet-stream";
    }}

    private WebResourceResponse missingAssetResponse() {{
        return new WebResourceResponse(
                "text/plain",
                "UTF-8",
                404,
                "Not Found",
                Collections.<String, String>emptyMap(),
                new ByteArrayInputStream(new byte[0])
        );
    }}

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {{
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == permissionRequestCode) {{
            PermissionRequest req = pendingPermissionRequest;
            if (req == null) return;
            pendingPermissionRequest = null;

            boolean allGranted = true;
            for (int res : grantResults) {{
                if (res != PackageManager.PERMISSION_GRANTED) {{
                    allGranted = false;
                    break;
                }}
            }}

            if (allGranted) {{
                req.grant(req.getResources());
            }} else {{
                req.deny();
                Toast.makeText(this, "Permissions denied for web content.", Toast.LENGTH_SHORT).show();
            }}
        }}
    }}

    @Override
    public void onBackPressed() {{
        if (webView.canGoBack()) {{
            webView.goBack();
        }} else {{
            super.onBackPressed();
        }}
    }}
}}
"""

BUILD_GRADLE_ROOT_TEMPLATE = """// Top-level build file where you can add configuration options common to all sub-projects/modules.
buildscript {
    repositories {
        google()
        mavenCentral()
    }
    dependencies {
        classpath 'com.android.tools.build:gradle:8.0.2'
    }
}

allprojects {
    repositories {
        google()
        mavenCentral()
    }
}

task clean(type: Delete) {
    delete rootProject.buildDir
}
"""

BUILD_GRADLE_APP_TEMPLATE = """plugins {
    id 'com.android.application'
}

android {
    namespace '{package_name}'
    compileSdk 35

    defaultConfig {
        applicationId "{package_name}"
        minSdk 21
        targetSdk 35
        versionCode {version_code}
        versionName "{version_name}"
    }

    buildTypes {
        release {
            minifyEnabled false
            proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
        }
    }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}
"""

SETTINGS_GRADLE_TEMPLATE = """rootProject.name = "{app_name_clean}"
include ':app'
"""

GRADLE_WRAPPER_PROPERTIES_TEMPLATE = """distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\\://services.gradle.org/distributions/gradle-8.0-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
"""

STRINGS_XML_TEMPLATE = """<resources>
    <string name="app_name">{app_name}</string>
</resources>
"""

GRADLE_PROPERTIES_TEMPLATE = """org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
android.enableJetifier=true
android.builder.sdkDownload=true
"""

README_TEMPLATE = """# Converted Android Application - {app_name}

This native Android application wraps your web application inside an Android `WebView`. Packaged web assets are served through a local HTTPS origin so ES modules and browser APIs that require a secure context work correctly.

## Project Structure
- `app/src/main/assets/` - Contains your original web assets (HTML, CSS, JS, etc.).
- `app/src/main/java/{package_slashes}/MainActivity.java` - Native Java loader configuring the WebView, packaged asset bridge, and permissions.
- `app/src/main/AndroidManifest.xml` - Injects permissions, orientation, and icon settings.
- `app/src/main/res/` - Values, strings, and app vector launcher icon.
- `build.gradle` & `app/build.gradle` - Build targets (compileSdk 35, minSdk 21) and dependencies.

## How to Build & Run

### Method 1: Android Studio (Recommended)
1. Launch **Android Studio**.
2. Go to **File > Open** and select the parent folder of this README file.
3. Gradle will sync automatically and download the Android SDK dependencies.
4. Run on a connected Android phone or emulator!

### Method 2: System Command Line (Requires local SDK & Gradle)
1. Open a terminal in this directory.
2. Run:
   ```bash
   gradle assembleDebug
   ```
3. Find your finished debug APK in:
   `app/build/outputs/apk/debug/app-debug.apk`
"""
