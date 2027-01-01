import unittest
import os
import shutil
import subprocess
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


class TestSafRenameBehavior(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.src_dir = os.path.join(self.test_dir, 'web_src')
        self.output_dir = os.path.join(self.test_dir, 'android_out')
        self.harness_dir = os.path.join(self.test_dir, 'java_harness')
        os.makedirs(self.src_dir, exist_ok=True)
        os.makedirs(self.harness_dir, exist_ok=True)

        with open(os.path.join(self.src_dir, 'index.html'), 'w', encoding='utf-8') as f:
            f.write("<!DOCTYPE html><html><head></head><body><script>window.__TAURI_INTERNALS__.invoke('open_project_directory')</script></body></html>")

        converter = AndroidConverter(logger_callback=lambda msg: None)
        converter.convert(self.src_dir, self.output_dir, {
            'app_name': 'Rename Test',
            'package_name': 'com.test.rename',
            'permissions': []
        })

        java_path = os.path.join(
            self.output_dir, 'app', 'src', 'main', 'java', 'com', 'test', 'rename', 'MainActivity.java'
        )
        with open(java_path, 'r', encoding='utf-8') as f:
            self.main_activity_java = f.read()

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def _extract_method_block(self, start_marker, end_marker):
        start = self.main_activity_java.index(start_marker)
        end = self.main_activity_java.index(end_marker, start)
        return self.main_activity_java[start:end]

    def _write_file(self, rel_path, content):
        full_path = os.path.join(self.harness_dir, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def test_generated_main_activity_has_no_template_brace_artifacts(self):
        saf_block = self._extract_method_block(
            "    private String documentDisplayName(",
            "    private JSONObject createProjectDirectory("
        )
        self.assertNotIn("{{", saf_block)
        self.assertNotIn("}}", saf_block)
        self.assertIn("import java.util.UUID;", self.main_activity_java)
        self.assertIn("DocumentsContract.renameDocument", self.main_activity_java)

    def test_saf_rename_project_file_behaviors(self):
        if shutil.which("javac") is None or shutil.which("java") is None:
            self.skipTest("JDK javac/java not available on PATH")

        read_all_block = self._extract_method_block(
            "    private byte[] readAll(",
            "    private final class AndroidProjectBridge"
        )
        saf_block = self._extract_method_block(
            "    private String documentDisplayName(",
            "    private JSONObject createProjectDirectory("
        )

        self._write_file("android/net/Uri.java", """
package android.net;
import java.util.Objects;
public class Uri {
    private final String value;
    private Uri(String value) { this.value = value; }
    public static Uri parse(String value) { return new Uri(value); }
    public String getAuthority() { return "com.android.externalstorage.documents"; }
    @Override public String toString() { return value; }
    @Override public boolean equals(Object o) { return o instanceof Uri && Objects.equals(value, ((Uri) o).value); }
    @Override public int hashCode() { return Objects.hash(value); }
}
""")

        self._write_file("android/database/Cursor.java", """
package android.database;
import java.io.Closeable;
import java.util.List;
import java.util.Map;
public class Cursor implements Closeable {
    private final String[] columns;
    private final List<Object[]> rows;
    private int index = -1;
    public Cursor(String[] columns, List<Object[]> rows) { this.columns = columns; this.rows = rows; }
    public boolean moveToNext() { index++; return index < rows.size(); }
    public boolean moveToFirst() { index = 0; return !rows.isEmpty(); }
    public int getColumnIndex(String name) {
        for (int i = 0; i < columns.length; i++) if (columns[i].equals(name)) return i;
        return -1;
    }
    public int getColumnIndexOrThrow(String name) {
        int i = getColumnIndex(name);
        if (i < 0) throw new IllegalArgumentException("Missing column: " + name);
        return i;
    }
    public boolean isNull(int columnIndex) { return rows.get(index)[columnIndex] == null; }
    public String getString(int columnIndex) { return (String) rows.get(index)[columnIndex]; }
    public int getInt(int columnIndex) { return (Integer) rows.get(index)[columnIndex]; }
    @Override public void close() {}
}
""")

        self._write_file("android/webkit/MimeTypeMap.java", """
package android.webkit;
import java.util.HashMap;
import java.util.Map;
public class MimeTypeMap {
    private static final MimeTypeMap SINGLETON = new MimeTypeMap();
    private final Map<String, String> map = new HashMap<>();
    private MimeTypeMap() {
        map.put("txt", "text/plain");
        map.put("yaml", "application/yaml");
        map.put("yml", "application/yaml");
        map.put("json", "application/json");
    }
    public static MimeTypeMap getSingleton() { return SINGLETON; }
    public String getMimeTypeFromExtension(String ext) { return map.get(ext); }
}
""")

        self._write_file("org/json/JSONObject.java", """
package org.json;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
public class JSONObject {
    private final Map<String, Object> data = new LinkedHashMap<>();
    public Iterator<String> keys() { return data.keySet().iterator(); }
    public String optString(String key, String fallback) {
        Object v = data.get(key);
        return v == null ? fallback : v.toString();
    }
}
""")

        self._write_file("android/content/ContentResolver.java", """
package android.content;
import android.database.Cursor;
import android.net.Uri;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.*;

public class ContentResolver {
    public static class Node {
        public String id;
        public String parentId;
        public String name;
        public String mimeType;
        public int flags;
        public byte[] bytes = new byte[0];
        public boolean isDir() { return "vnd.android.document/directory".equals(mimeType); }
    }

    public final Map<String, Node> nodes = new LinkedHashMap<>();
    public boolean caseInsensitive = true;
    public boolean failRenameWithUnsupported = false;
    public boolean failDelete = false;
    public boolean mangleFirstRename = false;
    public boolean mangleCreateExtension = false;
    public int renameCalls = 0;
    public int createCalls = 0;
    public int deleteCalls = 0;
    private int nextId = 1;

    public ContentResolver() {
        Node root = new Node();
        root.id = "root";
        root.parentId = null;
        root.name = "Project";
        root.mimeType = "vnd.android.document/directory";
        root.flags = 8;
        nodes.put(root.id, root);
    }

    public Node addNode(String parentId, String name, String mimeType, byte[] bytes) {
        Node n = new Node();
        n.id = parentId.equals("root") ? name : parentId + "/" + name;
        if (nodes.containsKey(n.id)) n.id = n.id + "_" + (nextId++);
        n.parentId = parentId;
        n.name = name;
        n.mimeType = mimeType;
        n.flags = "vnd.android.document/directory".equals(mimeType) ? 8 : 0;
        if (bytes != null) n.bytes = Arrays.copyOf(bytes, bytes.length);
        nodes.put(n.id, n);
        return n;
    }

    public Node findChildByName(String parentId, String name, boolean ignoreCase) {
        for (Node n : nodes.values()) {
            if (Objects.equals(parentId, n.parentId)) {
                if (ignoreCase ? n.name.equalsIgnoreCase(name) : n.name.equals(name)) return n;
            }
        }
        return null;
    }

    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        String s = uri.toString();
        List<Object[]> rows = new ArrayList<>();
        if (s.contains("/children/")) {
            String parentId = s.substring(s.indexOf("/children/") + "/children/".length());
            for (Node n : nodes.values()) {
                if (Objects.equals(parentId, n.parentId)) rows.add(rowFor(n, projection));
            }
        } else {
            String docId = s.substring(s.indexOf("/document/") + "/document/".length());
            Node n = nodes.get(docId);
            if (n != null) rows.add(rowFor(n, projection));
        }
        return new Cursor(projection, rows);
    }

    private Object[] rowFor(Node n, String[] projection) {
        Object[] row = new Object[projection.length];
        for (int i = 0; i < projection.length; i++) {
            switch (projection[i]) {
                case "document_id": row[i] = n.id; break;
                case "_display_name": row[i] = n.name; break;
                case "mime_type": row[i] = n.mimeType; break;
                case "flags": row[i] = n.flags; break;
                default: row[i] = null; break;
            }
        }
        return row;
    }

    public InputStream openInputStream(Uri uri) throws IOException {
        String docId = uri.toString().substring(uri.toString().indexOf("/document/") + "/document/".length());
        Node n = nodes.get(docId);
        if (n == null || n.isDir()) throw new IOException("Cannot read " + docId);
        return new ByteArrayInputStream(n.bytes);
    }

    public OutputStream openOutputStream(Uri uri, String mode) throws IOException {
        String docId = uri.toString().substring(uri.toString().indexOf("/document/") + "/document/".length());
        Node n = nodes.get(docId);
        if (n == null || n.isDir()) throw new IOException("Cannot write " + docId);
        return new ByteArrayOutputStream() {
            @Override public void close() throws IOException {
                n.bytes = toByteArray();
            }
        };
    }

    public Uri createDocument(String parentId, String mimeType, String displayName) {
        createCalls++;
        String actualName = displayName;
        if (mangleCreateExtension && displayName.endsWith(".yaml")) {
            actualName = displayName + ".txt";
        }
        if (findChildByName(parentId, actualName, caseInsensitive) != null) {
            actualName = actualName + " (1)";
        }
        Node created = addNode(parentId, actualName, mimeType, new byte[0]);
        return Uri.parse("content://tree/root/document/" + created.id);
    }

    public Uri renameDocument(String docId, String displayName) {
        renameCalls++;
        if (failRenameWithUnsupported) throw new UnsupportedOperationException("Rename unsupported");
        Node n = nodes.get(docId);
        if (n == null) throw new IllegalStateException("Missing " + docId);
        if (mangleFirstRename) {
            mangleFirstRename = false;
            displayName = displayName + " (1)";
        }
        Node existing = findChildByName(n.parentId, displayName, caseInsensitive);
        if (existing != null) {
            throw new IllegalStateException("Already exists " + displayName);
        }
        nodes.remove(docId);
        n.id = n.parentId.equals("root") ? displayName : n.parentId + "/" + displayName;
        n.name = displayName;
        nodes.put(n.id, n);
        return Uri.parse("content://tree/root/document/" + n.id);
    }

    public boolean deleteDocument(String docId) {
        deleteCalls++;
        if (failDelete) return false;
        return nodes.remove(docId) != null;
    }
}
""")

        self._write_file("android/provider/DocumentsContract.java", """
package android.provider;
import android.content.ContentResolver;
import android.net.Uri;
public class DocumentsContract {
    public static class Document {
        public static final String COLUMN_DOCUMENT_ID = "document_id";
        public static final String COLUMN_DISPLAY_NAME = "_display_name";
        public static final String COLUMN_MIME_TYPE = "mime_type";
        public static final String COLUMN_FLAGS = "flags";
        public static final String MIME_TYPE_DIR = "vnd.android.document/directory";
        public static final int FLAG_DIR_SUPPORTS_CREATE = 8;
    }
    public static String getTreeDocumentId(Uri treeUri) { return "root"; }
    public static String getDocumentId(Uri uri) {
        String s = uri.toString();
        return s.substring(s.indexOf("/document/") + "/document/".length());
    }
    public static Uri buildChildDocumentsUriUsingTree(Uri treeUri, String parentId) {
        return Uri.parse("content://tree/root/children/" + parentId);
    }
    public static Uri buildDocumentUriUsingTree(Uri treeUri, String docId) {
        return Uri.parse("content://tree/root/document/" + docId);
    }
    public static Uri createDocument(ContentResolver r, Uri parent, String mimeType, String displayName) {
        return r.createDocument(getDocumentId(parent), mimeType, displayName);
    }
    public static Uri renameDocument(ContentResolver r, Uri docUri, String displayName) {
        return r.renameDocument(getDocumentId(docUri), displayName);
    }
    public static boolean deleteDocument(ContentResolver r, Uri docUri) {
        return r.deleteDocument(getDocumentId(docUri));
    }
}
""")

        self._write_file("TestMainActivity.java", f"""
import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.webkit.MimeTypeMap;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Locale;
import java.util.UUID;
import org.json.JSONObject;

public class TestMainActivity {{
    private final ContentResolver resolver = new ContentResolver();
    private ContentResolver getContentResolver() {{ return resolver; }}

{read_all_block}
{saf_block}

    private static void assertTrue(boolean cond, String msg) {{
        if (!cond) throw new AssertionError(msg);
    }}

    private static void assertThrows(RunnableWithException r, String msg) {{
        try {{
            r.run();
        }} catch (Exception expected) {{
            return;
        }}
        throw new AssertionError("Expected exception: " + msg);
    }}

    interface RunnableWithException {{ void run() throws Exception; }}

    public static void main(String[] args) throws Exception {{
        Uri tree = Uri.parse("content://tree/root");

        // 1. Same-directory rename uses DocumentsContract.renameDocument (no create/delete)
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.addNode("root", "song.yaml", "application/yaml", "title: hi".getBytes(StandardCharsets.UTF_8));
            app.renameProjectFile(tree, "song.yaml", "track.yaml");
            assertTrue(app.resolver.findChildByName("root", "song.yaml", false) == null, "old file should be gone");
            assertTrue(app.resolver.findChildByName("root", "track.yaml", false) != null, "new file should exist");
            assertTrue(new String(app.resolver.findChildByName("root", "track.yaml", false).bytes, StandardCharsets.UTF_8).equals("title: hi"), "content preserved");
            assertTrue(app.resolver.renameCalls == 1 && app.resolver.createCalls == 0 && app.resolver.deleteCalls == 0, "should rename in place");
        }}

        // 2. Extension change (.yaml -> .yml) renames in place without MIME mangling
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.addNode("root", "config.yaml", "application/yaml", "a: 1".getBytes(StandardCharsets.UTF_8));
            app.renameProjectFile(tree, "config.yaml", "config.yml");
            assertTrue(app.resolver.findChildByName("root", "config.yml", false) != null, ".yml should exist");
            assertTrue(app.resolver.createCalls == 0, "should not call createDocument");
        }}

        // 3. Case-only rename on case-insensitive storage succeeds via two-step temp rename
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.caseInsensitive = true;
            app.resolver.addNode("root", "song.yaml", "application/yaml", "case".getBytes(StandardCharsets.UTF_8));
            app.renameProjectFile(tree, "song.yaml", "Song.yaml");
            assertTrue(app.resolver.findChildByName("root", "song.yaml", false) == null, "lowercase gone");
            assertTrue(app.resolver.findChildByName("root", "Song.yaml", false) != null, "capitalized exists");
            assertTrue(app.resolver.renameCalls == 3, "direct try + temp + final rename");
            assertTrue(app.resolver.createCalls == 0 && app.resolver.deleteCalls == 0, "should remain in-place");
        }}

        // 4. Provider mangles display name during rename -> rolls back and falls back to copy+delete
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.mangleFirstRename = true;
            app.resolver.addNode("root", "draft.yaml", "application/yaml", "data".getBytes(StandardCharsets.UTF_8));
            app.renameProjectFile(tree, "draft.yaml", "final.yaml");
            assertTrue(app.resolver.findChildByName("root", "draft.yaml", false) == null, "old removed");
            assertTrue(app.resolver.findChildByName("root", "final.yaml", false) != null, "exact target exists");
            assertTrue(app.resolver.findChildByName("root", "final.yaml (1)", false) == null, "mangled copy not left behind");
        }}

        // 5. UnsupportedOperationException on rename falls back to raw-byte copy+delete preserving binary bytes
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.failRenameWithUnsupported = true;
            byte[] bin = new byte[] {{ 0x00, (byte) 0xFF, (byte) 0x80, (byte) 0xFE, 0x42 }};
            app.resolver.addNode("root", "art.bin", "application/octet-stream", bin);
            app.renameProjectFile(tree, "art.bin", "cover.bin");
            assertTrue(app.resolver.findChildByName("root", "art.bin", false) == null, "old binary gone");
            assertTrue(Arrays.equals(app.resolver.findChildByName("root", "cover.bin", false).bytes, bin), "binary bytes preserved");
        }}

        // 6. Same-path rename (including normalized ./ prefix) is a safe no-op
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.addNode("root", "keep.yaml", "application/yaml", "safe".getBytes(StandardCharsets.UTF_8));
            app.renameProjectFile(tree, "keep.yaml", "keep.yaml");
            app.renameProjectFile(tree, "./keep.yaml", "/keep.yaml");
            assertTrue(app.resolver.findChildByName("root", "keep.yaml", false) != null, "file must not be deleted");
            assertTrue(app.resolver.deleteCalls == 0, "no delete on no-op");
        }}

        // 7. Missing source file throws instead of silently succeeding
        {{
            TestMainActivity app = new TestMainActivity();
            assertThrows(() -> app.renameProjectFile(tree, "missing.yaml", "new.yaml"), "missing source");
        }}

        // 8. Existing target collision throws and preserves both files
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.addNode("root", "a.yaml", "application/yaml", "A".getBytes(StandardCharsets.UTF_8));
            app.resolver.addNode("root", "b.yaml", "application/yaml", "B".getBytes(StandardCharsets.UTF_8));
            assertThrows(() -> app.renameProjectFile(tree, "a.yaml", "b.yaml"), "collision");
            assertTrue(new String(app.resolver.findChildByName("root", "a.yaml", false).bytes, StandardCharsets.UTF_8).equals("A"), "a intact");
            assertTrue(new String(app.resolver.findChildByName("root", "b.yaml", false).bytes, StandardCharsets.UTF_8).equals("B"), "b intact");
        }}

        // 9. Cross-directory move + rename preserves binary bytes and creates target folder
        {{
            TestMainActivity app = new TestMainActivity();
            byte[] bin = new byte[] {{ (byte) 0x89, 0x50, 0x4E, 0x47, (byte) 0xFF, 0x00 }};
            ContentResolver.Node dir1 = app.resolver.addNode("root", "dir1", DocumentsContract.Document.MIME_TYPE_DIR, null);
            app.resolver.addNode(dir1.id, "a.bin", "application/octet-stream", bin);
            app.renameProjectFile(tree, "dir1\\\\a.bin", "dir2/b.bin");
            assertTrue(app.resolver.findChildByName(dir1.id, "a.bin", false) == null, "old removed");
            ContentResolver.Node dir2 = app.resolver.findChildByName("root", "dir2", false);
            assertTrue(dir2 != null, "dir2 created");
            assertTrue(Arrays.equals(app.resolver.findChildByName(dir2.id, "b.bin", false).bytes, bin), "binary bytes preserved on move");
        }}

        // 10. Cross-directory move reports delete failure
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.failDelete = true;
            app.resolver.addNode("root", "a.yaml", "application/yaml", "A".getBytes(StandardCharsets.UTF_8));
            assertThrows(() -> app.renameProjectFile(tree, "a.yaml", "sub/a.yaml"), "delete failure");
        }}

        // 11. Path traversal rejected
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.addNode("root", "a.yaml", "application/yaml", "A".getBytes(StandardCharsets.UTF_8));
            assertThrows(() -> app.renameProjectFile(tree, "a.yaml", "../escape.yaml"), "traversal");
        }}

        // 12. Same-directory folder rename succeeds; cross-directory folder move rejected
        {{
            TestMainActivity app = new TestMainActivity();
            app.resolver.addNode("root", "albums", DocumentsContract.Document.MIME_TYPE_DIR, null);
            app.renameProjectFile(tree, "albums", "playlists");
            assertTrue(app.resolver.findChildByName("root", "playlists", false) != null, "folder renamed");
            assertThrows(() -> app.renameProjectFile(tree, "playlists", "nested/playlists"), "folder move unsupported");
        }}

        System.out.println("ALL_SAF_RENAME_TESTS_PASSED");
    }}
}}
""")

        java_files = []
        for root, _, files in os.walk(self.harness_dir):
            for name in files:
                if name.endswith(".java"):
                    java_files.append(os.path.join(root, name))

        compile_proc = subprocess.run(
            ["javac", "-d", self.harness_dir] + java_files,
            capture_output=True, text=True
        )
        self.assertEqual(
            compile_proc.returncode, 0,
            f"javac failed:\nSTDOUT:\n{compile_proc.stdout}\nSTDERR:\n{compile_proc.stderr}"
        )

        run_proc = subprocess.run(
            ["java", "-cp", self.harness_dir, "TestMainActivity"],
            capture_output=True, text=True
        )
        self.assertEqual(
            run_proc.returncode, 0,
            f"java test failed:\nSTDOUT:\n{run_proc.stdout}\nSTDERR:\n{run_proc.stderr}"
        )
        self.assertIn("ALL_SAF_RENAME_TESTS_PASSED", run_proc.stdout)


if __name__ == '__main__':
    unittest.main()
