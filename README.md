# Web-to-Android App Packager & Converter

A cross-platform Python desktop interface and command-line utility that packages web applications (HTML, CSS, and JavaScript) into buildable Android projects.

It embeds your web application inside a hardware-accelerated Java `WebView` wrapper, configuring Gradle files, package directories, application metadata, and Android permissions automatically.

---

## How It Works Under the Hood

When you feed a web application into the converter, it carries out a five-step conversion process:

```
  [Web App Source]
  (HTML/CSS/JS Components)
          │
          ▼
  ┌──────────────────────────────────────────────────────────┐
  │                   CONVERTER ENGINE                       │
  │  1. Verifies entry point (index.html)                    │
  │  2. Packages web files into Android Assets folder        │
  │  3. Creates package directory hierarchy (Java)           │
  │  4. Injects permissions, orientation, & app metadata      │
  │  5. Configures native WebChromeClient permission bridge  │
  └──────────────────────────────────────────────────────────┘
          │
          ▼
  [Android Studio Project] ───(Direct or Gradle Build)───► [Installable .apk]
                                                           (ZIP containing DEX + Web Assets)
```

1. **Asset Mapping**: It recursively copies your web application files (HTML, CSS, JS, Web Components, and visual files) into the Android folder: `app/src/main/assets/`.
2. **Directory Structuring**: It translates your Java package ID (e.g. `com.example.app`) into nested package folder structures: `app/src/main/java/com/example/app/` and writes `MainActivity.java` there.
3. **Variable Injection**: It replaces configuration parameters inside manifest XMLs, strings tables, theme files, and Gradle build scripts.
4. **WebView Bootstrapping**: It serves packaged assets from a local HTTPS origin so modern JavaScript modules work in Android WebView. Packaged files load offline; external services and URLs still need network access.
5. **Native Permission Bridging**: The wrapper implements an Android `WebChromeClient` inside `MainActivity.java`. If your web components call camera/microphone APIs (like `getUserMedia`), the Java wrapper requests OS permissions and returns the result to the web context.

### What is an `.apk` File?
An `.apk` (Android Package) file is simply a **standard ZIP archive**. If you change the extension of a compiled APK to `.zip` and extract it, you will find:
* `classes.dex`: The compiled Java WebView container (bytecode).
* `assets/`: **Your exact web application** running inside the app wrapper.
* `AndroidManifest.xml`: Compiled binary configuration specifying permissions and orientation.
* `resources.arsc` & `res/`: UI values, styling themes, and the app launcher icon.

---

## Features

* **Dual Interface Modes**:
  * **PyQt6 GUI Desktop Mode**: A beautiful, dark-slate developer dashboard for browsing paths, selecting permissions, and launching builds.
  * **CLI Mode**: Run conversions from command prompts or integrate them into CI/CD build scripts.
* **Modern WebView Settings**: Enabled JavaScript execution and DOM local storage, with packaged files served from a same-origin HTTPS asset bridge for ES module compatibility.
* **Launcher Icon Detection**: Uses a raster icon named `app_icon`, `app-icon`, `icon`, `favicon`, or `logo` from the web app assets; falls back to the built-in vector when none is found.
* **Auto-Permission Binder**: Map common permissions (Internet, Camera, Location, Recording, Storage) via checkboxes/flags and generate the matching Android permissions codes.
* **Integrated Async Compiler**: Spawns compilation threads that build APKs without blocking the user interface loop. Direct builds use AAPT2, javac, D8, zipalign, and apksigner for aligned v2+ APK signatures.
* **Mobile Preview**: Run and inspect your web app in a phone-sized frame to check mobile responsiveness.

### Project File Types on Android

When an Android web app uses the project-folder picker, the converter asks Android's `MimeTypeMap` for the MIME type when it creates a project file. Android 15's MIME database includes common extensions such as:

| Extensions | MIME type |
| --- | --- |
| `.txt` | `text/plain` |
| `.md`, `.markdown` | `text/markdown` |
| `.csv` | `text/csv` |
| `.tsv` | `text/tab-separated-values` |
| `.json` | `application/json` |
| `.yaml`, `.yml` | `application/yaml` |
| `.xml` | `application/xml` |
| `.html`, `.htm` | `text/html` |
| `.css` | `text/css` |
| `.js`, `.mjs` | `text/javascript` |
| `.svg` | `image/svg+xml` |

