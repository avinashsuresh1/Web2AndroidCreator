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
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.util.Log;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.ValueCallback;
import android.widget.Toast;
import android.content.pm.PackageManager;
import android.os.Build;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.ArrayList;
import java.util.Locale;
import java.util.UUID;
import org.json.JSONObject;

public class MainActivity extends Activity {{

    private static final String APP_ASSET_HOST = "appassets.androidplatform.net";
    private static final boolean ENABLE_TAURI_PROJECT_PICKER = {tauri_project_picker_enabled};
    private static final int WEB_FILE_CHOOSER_REQUEST_CODE = 1002;
    private static final int PROJECT_DIRECTORY_REQUEST_CODE = 1003;
    private WebView webView;
    private final int permissionRequestCode = 1001;
    private PermissionRequest pendingPermissionRequest = null;
    private ValueCallback<Uri[]> pendingFileChooserCallback = null;
    private String pendingProjectCallId = null;
    private String pendingProjectCommand = null;
    private String pendingProjectArgsJson = "{}";

    private static final String ANDROID_PROJECT_BRIDGE_SCRIPT =
            "<script>(function(){{const calls=new Map();let next=1;" +
            "window.__WEB2ANDROID__=window.__WEB2ANDROID__||{{}};" +
            "window.__WEB2ANDROID__.invoke=function(command,args){{return new Promise(function(resolve,reject){{" +
            "const id=String(next++);calls.set(id,{{resolve:resolve,reject:reject}});" +
            "window.__nativeProjectBridge.invoke(id,command,JSON.stringify(args||{{}}));" +
            "}});}};window.__resolveAndroidInvoke=function(id,result,error){{const call=calls.get(id);" +
            "if(!call)return;calls.delete(id);if(error){{const ex=new Error(error.message||'Android operation failed');" +
            "ex.name=error.name||'Error';call.reject(ex);}}else{{call.resolve(JSON.parse(result));}}}};" +
            "}})();</script>";

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);

