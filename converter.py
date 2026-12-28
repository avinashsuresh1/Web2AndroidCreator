import os
import sys
import shutil
import argparse
import subprocess
import threading
import re
import urllib.request
# GUI imports (Conditional to allow headless CLI mode without PyQt6)
GUI_AVAILABLE = False
try:
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QGridLayout, QFormLayout, QLabel, QLineEdit, QPushButton,
        QComboBox, QCheckBox, QGroupBox, QTextEdit, QFileDialog, QMessageBox, QFrame
    )
    from PyQt6.QtCore import QThread, pyqtSignal, Qt
    from PyQt6.QtGui import QTextCursor
    GUI_AVAILABLE = True
except ImportError:
    pass

# Import templates
try:
    from templates import (
        MANIFEST_TEMPLATE,
        MAIN_ACTIVITY_JAVA_TEMPLATE,
        BUILD_GRADLE_ROOT_TEMPLATE,
        BUILD_GRADLE_APP_TEMPLATE,
        SETTINGS_GRADLE_TEMPLATE,
        GRADLE_WRAPPER_PROPERTIES_TEMPLATE,
        STRINGS_XML_TEMPLATE,
        README_TEMPLATE,
        GRADLE_PROPERTIES_TEMPLATE
    )
except ImportError:
    # Inline fallback if templates.py is not found during direct python executions
    MANIFEST_TEMPLATE = ""
    MAIN_ACTIVITY_JAVA_TEMPLATE = ""
    BUILD_GRADLE_ROOT_TEMPLATE = ""
    BUILD_GRADLE_APP_TEMPLATE = ""
    SETTINGS_GRADLE_TEMPLATE = ""
    GRADLE_WRAPPER_PROPERTIES_TEMPLATE = ""
    STRINGS_XML_TEMPLATE = ""
    README_TEMPLATE = ""
    GRADLE_PROPERTIES_TEMPLATE = ""