The utility only supplies compatibility MIME types for YAML when Android has no mapping, and for TOML, which is absent from Android 15's MIME database. Other unrecognized extensions use `application/octet-stream`. Android document providers are checked for the requested filename after creation, with a rename attempt if they changed it.

---

## Prerequisites

* **Windows, macOS, or Linux** for direct APK builds.
* **Python 3.x**.
* **Java JDK 17 or higher**, with `java`, `javac`, and `keytool` available through `PATH` or `JAVA_HOME`.
* **PyQt6** only if you want to use the desktop GUI (`pip install PyQt6`). The CLI does not require PyQt6.
* **Internet access for the first direct APK build**. The converter downloads the Android platform, AAPT2, R8, and host-specific Android Build Tools into `~/.web2android-sdk`.
* **Android Studio or Gradle is optional**. You only need either one if you want to build the generated Android Studio project with Gradle instead of using the direct compiler.

---

## Installation & Setup

1. Clone or copy this repository workspace to your local filesystem.
2. Ensure Python is on your system path.
3. Install PyQt6 only if you want the graphical interface:
   ```bash
   pip install PyQt6
   ```
4. Run the automated check script to verify file integrity:
   ```bash
   python test_app.py
   ```

---

## Usage Guide

### 1. Graphical Desktop GUI
To open the graphical interface, run the converter with no arguments:
```bash
python converter.py
```
* **Browse** to select your Web Source Folder (containing `index.html`).
* Select your target Output Folder.
* Configure app parameters: Name, Package ID, Versioning, and Orientation.
* Check required Android system permissions.
* Click **Generate Android Project** to create the Android Studio code, or **Compile APK** to build the app immediately.

### 2. Command Line CLI
Run the converter by specifying the source and output paths (no GUI package dependencies are required in CLI mode):
```bash
python converter.py --src ./my-web-app/dist --output ./my-android-project --name "My App" --package "com.company.myapp" --permissions "internet,camera,location" --compile
```

The direct compiler writes the debug APK to `app/build/outputs/apk/debug/app-debug.apk` inside the output project.

#### CLI Flags:
* `--src`: Path to source web application folder (must contain `index.html`).
* `--output`: Output directory for the Android Studio project.
* `--name`: Display name of your app (default: `Android App`).
* `--package`: Android Package ID (default: `com.webapp.android`).
* `--version-code`: Integer code for updates (default: `1`).
* `--version-name`: Version string (default: `1.0`).
* `--orientation`: Lock orientation (`sensor`, `portrait`, `landscape`).
* `--permissions`: Comma-separated list of permissions (`internet`, `camera`, `location`, `record_audio`, `storage`).
* `--compile`: Builds a debug APK with the direct AAPT2, `javac`, D8, zipalign, and apksigner toolchain.
* `--gui`: Explicitly forces launch of the PyQt6 GUI.

---

## Developer Guidelines for WebView Apps

When writing Web Component web applications meant to be converted to Android, keep these rules in mind:

### 1. Local Storage is Persistent
Use browser `localStorage` or `IndexedDB` to save user states (game high scores, settings, logs). Since DOM storage is explicitly enabled in our WebView, your data will persist even when the app is closed.

### 2. Touch Gestures
Ensure buttons and interactive regions use responsive CSS. Use `touch-action: manipulation;` in CSS to prevent the default double-tap zoom delay on mobile screens.

### 3. Media Capture (Camera/Audio)
If your app needs the camera or microphone, make sure you:
1. Select "Camera" or "Record Audio" permissions during conversion.
2. Call standard HTML5 media APIs in your JavaScript components:
   ```javascript
   navigator.mediaDevices.getUserMedia({ video: true, audio: true })
     .then(stream => { /* Use webcam stream */ })
     .catch(err => { console.error("Permission denied", err); });
   ```
   The generated Java `WebChromeClient` requests the Android permission and maps the result back to your web app.

### 4. Remote Debugging
To inspect your app while running on a real Android device:
1. Enable **Developer Options** and **USB Debugging** on your phone.
2. Connect your phone to your computer via USB.
3. Launch your packaged app on the phone.
4. Open Google Chrome on your computer and navigate to: `chrome://inspect`.
5. Find your app under the list of targets and click **Inspect** to open Chrome DevTools (Elements, Console, Network) directly inside your running Android application!
