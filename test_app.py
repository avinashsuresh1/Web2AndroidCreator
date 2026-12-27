import unittest
import os
import shutil
import tempfile
import re
from converter import AndroidConverter

class TestAndroidConverter(unittest.TestCase):
    def setUp(self):
        self.converter = AndroidConverter(logger_callback=self.mock_log)
        self.logs = []
        
        # Create temporary directories for testing
        self.test_dir = tempfile.mkdtemp()
        self.src_dir = os.path.join(self.test_dir, 'web_src')
        self.output_dir = os.path.join(self.test_dir, 'android_out')
        
        os.makedirs(self.src_dir, exist_ok=True)
        
        # Create dummy web files
        with open(os.path.join(self.src_dir, 'index.html'), 'w', encoding='utf-8') as f:
            f.write("<!DOCTYPE html><html><body><h1>Test App</h1></body></html>")
        with open(os.path.join(self.src_dir, 'style.css'), 'w', encoding='utf-8') as f:
            f.write("body { background: #000; }")

    def tearDown(self):
        # Remove temporary directories after test runs
        shutil.rmtree(self.test_dir)

    def mock_log(self, msg):
        self.logs.append(msg)

    def test_sanitize_app_name(self):
        """Verify that sanitize_app_name cleans project name values."""
        name = "My Pomodoro! (2026)"
        clean = self.converter.sanitize_app_name(name)
        self.assertEqual(clean, "MyPomodoro2026")
        
        name_spaces = "Hello World"
        clean_spaces = self.converter.sanitize_app_name(name_spaces)
        self.assertEqual(clean_spaces, "HelloWorld")

    def test_convert_creates_files(self):
        """Verify that conversion process generates correct directory structures."""
        config = {
            'app_name': 'Test Calculator',
            'package_name': 'com.test.calc',
            'version_code': 5,
            'version_name': '2.1.0',
            'orientation': 'portrait',
            'permissions': ['camera', 'location']
        }
        
        self.converter.convert(self.src_dir, self.output_dir, config)
        
        # Verify folders exist
        self.assertTrue(os.path.exists(self.output_dir))
        self.assertTrue(os.path.exists(os.path.join(self.output_dir, 'app')))
        self.assertTrue(os.path.exists(os.path.join(self.output_dir, 'app', 'src', 'main', 'assets')))
        
        # Check Java Main Activity
        java_path = os.path.join(self.output_dir, 'app', 'src', 'main', 'java', 'com', 'test', 'calc', 'MainActivity.java')
        self.assertTrue(os.path.exists(java_path))
        with open(java_path, 'r', encoding='utf-8') as f:
            java_content = f.read()
        self.assertIn("package com.test.calc;", java_content)
        self.assertIn("public class MainActivity extends Activity", java_content)

        # Check AndroidManifest variables
        manifest_path = os.path.join(self.output_dir, 'app', 'src', 'main', 'AndroidManifest.xml')
        self.assertTrue(os.path.exists(manifest_path))
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = f.read()
        self.assertIn('package="com.test.calc"', manifest)
        self.assertIn('android:screenOrientation="portrait"', manifest)
        
        # Check permissions were injected
        self.assertIn('android.permission.CAMERA', manifest)
        self.assertIn('android.permission.ACCESS_FINE_LOCATION', manifest)
        self.assertIn('android.permission.INTERNET', manifest)

        # Check Gradle configuration variables
        gradle_path = os.path.join(self.output_dir, 'app', 'build.gradle')
        self.assertTrue(os.path.exists(gradle_path))
        with open(gradle_path, 'r', encoding='utf-8') as f:
            gradle = f.read()
        self.assertIn('namespace \'com.test.calc\'', gradle)
        self.assertIn('applicationId "com.test.calc"', gradle)
        self.assertIn('versionCode 5', gradle)
        self.assertIn('versionName "2.1.0"', gradle)

        # Check resources variables
        strings_path = os.path.join(self.output_dir, 'app', 'src', 'main', 'res', 'values', 'strings.xml')
        self.assertTrue(os.path.exists(strings_path))
        with open(strings_path, 'r', encoding='utf-8') as f:
            strings = f.read()
        self.assertIn('<string name="app_name">Test Calculator</string>', strings)

        # Verify source assets copied correctly
        copied_html_path = os.path.join(self.output_dir, 'app', 'src', 'main', 'assets', 'index.html')
        self.assertTrue(os.path.exists(copied_html_path))
        with open(copied_html_path, 'r', encoding='utf-8') as f:
            html = f.read()
        self.assertEqual(html, "<!DOCTYPE html><html><body><h1>Test App</h1></body></html>")

    def test_missing_index_html_throws_error(self):
        """Verify that conversion aborts with error if source has no index.html."""
        empty_dir = os.path.join(self.test_dir, 'empty_dir')
        os.makedirs(empty_dir, exist_ok=True)
        
        config = {
            'app_name': 'Fail App',
            'package_name': 'com.test.fail',
            'permissions': []
        }
        
        with self.assertRaises(FileNotFoundError):
            self.converter.convert(empty_dir, self.output_dir, config)

if __name__ == '__main__':
    unittest.main()