        webView = new WebView(this);
        webView.clearCache(true);
        if (ENABLE_TAURI_PROJECT_PICKER) {{
            webView.addJavascriptInterface(new AndroidProjectBridge(), "__nativeProjectBridge");
        }}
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
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> filePathCallback,
                    FileChooserParams fileChooserParams) {{
                if (pendingFileChooserCallback != null) {{
                    pendingFileChooserCallback.onReceiveValue(null);
                }}
                pendingFileChooserCallback = filePathCallback;
                try {{
                    Intent intent = fileChooserParams.createIntent();
                    startActivityForResult(intent, WEB_FILE_CHOOSER_REQUEST_CODE);
                    return true;
                }} catch (Exception e) {{
                    pendingFileChooserCallback = null;
                    filePathCallback.onReceiveValue(null);
                    Log.e("WebViewFilePicker", "Unable to open Android file picker", e);
                    return false;
                }}
            }}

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
            if (ENABLE_TAURI_PROJECT_PICKER && "index.html".equals(path)) {{
                String html = new String(readAll(getAssets().open(path)), StandardCharsets.UTF_8);
                int headEnd = html.toLowerCase(Locale.ROOT).indexOf("</head>");
                if (headEnd >= 0) {{
                    html = html.substring(0, headEnd) + ANDROID_PROJECT_BRIDGE_SCRIPT + html.substring(headEnd);
                }} else {{
                    html = ANDROID_PROJECT_BRIDGE_SCRIPT + html;
                }}
                return new WebResourceResponse(
                        getMimeType(path), "UTF-8", new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8)));
            }}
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

    private byte[] readAll(InputStream input) throws IOException {{
        try (InputStream stream = input; ByteArrayOutputStream output = new ByteArrayOutputStream()) {{
            byte[] buffer = new byte[8192];
            int count;
            while ((count = stream.read(buffer)) != -1) {{
                output.write(buffer, 0, count);
            }}
            return output.toByteArray();
        }}
    }}

    private final class AndroidProjectBridge {{
        @JavascriptInterface
        public void invoke(String requestId, String command, String argsJson) {{
            if ("open_project_directory".equals(command) || "create_new_project_directory".equals(command)) {{
                runOnUiThread(new Runnable() {{
                    @Override public void run() {{ openProjectDirectory(requestId, command, argsJson); }}
                }});
            }} else if ("save_project_directory".equals(command)
                    || "rename_file".equals(command) || "delete_file".equals(command)) {{
                runOnUiThread(new Runnable() {{
                    @Override public void run() {{ handleProjectMutation(requestId, command, argsJson); }}
                }});
            }} else {{
                rejectProjectCall(requestId, "Error", "Unsupported Android command: " + command);
            }}
        }}
    }}

    private void openProjectDirectory(String requestId, String command, String argsJson) {{
        if (pendingProjectCallId != null) {{
            rejectProjectCall(pendingProjectCallId, "AbortError", "A project folder request was replaced.");
        }}
        pendingProjectCallId = requestId;
        pendingProjectCommand = command;
        pendingProjectArgsJson = argsJson == null ? "{{}}" : argsJson;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        try {{
            startActivityForResult(intent, PROJECT_DIRECTORY_REQUEST_CODE);
        }} catch (Exception e) {{
            pendingProjectCallId = null;
            rejectProjectCall(requestId, "Error", "Unable to open Android folder picker: " + e.getMessage());
        }}
    }}

    private JSONObject readProjectDirectory(Uri treeUri) throws Exception {{
        JSONObject files = new JSONObject();
        String rootDocumentId = DocumentsContract.getTreeDocumentId(treeUri);
        readProjectFiles(treeUri, rootDocumentId, "", files);
        JSONObject result = new JSONObject();
        result.put("path", treeUri.toString());
        result.put("files", files);
        return result;
    }}

    private void handleProjectMutation(String requestId, String command, String argsJson) {{
        try {{
            JSONObject args = new JSONObject(argsJson == null ? "{{}}" : argsJson);
            Uri treeUri = Uri.parse(args.optString("path", ""));
            if (treeUri.toString().length() == 0) {{
                rejectProjectCall(requestId, "Error", "No project folder is selected.");
                return;
            }}
            if ("save_project_directory".equals(command)) {{
                writeProjectFiles(treeUri, args.getJSONObject("files"));
            }} else if ("delete_file".equals(command)) {{
                deleteProjectFile(treeUri, args.optString("relPath", ""));
            }} else if ("rename_file".equals(command)) {{
                renameProjectFile(treeUri, args.optString("oldRel", ""), args.optString("newRel", ""));
            }}
            resolveProjectCall(requestId, "null");
        }} catch (Exception e) {{
            rejectProjectCall(requestId, "Error", "Unable to update the project folder: " + e.getMessage());
        }}
    }}

    private String documentDisplayName(Uri documentUri) throws Exception {{
        try (Cursor cursor = getContentResolver().query(documentUri,
                new String[] {{ DocumentsContract.Document.COLUMN_DISPLAY_NAME }}, null, null, null)) {{
            if (cursor == null || !cursor.moveToFirst()) return null;
            return cursor.getString(cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DISPLAY_NAME));
        }}
    }}

    private String mimeTypeForFilename(String filename) {{
        int dot = filename.lastIndexOf('.');
        if (dot < 0 || dot == filename.length() - 1) return "application/octet-stream";
        String extension = filename.substring(dot + 1).toLowerCase(Locale.ROOT);
        String mimeType = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension);
        if (mimeType != null) return mimeType;
        if ("yaml".equals(extension) || "yml".equals(extension)) return "application/yaml";
        if ("toml".equals(extension)) return "application/toml";
        return "application/octet-stream";
    }}

    private boolean isReadableTextFile(String filename, String mimeType) {{
        if (mimeType != null) {{
            String lowerMimeType = mimeType.toLowerCase(Locale.ROOT);
            if (lowerMimeType.startsWith("text/") || "application/json".equals(lowerMimeType)
                    || "application/yaml".equals(lowerMimeType) || "application/toml".equals(lowerMimeType)
                    || "application/xml".equals(lowerMimeType)
                    || "application/javascript".equals(lowerMimeType) || "image/svg+xml".equals(lowerMimeType)
                    || lowerMimeType.endsWith("+json") || lowerMimeType.endsWith("+xml")) return true;
        }}
        int dot = filename.lastIndexOf('.');
        if (dot < 0 || dot == filename.length() - 1) return false;
        String extension = filename.substring(dot + 1).toLowerCase(Locale.ROOT);
        return "yaml".equals(extension) || "yml".equals(extension) || "txt".equals(extension)
                || "md".equals(extension) || "markdown".equals(extension) || "csv".equals(extension)
                || "tsv".equals(extension) || "json".equals(extension)
                || "xml".equals(extension) || "html".equals(extension) || "htm".equals(extension)
                || "js".equals(extension) || "mjs".equals(extension) || "cjs".equals(extension)
                || "css".equals(extension) || "ts".equals(extension) || "tsx".equals(extension)
                || "jsx".equals(extension) || "svg".equals(extension) || "toml".equals(extension)
                || "ini".equals(extension) || "cfg".equals(extension) || "conf".equals(extension)
                || "properties".equals(extension) || "env".equals(extension) || "log".equals(extension)
                || "sh".equals(extension) || "py".equals(extension) || "rs".equals(extension)
                || "java".equals(extension) || "kt".equals(extension) || "c".equals(extension)
                || "cpp".equals(extension) || "h".equals(extension) || "sql".equals(extension);
    }}

    private Uri findProjectChild(Uri treeUri, Uri parentUri, String name) throws Exception {{
        String parentId = parentUri.equals(treeUri)
                ? DocumentsContract.getTreeDocumentId(treeUri)
                : DocumentsContract.getDocumentId(parentUri);
        Uri childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, parentId);
        String[] columns = {{
                DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                DocumentsContract.Document.COLUMN_DISPLAY_NAME
        }};
        try (Cursor cursor = getContentResolver().query(childrenUri, columns, null, null, null)) {{
            if (cursor == null) return null;
            int idColumn = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DOCUMENT_ID);
            int nameColumn = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DISPLAY_NAME);
            while (cursor.moveToNext()) {{
                String childName = cursor.getString(nameColumn);
                Uri childUri = DocumentsContract.buildDocumentUriUsingTree(treeUri, cursor.getString(idColumn));
                if (name.equals(childName)) return childUri;
            }}
        }}
        return null;
    }}

    private Uri documentUriForParent(Uri treeUri, Uri parentUri) {{
        if (parentUri.equals(treeUri)) {{
            return DocumentsContract.buildDocumentUriUsingTree(
                    treeUri, DocumentsContract.getTreeDocumentId(treeUri));
        }}
        return parentUri;
    }}

    private Uri createProjectDocument(Uri treeUri, Uri parentUri, String filename) throws Exception {{
        Uri created = DocumentsContract.createDocument(
                getContentResolver(), documentUriForParent(treeUri, parentUri), mimeTypeForFilename(filename), filename);
        if (created == null) throw new IOException("Unable to create " + filename);
        Uri documentUri = DocumentsContract.buildDocumentUriUsingTree(treeUri, DocumentsContract.getDocumentId(created));
        String actualName = documentDisplayName(documentUri);
        if (filename.equals(actualName)) return documentUri;

        Uri renamed = null;
        try {{
            renamed = DocumentsContract.renameDocument(getContentResolver(), documentUri, filename);
        }} catch (Exception ignored) {{
        }}
        if (renamed != null) {{
            documentUri = DocumentsContract.buildDocumentUriUsingTree(treeUri, DocumentsContract.getDocumentId(renamed));
        }}
        actualName = documentDisplayName(documentUri);
        if (filename.equals(actualName)) return documentUri;

        DocumentsContract.deleteDocument(getContentResolver(), documentUri);
        throw new IOException("Android created '" + actualName + "' instead of '" + filename + "'.");
    }}

    private Uri ensureProjectDirectory(Uri treeUri, Uri parentUri, String name) throws Exception {{
        Uri existing = findProjectChild(treeUri, parentUri, name);
        if (existing != null) return existing;
        Uri created = DocumentsContract.createDocument(
                getContentResolver(), documentUriForParent(treeUri, parentUri),
                DocumentsContract.Document.MIME_TYPE_DIR, name);
        if (created == null) throw new IOException("Unable to create folder " + name);
        return DocumentsContract.buildDocumentUriUsingTree(treeUri, DocumentsContract.getDocumentId(created));
    }}

    private String[] splitProjectPath(String relativePath) throws IOException {{
        if (relativePath == null) throw new IOException("Invalid project file path.");
        String normalized = relativePath.replace('\\\\', '/');
        String[] rawParts = normalized.split("/");
        ArrayList<String> parts = new ArrayList<>();
        for (String part : rawParts) {{
            if (part.length() == 0 || ".".equals(part)) continue;
            if ("..".equals(part)) throw new IOException("Invalid project file path.");
            parts.add(part);
        }}
        if (parts.isEmpty()) throw new IOException("Invalid project file path.");
        return parts.toArray(new String[0]);
    }}

    private String joinParentPath(String[] parts) {{
        StringBuilder parent = new StringBuilder();
        for (int i = 0; i < parts.length - 1; i++) {{
            if (parent.length() > 0) parent.append('/');
            parent.append(parts[i]);
        }}
        return parent.toString();
    }}

    private Uri findProjectParent(Uri treeUri, String[] parts, boolean createMissing) throws Exception {{
        Uri parentUri = treeUri;
        for (int i = 0; i < parts.length - 1; i++) {{
            if (createMissing) {{
                parentUri = ensureProjectDirectory(treeUri, parentUri, parts[i]);
            }} else {{
                parentUri = findProjectChild(treeUri, parentUri, parts[i]);
                if (parentUri == null) return null;
            }}
        }}
        return parentUri;
    }}

    private boolean hasChildWithNameIgnoreCase(Uri treeUri, Uri parentUri, String name) throws Exception {{
        String parentId = parentUri.equals(treeUri)
                ? DocumentsContract.getTreeDocumentId(treeUri)
                : DocumentsContract.getDocumentId(parentUri);
        Uri childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, parentId);
        String[] columns = {{ DocumentsContract.Document.COLUMN_DISPLAY_NAME }};
        try (Cursor cursor = getContentResolver().query(childrenUri, columns, null, null, null)) {{
            if (cursor == null) return false;
            int nameColumn = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DISPLAY_NAME);
            while (cursor.moveToNext()) {{
                String childName = cursor.getString(nameColumn);
                if (childName != null && name.equalsIgnoreCase(childName)) return true;
            }}
        }}
        return false;
    }}

    private boolean isDirectoryDocument(Uri documentUri) {{
        String[] columns = {{
                DocumentsContract.Document.COLUMN_MIME_TYPE,
                DocumentsContract.Document.COLUMN_FLAGS
        }};
        try (Cursor cursor = getContentResolver().query(documentUri, columns, null, null, null)) {{
            if (cursor == null || !cursor.moveToFirst()) return false;
            int mimeColumn = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_MIME_TYPE);
            int flagsColumn = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_FLAGS);
            String mimeType = mimeColumn >= 0 && !cursor.isNull(mimeColumn) ? cursor.getString(mimeColumn) : null;
            int flags = flagsColumn >= 0 && !cursor.isNull(flagsColumn) ? cursor.getInt(flagsColumn) : 0;
            return DocumentsContract.Document.MIME_TYPE_DIR.equals(mimeType)
                    || (flags & DocumentsContract.Document.FLAG_DIR_SUPPORTS_CREATE) != 0;
        }} catch (Exception ignored) {{
            return false;
        }}
    }}

    private Uri findProjectFile(Uri treeUri, String relativePath) throws Exception {{
        String[] parts;
        try {{
            parts = splitProjectPath(relativePath);
        }} catch (IOException ignored) {{
            return null;
        }}
        Uri parentUri = findProjectParent(treeUri, parts, false);
        if (parentUri == null) return null;
        return findProjectChild(treeUri, parentUri, parts[parts.length - 1]);
    }}

    private void writeProjectFileBytes(Uri treeUri, String relativePath, byte[] bytes) throws Exception {{
        String[] parts = splitProjectPath(relativePath);
        Uri parentUri = findProjectParent(treeUri, parts, true);
        String filename = parts[parts.length - 1];
        Uri existing = findProjectChild(treeUri, parentUri, filename);
        Uri documentUri = existing;
        if (documentUri == null) {{
            documentUri = createProjectDocument(treeUri, parentUri, filename);
        }}
        try (java.io.OutputStream output = getContentResolver().openOutputStream(documentUri, "wt")) {{
            if (output == null) throw new IOException("Unable to write " + filename);
            output.write(bytes);
        }}
    }}

    private void writeProjectFile(Uri treeUri, String relativePath, String content) throws Exception {{
        writeProjectFileBytes(treeUri, relativePath, content.getBytes(StandardCharsets.UTF_8));
    }}

    private void writeProjectFiles(Uri treeUri, JSONObject files) throws Exception {{
        java.util.Iterator<String> paths = files.keys();
        while (paths.hasNext()) {{
            String relativePath = paths.next();
            writeProjectFile(treeUri, relativePath, files.optString(relativePath, ""));
        }}
    }}

    private void deleteProjectFile(Uri treeUri, String relativePath) throws Exception {{
        Uri fileUri = findProjectFile(treeUri, relativePath);
        if (fileUri != null && !DocumentsContract.deleteDocument(getContentResolver(), fileUri)) {{
            throw new IOException("Unable to delete " + relativePath);
        }}
    }}

    private String createTempRenameName(Uri treeUri, Uri parentUri, String targetName) throws Exception {{
        int dot = targetName.lastIndexOf('.');
        String ext = dot > 0 ? targetName.substring(dot) : "";
        for (int attempt = 0; attempt < 20; attempt++) {{
            String candidate = "ren_" + UUID.randomUUID().toString().replace("-", "").substring(0, 8) + ext;
            if (!hasChildWithNameIgnoreCase(treeUri, parentUri, candidate)) {{
                return candidate;
            }}
        }}
        throw new IOException("Unable to create a temporary name for " + targetName);
    }}

    private Uri tryRenameDocument(Uri treeUri, Uri documentUri, String targetName) {{
        try {{
            Uri renamed = DocumentsContract.renameDocument(getContentResolver(), documentUri, targetName);
            if (renamed == null) return null;
            return DocumentsContract.buildDocumentUriUsingTree(treeUri, DocumentsContract.getDocumentId(renamed));
        }} catch (Exception ignored) {{
            return null;
        }}
    }}

    private boolean renameDocumentInPlace(Uri treeUri, Uri parentUri, Uri oldUri, String oldName,
            String newName, boolean isCaseOnlyRename) throws Exception {{
        Uri renamedUri = tryRenameDocument(treeUri, oldUri, newName);
        if (renamedUri != null) {{
            String actualName = documentDisplayName(renamedUri);
            if (newName.equals(actualName)) return true;
            Uri restoredUri = tryRenameDocument(treeUri, renamedUri, oldName);
            if (!isCaseOnlyRename) return false;
            oldUri = restoredUri != null ? restoredUri : renamedUri;
        }}

        if (!isCaseOnlyRename) return false;

        String tempName = createTempRenameName(treeUri, parentUri, newName);
        Uri tempUri = tryRenameDocument(treeUri, oldUri, tempName);
        if (tempUri == null) return false;

        Uri finalUri = tryRenameDocument(treeUri, tempUri, newName);
        if (finalUri != null && newName.equals(documentDisplayName(finalUri))) {{
            return true;
        }}
        tryRenameDocument(treeUri, finalUri != null ? finalUri : tempUri, oldName);
        return false;
    }}

    private void copyAndDeleteProjectFile(Uri treeUri, Uri oldUri, String oldPath,
            Uri newParentUri, String newName) throws Exception {{
        byte[] bytes;
        try (InputStream input = getContentResolver().openInputStream(oldUri)) {{
            if (input == null) throw new IOException("Unable to read " + oldPath);
            bytes = readAll(input);
        }}
        Uri targetUri = createProjectDocument(treeUri, newParentUri, newName);
        try (java.io.OutputStream output = getContentResolver().openOutputStream(targetUri, "wt")) {{
            if (output == null) throw new IOException("Unable to write " + newName);
            output.write(bytes);
        }} catch (Exception e) {{
            try {{
                DocumentsContract.deleteDocument(getContentResolver(), targetUri);
            }} catch (Exception ignored) {{
            }}
            throw e;
        }}
        if (!DocumentsContract.deleteDocument(getContentResolver(), oldUri)) {{
            throw new IOException("Unable to delete " + oldPath + " after renaming.");
        }}
    }}

    private void renameProjectFile(Uri treeUri, String oldPath, String newPath) throws Exception {{
        String[] oldParts = splitProjectPath(oldPath);
        String[] newParts = splitProjectPath(newPath);
        String oldParentPath = joinParentPath(oldParts);
        String newParentPath = joinParentPath(newParts);
        String oldName = oldParts[oldParts.length - 1];
        String newName = newParts[newParts.length - 1];

        Uri oldParentUri = findProjectParent(treeUri, oldParts, false);
        Uri oldUri = oldParentUri == null ? null : findProjectChild(treeUri, oldParentUri, oldName);
        if (oldUri == null) throw new IOException("File not found: " + oldPath);

        if (oldParentPath.equals(newParentPath) && oldName.equals(newName)) return;

        boolean isDirectory = isDirectoryDocument(oldUri);
        if (oldParentPath.equals(newParentPath)) {{
            boolean isCaseOnlyRename = oldName.equalsIgnoreCase(newName);
            if (!isCaseOnlyRename && findProjectChild(treeUri, oldParentUri, newName) != null) {{
                throw new IOException("A file already exists at " + newPath);
            }}
            if (renameDocumentInPlace(treeUri, oldParentUri, oldUri, oldName, newName, isCaseOnlyRename)) {{
                return;
            }}
            if (isDirectory) {{
                throw new IOException("Unable to rename folder " + oldPath + " to " + newPath);
            }}
            if (isCaseOnlyRename) {{
                throw new IOException("Unable to rename " + oldPath + " to " + newPath);
            }}
            copyAndDeleteProjectFile(treeUri, oldUri, oldPath, oldParentUri, newName);
            return;
        }}

        if (isDirectory) {{
            throw new IOException("Moving folders is not supported: " + oldPath);
        }}
        Uri existingParentUri = findProjectParent(treeUri, newParts, false);
        if (existingParentUri != null && findProjectChild(treeUri, existingParentUri, newName) != null) {{
            throw new IOException("A file already exists at " + newPath);
        }}
        Uri newParentUri = existingParentUri != null
                ? existingParentUri
                : findProjectParent(treeUri, newParts, true);
        copyAndDeleteProjectFile(treeUri, oldUri, oldPath, newParentUri, newName);
    }}

    private JSONObject createProjectDirectory(Uri parentTreeUri, JSONObject defaultFiles) throws Exception {{
        Uri parentUri = DocumentsContract.buildDocumentUriUsingTree(
                parentTreeUri, DocumentsContract.getTreeDocumentId(parentTreeUri));
        String folderName = "New Project";
        int suffix = 2;
        while (findProjectChild(parentTreeUri, parentUri, folderName) != null) {{
            folderName = "MusicDL Project " + suffix++;
        }}
        Uri created = DocumentsContract.createDocument(
                getContentResolver(), parentUri, DocumentsContract.Document.MIME_TYPE_DIR, folderName);
        if (created == null) throw new IOException("Unable to create a project folder.");
        Uri projectTreeUri = DocumentsContract.buildTreeDocumentUri(
                created.getAuthority(), DocumentsContract.getDocumentId(created));
        writeProjectFiles(projectTreeUri, defaultFiles);
        JSONObject result = new JSONObject();
        result.put("path", projectTreeUri.toString());
        result.put("files", defaultFiles);
        return result;
    }}

    private void readProjectFiles(Uri treeUri, String parentDocumentId, String parentPath,
            JSONObject files) throws Exception {{
        Uri childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, parentDocumentId);
        String[] columns = {{
                DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE,
                DocumentsContract.Document.COLUMN_FLAGS
        }};
        ArrayList<String> documentIds = new ArrayList<>();
        ArrayList<String> names = new ArrayList<>();
        ArrayList<String> mimeTypes = new ArrayList<>();
        ArrayList<Integer> documentFlags = new ArrayList<>();
        Cursor childCursor = getContentResolver().query(childrenUri, columns, null, null, null);
        if (childCursor == null) return;
        try (Cursor cursor = childCursor) {{
            int idColumn = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DOCUMENT_ID);
            int nameColumn = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DISPLAY_NAME);
            int mimeColumn = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_MIME_TYPE);
            int flagsColumn = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_FLAGS);
            while (cursor.moveToNext()) {{
                documentIds.add(cursor.getString(idColumn));
                names.add(cursor.getString(nameColumn));
                mimeTypes.add(mimeColumn >= 0 && !cursor.isNull(mimeColumn) ? cursor.getString(mimeColumn) : null);
                documentFlags.add(flagsColumn >= 0 && !cursor.isNull(flagsColumn) ? cursor.getInt(flagsColumn) : 0);
            }}
        }}

        // Finish reading the current directory before querying its children. Some SAF
        // providers cannot keep a parent cursor open while a nested query is running.
        for (int i = 0; i < documentIds.size(); i++) {{
            String documentId = documentIds.get(i);
            String name = names.get(i);
            String mimeType = mimeTypes.get(i);
            int flags = documentFlags.get(i);
            if (documentId == null || name == null || name.length() == 0) continue;
            String relativePath = parentPath.length() == 0 ? name : parentPath + "/" + name;
            boolean isDirectory = DocumentsContract.Document.MIME_TYPE_DIR.equals(mimeType)
                    || (flags & DocumentsContract.Document.FLAG_DIR_SUPPORTS_CREATE) != 0;
            boolean isTextFile = isReadableTextFile(name, mimeType);
            if (isDirectory || (!isTextFile && hasChildDocuments(treeUri, documentId))) {{
                readProjectFiles(treeUri, documentId, relativePath, files);
                continue;
            }}

            if (!isTextFile) continue;
            Uri documentUri = DocumentsContract.buildDocumentUriUsingTree(treeUri, documentId);
            try (InputStream input = getContentResolver().openInputStream(documentUri)) {{
                if (input != null) {{
                    files.put(relativePath, new String(readAll(input), StandardCharsets.UTF_8));
                }}
            }}
        }}
    }}

    private boolean hasChildDocuments(Uri treeUri, String documentId) {{
        Uri childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, documentId);
        try (Cursor cursor = getContentResolver().query(childrenUri,
                new String[] {{ DocumentsContract.Document.COLUMN_DOCUMENT_ID }}, null, null, null)) {{
            return cursor != null && cursor.moveToFirst();
        }} catch (Exception ignored) {{
            return false;
        }}
    }}

    private void resolveProjectCall(String requestId, String resultJson) {{
        String script = "window.__resolveAndroidInvoke(" + JSONObject.quote(requestId) + ","
                + JSONObject.quote(resultJson) + ",null);";
        runOnUiThread(new Runnable() {{
            @Override public void run() {{ webView.evaluateJavascript(script, null); }}
        }});
    }}

    private void rejectProjectCall(String requestId, String errorName, String message) {{
        if (requestId == null) return;
        JSONObject error = new JSONObject();
        try {{
            error.put("name", errorName);
            error.put("message", message);
        }} catch (Exception ignored) {{
        }}
        String script = "window.__resolveAndroidInvoke(" + JSONObject.quote(requestId) + ",null," + error + ");";
        runOnUiThread(new Runnable() {{
            @Override public void run() {{ webView.evaluateJavascript(script, null); }}
        }});
    }}

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {{
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == WEB_FILE_CHOOSER_REQUEST_CODE) {{
            ValueCallback<Uri[]> callback = pendingFileChooserCallback;
            pendingFileChooserCallback = null;
            if (callback != null) {{
                Uri[] results = null;
                if (resultCode == RESULT_OK && data != null) {{
                    if (data.getClipData() != null) {{
                        int count = data.getClipData().getItemCount();
                        results = new Uri[count];
                        for (int i = 0; i < count; i++) results[i] = data.getClipData().getItemAt(i).getUri();
                    }} else if (data.getData() != null) {{
                        results = new Uri[] {{ data.getData() }};
                    }}
                }}
                callback.onReceiveValue(results);
            }}
            return;
        }}
        if (requestCode == PROJECT_DIRECTORY_REQUEST_CODE) {{
            String requestId = pendingProjectCallId;
            String command = pendingProjectCommand;
            String argsJson = pendingProjectArgsJson;
            pendingProjectCallId = null;
            pendingProjectCommand = null;
            pendingProjectArgsJson = "{{}}";
            if (requestId == null) return;
            if (resultCode != RESULT_OK || data == null || data.getData() == null) {{
                rejectProjectCall(requestId, "AbortError", "Folder selection was canceled.");
                return;
            }}
            Uri treeUri = data.getData();
            int takeFlags = data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            try {{
                getContentResolver().takePersistableUriPermission(treeUri, takeFlags);
                JSONObject project;
                if ("create_new_project_directory".equals(command)) {{
                    JSONObject args = new JSONObject(argsJson);
                    project = createProjectDirectory(treeUri, args.getJSONObject("defaultFiles"));
                }} else {{
                    project = readProjectDirectory(treeUri);
                }}
                resolveProjectCall(requestId, project.toString());
            }} catch (Exception e) {{
                rejectProjectCall(requestId, "Error", "Unable to read the selected project folder: " + e.getMessage());
            }}
        }}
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