# Vector default launcher icon (glowing logo)
IC_LAUNCHER_XML = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:aapt="http://schemas.android.com/aapt"
    width="108dp"
    height="108dp"
    viewportWidth="108"
    viewportHeight="108">
    <path
        android:pathData="M0,0h108v108h-108z">
        <aapt:attr name="android:fillColor">
            <gradient
                android:startX="0"
                android:startY="0"
                android:endX="108"
                android:endY="108"
                android:type="linear">
                <item android:offset="0" android:color="#FF8B5CF6"/>
                <item android:offset="1" android:color="#FFEC4899"/>
            </gradient>
        </aapt:attr>
    </path>
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M54,24C37.43,24 24,37.43 24,54C24,70.57 37.43,84 54,84C70.57,84 84,70.57 84,54C84,37.43 70.57,24 54,24ZM54,76C41.85,76 32,66.15 32,54C32,41.85 41.85,32 54,32C66.15,32 76,41.85 76,54C76,66.15 66.15,76 54,76Z"/>
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M54,40 L54,54 L66,54 Z"/>
</vector>
"""

def download_wrapper_file(url, dest_path, log_callback):
    try:
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=15) as response, open(dest_path, 'wb') as f:
            f.write(response.read())
        return True
    except Exception as e:
        log_callback(f"Warning: Failed to download wrapper file from {url}: {e}")
        return False

class AndroidConverter:
    def __init__(self, logger_callback=None):
        self.logger = logger_callback or print

    def log(self, message):
        self.logger(message)

    def sanitize_app_name(self, name):
        # Remove non-alphanumeric characters for settings.gradle root project name
        return re.sub(r'[^a-zA-Z0-9]', '', name)

    def find_app_icon(self, src_dir):
        """Find a raster app icon in a web app's built assets, if present."""
        supported_extensions = {".png", ".webp", ".jpg", ".jpeg"}
        preferred_names = (
            "app-icon",
            "appicon",
            "android-chrome",
            "apple-touch-icon",
            "favicon",
            "icon",
            "logo",
        )
        candidates = []

        for root, dirs, files in os.walk(src_dir):
            dirs.sort(key=str.casefold)
            for filename in sorted(files, key=str.casefold):
                stem, extension = os.path.splitext(filename)
                if extension.lower() not in supported_extensions:
                    continue

                normalized_stem = stem.lower().replace("_", "-")
                for priority, preferred_name in enumerate(preferred_names):
                    if normalized_stem == preferred_name:
                        score = priority * 2
                        break
                    if normalized_stem.startswith(preferred_name + "-"):
                        score = priority * 2 + 1
                        break
                else:
                    continue

                icon_path = os.path.join(root, filename)
                candidates.append((score, -os.path.getsize(icon_path), icon_path.casefold(), icon_path))

        if not candidates:
            return None

        candidates.sort()
        return candidates[0][3]

    def uses_tauri_project_api(self, src_dir):
        """Detect web apps that use Tauri's native project-directory command."""
        text_extensions = {".html", ".js", ".mjs", ".ts", ".tsx", ".json"}
        for root, dirs, files in os.walk(src_dir):
            dirs.sort(key=str.casefold)
            for filename in files:
                if os.path.splitext(filename)[1].lower() not in text_extensions:
                    continue
                path = os.path.join(root, filename)
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as source_file:
                        source = source_file.read()
                except OSError:
                    continue
                if "__TAURI_INTERNALS__" in source and "open_project_directory" in source:
                    return True
        return False

    def convert(self, src_dir, output_dir, config):
        """Converts web application in src_dir to Android Gradle project in output_dir"""
        self.log(f"Starting conversion...")
        self.log(f"Source Directory: {src_dir}")
        self.log(f"Output Directory: {output_dir}")

        if not os.path.exists(src_dir):
            raise FileNotFoundError(f"Source directory does not exist: {src_dir}")
        
        # Verify index.html exists in source
        if not os.path.exists(os.path.join(src_dir, 'index.html')):
            raise FileNotFoundError("Source directory must contain an 'index.html' file.")

        # Clean/Create output folder
        if os.path.exists(output_dir):
            self.log(f"Output directory exists. Cleaning target folder: {output_dir}")
            try:
                shutil.rmtree(output_dir)
            except Exception as e:
                self.log(f"Warning during clean: {e}")
        
        os.makedirs(output_dir, exist_ok=True)

        app_name = config.get('app_name', 'Android App')
        package_name = config.get('package_name', 'com.webapp.android')
        version_code = config.get('version_code', 1)
        version_name = config.get('version_name', '1.0')
        orientation = config.get('orientation', 'sensor')
        permissions_list = config.get('permissions', ['internet'])

        app_name_clean = self.sanitize_app_name(app_name)

        # Structure directories
        package_path = package_name.replace('.', '/')
        src_main_path = os.path.join(output_dir, 'app', 'src', 'main')
        java_src_path = os.path.join(src_main_path, 'java', package_path)
        assets_path = os.path.join(src_main_path, 'assets')
        res_values_path = os.path.join(src_main_path, 'res', 'values')
        res_drawable_path = os.path.join(src_main_path, 'res', 'drawable')
        gradle_wrapper_path = os.path.join(output_dir, 'gradle', 'wrapper')

        os.makedirs(java_src_path, exist_ok=True)
        os.makedirs(assets_path, exist_ok=True)
        os.makedirs(res_values_path, exist_ok=True)
        os.makedirs(res_drawable_path, exist_ok=True)
        os.makedirs(gradle_wrapper_path, exist_ok=True)

        self.log("Created Android project folder structure.")

        # Copy source web assets recursively
        self.log("Copying web files to Android assets...")
        for item in os.listdir(src_dir):
            s = os.path.join(src_dir, item)
            d = os.path.join(assets_path, item)
            if os.path.isdir(s):
                shutil.copytree(s, d, dirs_exist_ok=True)
            else:
                shutil.copy2(s, d)
        self.log(f"Finished copying web files.")

        # Format permissions XML tags
        perm_xml = []
        # Internet is always added for WebView support
        perm_xml.append('    <uses-permission android:name="android.permission.INTERNET" />')
        
        android_perm_map = {
            'camera': 'android.permission.CAMERA',
            'location': 'android.permission.ACCESS_FINE_LOCATION',
            'record_audio': 'android.permission.RECORD_AUDIO',
            'storage': 'android.permission.WRITE_EXTERNAL_STORAGE'
        }

        for perm in permissions_list:
            perm_lower = perm.lower().strip()
            if perm_lower in android_perm_map:
                perm_xml.append(f'    <uses-permission android:name="{android_perm_map[perm_lower]}" />')

        permissions_str = "\n".join(perm_xml)

        # Write Android Configurations
        self.log("Injecting variables into Android XML/Kotlin templates...")
        
        # 1. Manifest
        manifest_content = MANIFEST_TEMPLATE.replace("{package_name}", package_name)\
                                             .replace("{app_name}", app_name)\
                                             .replace("{orientation}", orientation)\
                                             .replace("{permissions}", permissions_str)
        with open(os.path.join(src_main_path, 'AndroidManifest.xml'), 'w', encoding='utf-8') as f:
            f.write(manifest_content)

        # 2. MainActivity.java
        uses_tauri_project_api = self.uses_tauri_project_api(src_dir)
        tauri_project_picker_enabled = "true" if uses_tauri_project_api else "false"
        if uses_tauri_project_api:
            self.log("Detected Tauri project-folder access; enabling Android's folder picker bridge.")
        main_activity_content = MAIN_ACTIVITY_JAVA_TEMPLATE.replace("{package_name}", package_name)\
                                                            .replace("{tauri_project_picker_enabled}", tauri_project_picker_enabled)\
                                                            .replace("{{", "{").replace("}}", "}")
        with open(os.path.join(java_src_path, 'MainActivity.java'), 'w', encoding='utf-8') as f:
            f.write(main_activity_content)

        # 3. build.gradle (root)
        with open(os.path.join(output_dir, 'build.gradle'), 'w', encoding='utf-8') as f:
            f.write(BUILD_GRADLE_ROOT_TEMPLATE)

        # 4. build.gradle (app)
        app_gradle_content = BUILD_GRADLE_APP_TEMPLATE.replace("{package_name}", package_name)\
                                                      .replace("{version_code}", str(version_code))\
                                                      .replace("{version_name}", version_name)
        with open(os.path.join(output_dir, 'app', 'build.gradle'), 'w', encoding='utf-8') as f:
            f.write(app_gradle_content)

        # 5. settings.gradle
        settings_content = SETTINGS_GRADLE_TEMPLATE.replace("{app_name_clean}", app_name_clean)
        with open(os.path.join(output_dir, 'settings.gradle'), 'w', encoding='utf-8') as f:
            f.write(settings_content)

        # 6. gradle-wrapper.properties
        with open(os.path.join(gradle_wrapper_path, 'gradle-wrapper.properties'), 'w', encoding='utf-8') as f:
            f.write(GRADLE_WRAPPER_PROPERTIES_TEMPLATE)

        # 6b. gradle.properties
        with open(os.path.join(output_dir, 'gradle.properties'), 'w', encoding='utf-8') as f:
            f.write(GRADLE_PROPERTIES_TEMPLATE)

        # 6c. Configure automatic Android SDK download directory and licenses
        home_dir = os.path.expanduser("~")
        sdk_dir = os.path.join(home_dir, ".android", "manual-sdk")
        sdk_dir_clean = sdk_dir.replace("\\", "/") # Convert Windows slashes
        
        with open(os.path.join(output_dir, 'local.properties'), 'w', encoding='utf-8') as f:
            f.write(f"sdk.dir={sdk_dir_clean}\n")
            
        licenses_dir = os.path.join(sdk_dir, "licenses")
        try:
            os.makedirs(licenses_dir, exist_ok=True)
            # Accept all standard SDK licenses by writing hashes
            license_hashes = [
                "8933bad161ad56231119d2b393bb3212750692d053f3f15a210dd30069977d31",
                "24333f8a63b6825ec3137d1732a22c1b43e294d1",
                "d56f5187479451eabf01fb78af6dfb13872c9d3d",
                "84831b9409646a918e30573bab4c9c91346d8abd",
                "f9915044439693013b749e67c9d19ba3415741d8",
                "e6b7c2ab3fa2298c1516f7d1a14b81d77285c62b",
                "c1b3956c22b5e2304075b47a4b08b542c253e593"
            ]
            with open(os.path.join(licenses_dir, "android-sdk-license"), 'w', encoding='utf-8') as f:
                f.write("\n".join(license_hashes))
            self.log(f"Auto-SDK downloader configured at: {sdk_dir_clean}")
        except Exception as e:
            self.log(f"Warning: Could not pre-accept Android SDK licenses: {e}")

        # 7. strings.xml
        strings_content = STRINGS_XML_TEMPLATE.replace("{app_name}", app_name)
        with open(os.path.join(res_values_path, 'strings.xml'), 'w', encoding='utf-8') as f:
            f.write(strings_content)


        # 9. Use the web app's own icon when the built assets contain one.
        app_icon_path = self.find_app_icon(src_dir)
        if app_icon_path:
            res_drawable_nodpi_path = os.path.join(src_main_path, 'res', 'drawable-nodpi')
            os.makedirs(res_drawable_nodpi_path, exist_ok=True)
            _, icon_extension = os.path.splitext(app_icon_path)
            launcher_icon_path = os.path.join(
                res_drawable_nodpi_path,
                'ic_launcher' + icon_extension.lower()
            )
            shutil.copy2(app_icon_path, launcher_icon_path)
            self.log(f"Using web app icon for the Android launcher: {app_icon_path}")
        else:
            with open(os.path.join(res_drawable_path, 'ic_launcher.xml'), 'w', encoding='utf-8') as f:
                f.write(IC_LAUNCHER_XML)
            self.log("No raster app icon found; using the default vector launcher icon.")
            
        # 10. README.md
        readme_content = README_TEMPLATE.replace("{app_name}", app_name)\
                                         .replace("{package_slashes}", package_path)
        with open(os.path.join(output_dir, 'README.md'), 'w', encoding='utf-8') as f:
            f.write(readme_content)
            
        # Download wrapper files from official Gradle repo (v8.0.0)
        self.log("Downloading Gradle wrapper assets from official repository...")
        gradlew_url = "https://raw.githubusercontent.com/gradle/gradle/v8.0.0/gradlew"
        gradlew_bat_url = "https://raw.githubusercontent.com/gradle/gradle/v8.0.0/gradlew.bat"
        jar_url = "https://raw.githubusercontent.com/gradle/gradle/v8.0.0/gradle/wrapper/gradle-wrapper.jar"
        
        download_wrapper_file(gradlew_url, os.path.join(output_dir, 'gradlew'), self.log)
        download_wrapper_file(gradlew_bat_url, os.path.join(output_dir, 'gradlew.bat'), self.log)
        download_wrapper_file(jar_url, os.path.join(gradle_wrapper_path, 'gradle-wrapper.jar'), self.log)
        
        # Ensure executable permissions on Unix systems
        try:
            os.chmod(os.path.join(output_dir, 'gradlew'), 0o755)
        except Exception:
            pass
            
        # Fallbacks if files were not created/downloaded
        gradlew_path = os.path.join(output_dir, 'gradlew')
        gradlew_bat_path = os.path.join(output_dir, 'gradlew.bat')
        
        if not os.path.exists(gradlew_path):
            with open(gradlew_path, 'w', encoding='utf-8') as f:
                f.write("#!/usr/bin/env sh\n# Gradle Wrapper placeholder")
        if not os.path.exists(gradlew_bat_path):
            with open(gradlew_bat_path, 'w', encoding='utf-8') as f:
                f.write("@echo off\nrem Gradle Wrapper batch placeholder")

        self.log("Successfully created buildable Android Studio project!")
        self.log(f"Android source code is saved in: {output_dir}")

    def find_jdk_tool(self, tool_name):
        import shutil
        import platform
        import glob
        
        # 1. Check path
        tool_path = shutil.which(tool_name)
        if tool_path:
            return tool_path
            
        exe_name = f"{tool_name}.exe" if platform.system().lower() == "windows" else tool_name
        
        # 2. Check JAVA_HOME
        java_home = os.environ.get("JAVA_HOME")
        if java_home:
            path = os.path.join(java_home, "bin", exe_name)
            if os.path.exists(path):
                return path
                
        # 3. Check relative to javac if found
        javac_path = shutil.which("javac")
        if javac_path:
            real_javac = os.path.realpath(javac_path)
            javac_dir = os.path.dirname(real_javac)
            path = os.path.join(javac_dir, exe_name)
            if os.path.exists(path):
                return path
            parent_dir = os.path.dirname(javac_dir)
            path = os.path.join(parent_dir, "bin", exe_name)
            if os.path.exists(path):
                return path
                
        # 4. Check common locations
        system_os = platform.system().lower()
        if "windows" in system_os:
            search_paths = [
                r"C:\Program Files\Java\jdk*\bin",
                r"C:\Program Files (x86)\Java\jdk*\bin",
            ]
            for pattern in search_paths:
                for bin_dir in glob.glob(pattern):
                    path = os.path.join(bin_dir, exe_name)
                    if os.path.exists(path):
                        return path
        elif "darwin" in system_os:
            try:
                home = subprocess.check_output(["/usr/libexec/java_home"], text=True).strip()
                path = os.path.join(home, "bin", tool_name)
                if os.path.exists(path):
                    return path
            except Exception:
                pass
            search_paths = [
                "/Library/Java/JavaVirtualMachines/*/Contents/Home/bin",
            ]
            for pattern in search_paths:
                for bin_dir in glob.glob(pattern):
                    path = os.path.join(bin_dir, tool_name)
                    if os.path.exists(path):
                        return path
        else:
            search_paths = [
                "/usr/lib/jvm/*/bin",
                "/usr/lib64/jvm/*/bin",
                "/usr/java/latest/bin",
            ]
            for pattern in search_paths:
                for bin_dir in glob.glob(pattern):
                    path = os.path.join(bin_dir, tool_name)
                    if os.path.exists(path):
                        return path
                        
        return tool_name

    @staticmethod
    def get_host_tool_config():
        """Return the Android compiler artifact names for the current desktop OS."""
        import platform

        system_name = platform.system().lower()
        if system_name == "windows":
            return {
                "aapt2_classifier": "windows",
                "build_tools_platform": "windows",
                "executable_suffix": ".exe",
                "zipalign_name": "zipalign.exe",
                "needs_winpthread": True,
            }
        if system_name == "darwin":
            return {
                "aapt2_classifier": "osx",
                "build_tools_platform": "macosx",
                "executable_suffix": "",
                "zipalign_name": "zipalign",
                "needs_winpthread": False,
            }
        if system_name == "linux":
            return {
                "aapt2_classifier": "linux",
                "build_tools_platform": "linux",
                "executable_suffix": "",
                "zipalign_name": "zipalign",
                "needs_winpthread": False,
            }

        raise RuntimeError(
            f"Direct APK compilation is not supported on {platform.system() or 'this operating system'}. "
            "Use Windows, macOS, or Linux."
        )

    def download_compiler_tools(self, tools_dir):
        import zipfile
        
        os.makedirs(tools_dir, exist_ok=True)
        
        android_jar_path = os.path.join(tools_dir, "android-35.jar")
        r8_jar_path = os.path.join(tools_dir, "r8.jar")
        
        try:
            host_tools = self.get_host_tool_config()
        except RuntimeError as e:
            self.log(f"Error: {e}")
            return False

        aapt2_version = "8.6.1-11315950"
        aapt2_executable = f"aapt2-{aapt2_version}{host_tools['executable_suffix']}"
        aapt2_path = os.path.join(tools_dir, aapt2_executable)
        aapt2_url = (
            "https://dl.google.com/dl/android/maven2/com/android/tools/build/aapt2/"
            f"{aapt2_version}/aapt2-{aapt2_version}-{host_tools['aapt2_classifier']}.jar"
        )

        def archive_basename(name):
            return name.replace("\\", "/").rsplit("/", 1)[-1]

        def download_file(url, dest_path, desc):
            self.log(f"Downloading {desc} from {url}...")
            try:
                req = urllib.request.Request(
                    url, 
                    headers={'User-Agent': 'Mozilla/5.0 (compatible; AndroidAppCreator/1.0)'}
                )
                with urllib.request.urlopen(req, timeout=120) as response:
                    total_size = int(response.headers.get('content-length', 0))
                    self.log(f"Content Length: {total_size / (1024*1024):.2f} MB")
                    
                    downloaded = 0
                    block_size = 1024 * 64
                    with open(dest_path, 'wb') as f:
                        while True:
                            buffer = response.read(block_size)
                            if not buffer:
                                break
                            f.write(buffer)
                            downloaded += len(buffer)
                self.log(f"Successfully downloaded {desc}.")
                return True
            except Exception as e:
                self.log(f"Error downloading {desc}: {e}")
                return False

        # 1. Download android.jar
        if not os.path.exists(android_jar_path):
            temp_zip = os.path.join(tools_dir, "platform_temp.zip")
            platform_url = "https://dl.google.com/android/repository/platform-35_r02.zip"
            if download_file(platform_url, temp_zip, "Android SDK Platform 35 (~54MB)"):
                self.log("Extracting android.jar from platform zip...")
                try:
                    with zipfile.ZipFile(temp_zip, 'r') as zip_ref:
                        jar_in_zip = None
                        for name in zip_ref.namelist():
                            if name.endswith("android.jar"):
                                jar_in_zip = name
                                break
                        if jar_in_zip:
                            with zip_ref.open(jar_in_zip) as src_f, open(android_jar_path, 'wb') as dest_f:
                                shutil.copyfileobj(src_f, dest_f)
                            self.log("Extracted android.jar successfully.")
                        else:
                            self.log("Error: android.jar not found in platform zip.")
                            return False
                except Exception as e:
                    self.log(f"Failed to extract platform zip: {e}")
                    return False
                finally:
                    if os.path.exists(temp_zip):
                        try:
                            os.remove(temp_zip)
                        except Exception:
                            pass
            else:
                return False

        # 2. Download r8.jar
        if not os.path.exists(r8_jar_path):
            r8_url = "https://dl.google.com/dl/android/maven2/com/android/tools/r8/8.0.40/r8-8.0.40.jar"
            if not download_file(r8_url, r8_jar_path, "R8/D8 Dex compiler (~10MB)"):
                return False

        # 3. Download AAPT2 executable
        if not os.path.exists(aapt2_path):
            temp_jar = os.path.join(tools_dir, "aapt2_temp.jar")
            if download_file(aapt2_url, temp_jar, "AAPT2 resource compiler (~5MB)"):
                self.log("Extracting AAPT2 binary...")
                try:
                    with zipfile.ZipFile(temp_jar, 'r') as zip_ref:
                        aapt2_in_zip = None
                        for name in zip_ref.namelist():
                            basename = archive_basename(name)
                            if basename in ("aapt2", "aapt2.exe"):
                                aapt2_in_zip = name
                                break
                        if aapt2_in_zip:
                            with zip_ref.open(aapt2_in_zip) as src_f, open(aapt2_path, 'wb') as dest_f:
                                shutil.copyfileobj(src_f, dest_f)
                            self.log(f"Extracted AAPT2 binary to {aapt2_path}")
                            if host_tools["executable_suffix"] == "":
                                os.chmod(aapt2_path, 0o755)
                        else:
                            self.log("Error: AAPT2 binary not found in Maven JAR.")
                            return False
                except Exception as e:
                    self.log(f"Failed to extract AAPT2 binary: {e}")
                    return False
                finally:
                    if os.path.exists(temp_jar):
                        try:
                            os.remove(temp_jar)
                        except Exception:
                            pass
            else:
                return False

        # 4. Download Android Build Tools. APKs targeting Android 11 (API 30)
        # or newer require an aligned resources.arsc and v2-or-newer signing.
        zipalign_path = os.path.join(tools_dir, host_tools["zipalign_name"])
        apksigner_jar_path = os.path.join(tools_dir, "lib", "apksigner.jar")
        build_tools_ready = (
            os.path.exists(zipalign_path)
            and os.path.exists(apksigner_jar_path)
        )
        if host_tools["needs_winpthread"]:
            build_tools_ready = build_tools_ready and os.path.exists(
                os.path.join(tools_dir, "libwinpthread-1.dll")
            )

        if not build_tools_ready:
            build_tools_url = (
                "https://dl.google.com/android/repository/"
                f"build-tools_r36_{host_tools['build_tools_platform']}.zip"
            )
            temp_build_tools_zip = os.path.join(tools_dir, "build-tools-temp.zip")
            if not download_file(
                build_tools_url,
                temp_build_tools_zip,
                "Android Build Tools zipalign and apksigner",
            ):
                return False

            try:
                with zipfile.ZipFile(temp_build_tools_zip, "r") as zip_ref:
                    entries = zip_ref.namelist()
                    zipalign_entry = next((
                        name for name in entries
                        if archive_basename(name).lower() == host_tools["zipalign_name"].lower()
                    ), None)
                    apksigner_jar_entry = next((
                        name for name in entries
                        if name.replace("\\", "/").lower().endswith("/lib/apksigner.jar")
                    ), None)
                    if not zipalign_entry or not apksigner_jar_entry:
                        self.log("Error: zipalign or the apksigner JAR was not found in the Build Tools archive.")
                        return False

                    os.makedirs(os.path.dirname(apksigner_jar_path), exist_ok=True)
                    extracted_tools = (
                        (zipalign_entry, zipalign_path),
                        (apksigner_jar_entry, apksigner_jar_path),
                    )
                    for archive_name, dest_path in extracted_tools:
                        with zip_ref.open(archive_name) as src_f, open(dest_path, "wb") as dest_f:
                            shutil.copyfileobj(src_f, dest_f)

                    # The Windows Build Tools binaries load this DLL from the
                    # same directory.
                    if host_tools["needs_winpthread"]:
                        winpthread_entry = os.path.join(
                            os.path.dirname(zipalign_entry), "libwinpthread-1.dll"
                        ).replace("\\", "/")
                        with zip_ref.open(winpthread_entry) as src_f, open(
                            os.path.join(tools_dir, "libwinpthread-1.dll"), "wb"
                        ) as dest_f:
                            shutil.copyfileobj(src_f, dest_f)

                if host_tools["executable_suffix"] == "":
                    os.chmod(zipalign_path, 0o755)
                self.log(f"Extracted zipalign and the apksigner JAR to {tools_dir}")
            except Exception as e:
                self.log(f"Failed to extract zipalign: {e}")
                return False
            finally:
                if os.path.exists(temp_build_tools_zip):
                    try:
                        os.remove(temp_build_tools_zip)
                    except Exception:
                        pass

        return True

    def compile_apk(self, project_dir):
        """Compiles the project using AAPT2, javac, D8, zipalign, and apksigner."""
        
        
        import zipfile
        self.log("\nInitiating Direct APK Compilation (Zero-SDK / Direct Compiler Toolchain)...")
        
        home_dir = os.path.expanduser("~")
        tools_dir = os.path.join(home_dir, ".web2android-sdk")

        # Reuse tools and the signing key from older versions without moving or
        # deleting the legacy cache. Keeping the same debug key allows updates to
        # apps previously installed from this utility.
        if not self.migrate_legacy_tool_cache(tools_dir):
            self.log("[ERROR] Could not preserve the existing debug signing key during cache migration.")
            return False
        
        # 1. Download tools if needed
        self.log("Step 1/6: Checking compiler tools...")
        if not self.download_compiler_tools(tools_dir):
            self.log("[ERROR] Failed to download or configure minimal Android compiler tools.")
            return False
            
        try:
            host_tools = self.get_host_tool_config()
        except RuntimeError as e:
            self.log(f"[ERROR] {e}")
            return False

        android_jar = os.path.join(tools_dir, "android-35.jar")
        r8_jar = os.path.join(tools_dir, "r8.jar")
        aapt2_version = "8.6.1-11315950"
        aapt2_executable = f"aapt2-{aapt2_version}{host_tools['executable_suffix']}"
        aapt2_path = os.path.join(tools_dir, aapt2_executable)
        
        # Resolve all JDK tools without going through a platform shell.
        self.log("Checking system JDK environment...")
        java_path = self.find_jdk_tool("java")
        javac_path = self.find_jdk_tool("javac")
        try:
            subprocess.run([javac_path, "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            subprocess.run([java_path, "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            self.log("System JDK (javac/java) found and accessible on PATH.")
        except Exception:
            self.log("[ERROR] System JDK not found on PATH. Please ensure a JDK (e.g. OpenJDK 17+) is installed and added to environment PATH.")
            return False
            
        # 2. Setup build-temp directory
        build_temp = os.path.join(project_dir, "build-temp")
        if os.path.exists(build_temp):
            try:
                shutil.rmtree(build_temp)
            except Exception as e:
                self.log(f"Warning during temp folder clean: {e}")
        
        compiled_res = os.path.join(build_temp, "compiled-res")
        r_java = os.path.join(build_temp, "r-java")
        classes_dir = os.path.join(build_temp, "classes")
        dex_dir = os.path.join(build_temp, "dex")
        
        os.makedirs(compiled_res, exist_ok=True)
        os.makedirs(r_java, exist_ok=True)
        os.makedirs(classes_dir, exist_ok=True)
        os.makedirs(dex_dir, exist_ok=True)
        
        # Helper to run process and stream output
        def run_proc(cmd, cwd=None):
            self.log(f"Running: {' '.join(cmd)}")
            try:
                process = subprocess.Popen(
                    cmd,
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    shell=False
                )
                while True:
                    line = process.stdout.readline()
                    if not line and process.poll() is not None:
                        break
                    if line:
                        self.log("  " + line.strip())
                rc = process.poll()
                if rc != 0:
                    self.log(f"Command failed with exit code: {rc}")
                    return False
                return True
            except Exception as ex:
                self.log(f"Exception executing command: {ex}")
                return False

        # Step 2: AAPT2 Compile Resources
        self.log("\nStep 2/6: Compiling resources with AAPT2...")
        res_dir = os.path.join(project_dir, "app", "src", "main", "res")
        compile_cmd = [aapt2_path, "compile", "--dir", res_dir, "-o", compiled_res]
        if not run_proc(compile_cmd):
            self.log("[ERROR] AAPT2 compilation failed.")
            return False
            
        # Step 3: AAPT2 Link Resources
        self.log("\nStep 3/6: Linking resources with AAPT2...")
        flat_files = []
        for root, _, files in os.walk(compiled_res):
            for file in files:
                if file.endswith(".flat"):
                    flat_files.append(os.path.join(root, file))
                    
        unsigned_base_apk = os.path.join(build_temp, "unsigned-base.apk")
        manifest_path = os.path.join(project_dir, "app", "src", "main", "AndroidManifest.xml")
        
        link_cmd = [
            aapt2_path, "link",
            "-I", android_jar,
            "--manifest", manifest_path,
            "-o", unsigned_base_apk,
            "--java", r_java,
            "--min-sdk-version", "21",
            "--target-sdk-version", "35",
            "--auto-add-overlay"
        ] + flat_files
        
        if not run_proc(link_cmd):
            self.log("[ERROR] AAPT2 link failed.")
            return False
            
        # Step 4: Compile Java Sources
        self.log("\nStep 4/6: Compiling Java source files (javac)...")
        java_sources = []
        for root, _, files in os.walk(r_java):
            for file in files:
                if file.endswith(".java"):
                    java_sources.append(os.path.join(root, file))
                    
        src_java_dir = os.path.join(project_dir, "app", "src", "main", "java")
        for root, _, files in os.walk(src_java_dir):
            for file in files:
                if file.endswith(".java"):
                    java_sources.append(os.path.join(root, file))
                    
        if not java_sources:
            self.log("[ERROR] No Java source files found to compile.")
            return False
            
        javac_cmd = [
            javac_path,
            "-source", "8",
            "-target", "8",
            "-bootclasspath", android_jar,
            "-d", classes_dir,
            "-classpath", android_jar
        ] + java_sources
        
        if not run_proc(javac_cmd):
            self.log("[ERROR] Java compilation failed.")
            return False
            
        # Step 5: Translate to DEX bytecode (D8)
        self.log("\nStep 5/6: Translating bytecode to Android DEX (D8)...")
        class_files = []
        for root, _, files in os.walk(classes_dir):
            for file in files:
                if file.endswith(".class"):
                    class_files.append(os.path.join(root, file))
                    
        if not class_files:
            self.log("[ERROR] No compiled class files found to translate.")
            return False
            
        d8_cmd = [
            java_path, "-cp", r8_jar,
            "com.android.tools.r8.D8",
            "--output", dex_dir,
            "--lib", android_jar
        ] + class_files
        
        if not run_proc(d8_cmd):
            self.log("[ERROR] DEX translation failed.")
            return False
            
        classes_dex = os.path.join(dex_dir, "classes.dex")
        if not os.path.exists(classes_dex):
            self.log("[ERROR] DEX translation finished but classes.dex was not generated.")
            return False
            
        # Step 6: Assemble APK (ZIP)
        self.log("\nStep 6/6: Assembling and signing the final APK...")
        apk_output_dir = os.path.join(project_dir, 'app', 'build', 'outputs', 'apk', 'debug')
        os.makedirs(apk_output_dir, exist_ok=True)
        final_apk = os.path.join(apk_output_dir, 'app-debug.apk')
        
        assets_dir = os.path.join(project_dir, 'app', 'src', 'main', 'assets')
        
        self.log(f"Packaging files into unsigned APK...")
        try:
            with zipfile.ZipFile(final_apk, 'w', zipfile.ZIP_DEFLATED) as dest_zip:
                if os.path.exists(unsigned_base_apk):
                    with zipfile.ZipFile(unsigned_base_apk, 'r') as src_zip:
                        for item in src_zip.infolist():
                            if item.filename == 'classes.dex' or item.filename.startswith('assets/'):
                                continue
                            if item.filename == 'resources.arsc':
                                item.compress_type = zipfile.ZIP_STORED
                            dest_zip.writestr(item, src_zip.read(item.filename))
                
                dest_zip.write(classes_dex, 'classes.dex')
                    
                if os.path.exists(assets_dir):
                    for root, dirs, files in os.walk(assets_dir):
                        for file in files:
                            full_path = os.path.join(root, file)
                            rel_path = os.path.relpath(full_path, assets_dir)
                            archive_path = f"assets/{rel_path}".replace('\\', '/')
                            dest_zip.write(full_path, archive_path)
            self.log(f"Successfully assembled unsigned APK.")
        except Exception as e:
            self.log(f"[ERROR] Failed to package APK: {e}")
            return False
            
        keystore_path = os.path.join(tools_dir, "debug.keystore")
        alias = "androiddebugkey"
        storepass = "android"
        if not os.path.exists(keystore_path):
            self.log("Generating debug keystore (keytool)...")
            keytool_cmd = [
                self.find_jdk_tool("keytool"), "-genkeypair",
                "-v",
                "-keystore", keystore_path,
                "-alias", alias,
                "-keyalg", "RSA",
                "-keysize", "2048",
                "-validity", "10000",
                "-storepass", storepass,
                "-keypass", storepass,
                "-dname", "CN=Android Debug,O=Android,C=US"
            ]
            if not run_proc(keytool_cmd):
                self.log("[ERROR] Failed to generate debug keystore.")
                return False
                
        # Align before signing. apksigner adds APK Signature Scheme v2+ and
        # preserves the aligned ZIP entry offsets.
        zipalign_path = os.path.join(tools_dir, host_tools["zipalign_name"])
        aligned_apk = final_apk + ".aligned"
        self.log("Aligning APK resources and uncompressed entries...")
        align_cmd = [zipalign_path, "-f", "4", final_apk, aligned_apk]
        if not run_proc(align_cmd):
            self.log("[ERROR] APK alignment failed.")
            if os.path.exists(aligned_apk):
                os.remove(aligned_apk)
            return False
        os.replace(aligned_apk, final_apk)

        apksigner_jar_path = os.path.join(tools_dir, "lib", "apksigner.jar")
        signed_apk = final_apk + ".signed"
        self.log("Signing APK with apksigner (v2 or newer)...")
        sign_cmd = [
            java_path, "-jar", apksigner_jar_path,
            "sign",
            "--ks", keystore_path,
            "--ks-key-alias", alias,
            "--ks-pass", f"pass:{storepass}",
            "--key-pass", f"pass:{storepass}",
            "--out", signed_apk,
            final_apk,
        ]
        if not run_proc(sign_cmd):
            self.log("[ERROR] APK signing failed.")
            if os.path.exists(signed_apk):
                os.remove(signed_apk)
            return False
        os.replace(signed_apk, final_apk)

        self.log("Verifying APK alignment...")
        alignment_check_cmd = [zipalign_path, "-c", "-v", "4", final_apk]
        if not run_proc(alignment_check_cmd):
            self.log("[ERROR] APK alignment verification failed.")
            return False
            
        self.log("Verifying APK signature schemes...")
        verify_cmd = [java_path, "-jar", apksigner_jar_path, "verify", "--verbose", final_apk]
        if not run_proc(verify_cmd):
            self.log("[ERROR] APK signature verification failed.")
            return False
        self.log("APK v2+ signature verified successfully.")
            
        self.log(f"\n[SUCCESS] APK compilation and signing completed successfully!")
        self.log(f"[APK LOCATION] {final_apk}")
        
        try:
            shutil.rmtree(build_temp)
        except Exception:
            pass
            
        return True

    def migrate_legacy_tool_cache(self, tools_dir):
        """Copy cached Android tools from the old Antigravity-named folder."""
        legacy_dir = os.path.join(os.path.expanduser("~"), ".antigravity-sdk")
        if not os.path.isdir(legacy_dir):
            return True

        cached_files = (
            "android-35.jar",
            "r8.jar",
            "aapt2-8.6.1-11315950",
            "aapt2-8.6.1-11315950.exe",
            "zipalign",
            "zipalign.exe",
            "libwinpthread-1.dll",
            "debug.keystore",
            os.path.join("lib", "apksigner.jar"),
        )
        copied_files = []
        for relative_path in cached_files:
            old_path = os.path.join(legacy_dir, relative_path)
            new_path = os.path.join(tools_dir, relative_path)
            if not os.path.isfile(old_path) or os.path.exists(new_path):
                continue

            try:
                os.makedirs(os.path.dirname(new_path), exist_ok=True)
                shutil.copy2(old_path, new_path)
                copied_files.append(relative_path)
            except Exception as e:
                self.log(f"Warning: Could not reuse cached tool {relative_path}: {e}")
                if relative_path == "debug.keystore":
                    return False

        if copied_files:
            self.log(
                "Reused cached Android tools from ~/.antigravity-sdk in ~/.web2android-sdk "
                "without changing the legacy cache."
            )
        return True


# PyQt6 GUI Implementation
class ApkBuildWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool)

    def __init__(self, converter, project_dir):
        super().__init__()
        self.converter = converter
        self.project_dir = project_dir

    def run(self):
        # Redirect logger callback to emit signal
        original_logger = self.converter.logger
        self.converter.logger = lambda msg: self.log_signal.emit(msg)
        success = self.converter.compile_apk(self.project_dir)
        self.converter.logger = original_logger
        self.finished_signal.emit(success)


class ConverterWindow(QMainWindow):
    def __init__(self, converter_instance):
        super().__init__()
        self.converter = converter_instance
        self.setWindowTitle("Web-to-Android App Packager")
        self.resize(950, 650)
        
        # Style sheet (Slate Glassmorphic dark styling)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0B0F19;
            }
            QWidget {
                color: #F3F4F6;
                font-family: 'Outfit', sans-serif;
                font-size: 13px;
            }
            QFrame#card {
                background-color: #1F2937;
                border-radius: 12px;
                border: 1px solid rgba(139, 92, 246, 0.2);
            }
            QLabel#title {
                color: #8B5CF6;
                font-size: 18px;
                font-weight: bold;
            }
            QLineEdit {
                background-color: #111827;
                border: 1px solid #374151;
                border-radius: 6px;
                padding: 8px 12px;
                color: #FFFFFF;
            }
            QLineEdit:focus {
                border: 1px solid #8B5CF6;
            }
            QComboBox {
                background-color: #111827;
                border: 1px solid #374151;
                border-radius: 6px;
                padding: 6px 12px;
                color: #FFFFFF;
            }
            QGroupBox {
                border: 1px solid #374151;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 15px;
                font-weight: bold;
                color: #D1D5DB;
            }
            QCheckBox {
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                background-color: #111827;
                border: 1px solid #374151;
                border-radius: 4px;
            }
            QCheckBox::indicator:checked {
                background-color: #8B5CF6;
                border: 1px solid #8B5CF6;
            }
            QPushButton {
                background-color: #374151;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
                color: #FFFFFF;
                min-height: 32px;
            }
            QPushButton:hover {
                background-color: #4B5563;
            }
            QPushButton#btn_gen {
                background-color: #8B5CF6;
                font-size: 14px;
            }
            QPushButton#btn_gen:hover {
                background-color: #7C3AED;
            }
            QPushButton#btn_build {
                background-color: #10B981;
                font-size: 14px;
            }
            QPushButton#btn_build:hover {
                background-color: #059669;
            }
            QTextEdit {
                background-color: #030712;
                border: 1px solid #1F2937;
                border-radius: 8px;
                color: #10B981;
                font-family: 'Consolas', monospace;
                font-size: 12px;
                padding: 10px;
            }
        """)
        
        self.build_ui()

    def build_ui(self):
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)

        # Left panel: Configuration Form inside card
        card_frame = QFrame()
        card_frame.setObjectName("card")
        card_layout = QVBoxLayout(card_frame)
        card_layout.setContentsMargins(20, 20, 20, 20)
        card_layout.setSpacing(12)

        # Title
        title_label = QLabel("CONFIGURATION SETTINGS")
        title_label.setObjectName("title")
        card_layout.addWidget(title_label)

        # Form layout for parameters
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.app_name_edit = QLineEdit("Android App")
        form_layout.addRow("App Name:", self.app_name_edit)

        self.package_edit = QLineEdit("com.webapp.android")
        form_layout.addRow("Package Name:", self.package_edit)

        self.version_name_edit = QLineEdit("1.0")
        self.version_code_edit = QLineEdit("1")
        
        ver_layout = QHBoxLayout()
        ver_layout.addWidget(self.version_name_edit)
        ver_layout.addWidget(QLabel("Code:"))
        ver_layout.addWidget(self.version_code_edit)
        form_layout.addRow("Version Name:", ver_layout)

        self.orientation_combo = QComboBox()
        self.orientation_combo.addItems(["sensor", "portrait", "landscape"])
        form_layout.addRow("Orientation:", self.orientation_combo)

        card_layout.addLayout(form_layout)

        # Permissions Group Box
        perm_group = QGroupBox("Permissions")
        perm_layout = QVBoxLayout(perm_group)
        perm_layout.setSpacing(6)
        
        self.perm_checks = {
            'internet': QCheckBox("Internet (Required)"),
            'camera': QCheckBox("Camera Access"),
            'location': QCheckBox("Fine Location"),
            'record_audio': QCheckBox("Microphone (Audio)"),
            'storage': QCheckBox("External Storage")
        }
        
        self.perm_checks['internet'].setChecked(True)
        self.perm_checks['internet'].setEnabled(False) # Always required
        
        for check in self.perm_checks.values():
            perm_layout.addWidget(check)
            
        card_layout.addWidget(perm_group)

        # Paths selection
        path_layout = QGridLayout()
        path_layout.setSpacing(8)

        path_layout.addWidget(QLabel("Web Src Folder:"), 0, 0)
        self.src_edit = QLineEdit()
        path_layout.addWidget(self.src_edit, 0, 1)
        btn_browse_src = QPushButton("Browse...")
        btn_browse_src.clicked.connect(self.browse_src)
        path_layout.addWidget(btn_browse_src, 0, 2)

        path_layout.addWidget(QLabel("Output Folder:"), 1, 0)
        self.dest_edit = QLineEdit()
        path_layout.addWidget(self.dest_edit, 1, 1)
        btn_browse_dest = QPushButton("Browse...")
        btn_browse_dest.clicked.connect(self.browse_dest)
        path_layout.addWidget(btn_browse_dest, 1, 2)

        card_layout.addLayout(path_layout)

        # Action Buttons
        btn_group_layout = QHBoxLayout()
        btn_group_layout.setSpacing(10)
        
        self.btn_gen = QPushButton("Generate Android Project")
        self.btn_gen.setObjectName("btn_gen")
        self.btn_gen.clicked.connect(self.trigger_generation)
        self.btn_gen.setMinimumHeight(40)
        
        self.btn_build = QPushButton("Compile APK")
        self.btn_build.setObjectName("btn_build")
        self.btn_build.clicked.connect(self.trigger_compilation)
        self.btn_build.setMinimumHeight(40)
        
        btn_group_layout.addWidget(self.btn_gen)
        btn_group_layout.addWidget(self.btn_build)
        card_layout.addLayout(btn_group_layout)

        main_layout.addWidget(card_frame, 45)

        # Right panel: scrolling console log
        console_frame = QWidget()
        console_layout = QVBoxLayout(console_frame)
        console_layout.setContentsMargins(0, 0, 0, 0)
        console_layout.setSpacing(8)

        console_layout.addWidget(QLabel("BUILD LOGS & DIAGNOSTICS"))
        
        self.console = QTextEdit()
        self.console.setReadOnly(True)
        console_layout.addWidget(self.console)

        main_layout.addWidget(console_frame, 55)
        
        # Link logging to UI console output
        self.converter.logger = self.write_log
        self.write_log("Web-to-Android Packager UI ready. Select paths and click 'Generate'.")

    def write_log(self, text):
        self.console.append(text)
        # Scroll to bottom
        self.console.moveCursor(QTextCursor.MoveOperation.End)

    def browse_src(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Web App Source Folder")
        if folder:
            self.src_edit.setText(folder)

    def browse_dest(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Target Directory")
        if folder:
            self.dest_edit.setText(folder)

    def get_config(self):
        perms = []
        for p, check in self.perm_checks.items():
            if check.isChecked():
                perms.append(p)
                
        try:
            ver_code = int(self.version_code_edit.text())
        except ValueError:
            ver_code = 1

        return {
            'app_name': self.app_name_edit.text(),
            'package_name': self.package_edit.text(),
            'version_code': ver_code,
            'version_name': self.version_name_edit.text(),
            'orientation': self.orientation_combo.currentText(),
            'permissions': perms
        }

    def trigger_generation(self):
        src = self.src_edit.text().strip()
        dest = self.dest_edit.text().strip()

        if not src or not dest:
            QMessageBox.critical(self, "Error", "Please select both source and destination folders.")
            return

        config = self.get_config()
        try:
            self.converter.convert(src, dest, config)
            QMessageBox.information(self, "Success", "Android Project Generated Successfully!")
        except Exception as e:
            self.write_log(f"\n[ERROR] Generation failed: {e}")
            QMessageBox.critical(self, "Generation Error", str(e))

    def trigger_compilation(self):
        src = self.src_edit.text().strip()
        dest = self.dest_edit.text().strip()

        if not src or not dest:
            QMessageBox.critical(self, "Error", "Please select both source and destination folders.")
            return

        config = self.get_config()
        try:
            self.write_log("Automatically generating project structure before compiling...")
            self.converter.convert(src, dest, config)
        except Exception as e:
            self.write_log(f"\n[ERROR] Generation failed: {e}")
            QMessageBox.critical(self, "Generation Error", f"Failed to generate project structure: {e}")
            return

        self.btn_gen.setEnabled(False)
        self.btn_build.setEnabled(False)

        # Setup worker thread for compiling
        self.worker = ApkBuildWorker(self.converter, dest)
        self.worker.log_signal.connect(self.write_log)
        self.worker.finished_signal.connect(self.handle_compilation_finished)
        self.worker.start()

    def handle_compilation_finished(self, success):
        self.btn_gen.setEnabled(True)
        self.btn_build.setEnabled(True)
        if success:
            QMessageBox.information(self, "Build Success", "APK Compiled Successfully! Check logs for path.")
        else:
            QMessageBox.critical(self, "Build Failed", "Compilation encountered errors. Check build logs.")


def main():
    parser = argparse.ArgumentParser(description="Web-to-Android Project Converter")
    parser.add_argument('--src', help='Source web application path')
    parser.add_argument('--output', help='Output Android project path')
    parser.add_argument('--name', default='Android App', help='Android application name')
    parser.add_argument('--package', default='com.webapp.android', help='Android package ID (e.g. com.webapp.android)')
    parser.add_argument('--version-code', type=int, default=1, help='Version code')
    parser.add_argument('--version-name', default='1.0', help='Version name')
    parser.add_argument('--orientation', default='sensor', choices=['sensor', 'portrait', 'landscape'], help='Screen orientation')
    parser.add_argument('--permissions', default='internet', help='Comma-separated permissions (camera, location, record_audio, storage)')
    parser.add_argument('--compile', action='store_true', help='Build a debug APK with the direct Android toolchain')
    parser.add_argument('--gui', action='store_true', help='Launch graphic UI')

    # If run with no arguments, or explicitly requesting --gui, trigger GUI
    if len(sys.argv) == 1 or '--gui' in sys.argv:
        if not GUI_AVAILABLE:
            print("Error: PyQt6 is not installed on this system.", file=sys.stderr)
            print("To run the graphical user interface, please install it: pip install PyQt6", file=sys.stderr)
            print("Alternatively, run the tool in CLI mode by specifying --src and --output.", file=sys.stderr)
            sys.exit(1)

        app = QApplication(sys.argv)
        converter = AndroidConverter()
        window = ConverterWindow(converter)
        window.show()
        sys.exit(app.exec())

    args = parser.parse_args()

    if not args.src or not args.output:
        parser.print_help()
        sys.exit(1)

    # Format permissions list
    permissions_list = [p.strip().lower() for p in args.permissions.split(',')]

    config = {
        'app_name': args.name,
        'package_name': args.package,
        'version_code': args.version_code,
        'version_name': args.version_name,
        'orientation': args.orientation,
        'permissions': permissions_list
    }

    converter = AndroidConverter()
    try:
        converter.convert(args.src, args.output, config)
        if args.compile:
            converter.compile_apk(args.output)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
