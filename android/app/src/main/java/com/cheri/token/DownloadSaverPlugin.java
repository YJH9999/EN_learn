package com.cheri.token;

import android.Manifest;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Build;
import android.graphics.Color;
import android.os.Environment;
import android.view.View;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Base64;
import androidx.core.content.FileProvider;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * 应用内需要的三个原生能力（网页版没有、也不会用到）：
 *   saveBase64   —— 把导出的文件 / 分享图直接写进系统「下载」目录（Android 10+ 走 MediaStore，无需存储权限）
 *   downloadApk  —— 带进度事件的安装包下载（自己跟随重定向、带浏览器 UA、校验 PK 头）
 *   installApk   —— 交给系统安装器；没授权「安装未知应用」时跳系统设置并告诉 JS 先授权
 *   getInsets    —— v3.4.0：返回系统栏高度（dp），让网页把内容顶出状态栏 / 底栏
 */
@CapacitorPlugin(
    name = "DownloadSaver",
    permissions = {
        @Permission(alias = "storage", strings = { Manifest.permission.WRITE_EXTERNAL_STORAGE })
    }
)
public class DownloadSaverPlugin extends Plugin {

    private static final String APK_MIME = "application/vnd.android.package-archive";

    // ---------------------------------------------------------------- 保存文件
    @PluginMethod
    public void saveBase64(PluginCall call) {
        if (call.getString("data") == null) {
            call.reject("缺少 data");
            return;
        }
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q
                && getPermissionState("storage") != com.getcapacitor.PermissionState.GRANTED) {
            requestPermissionForAlias("storage", call, "storageCallback");
            return;
        }
        doSave(call);
    }

    @PermissionCallback
    private void storageCallback(PluginCall call) {
        if (getPermissionState("storage") == com.getcapacitor.PermissionState.GRANTED) {
            doSave(call);
        } else {
            call.reject("没有存储权限，无法保存到下载目录");
        }
    }

    private void doSave(PluginCall call) {
        try {
            String name = call.getString("name", "token-" + System.currentTimeMillis());
            String mime = call.getString("mime", "application/octet-stream");
            byte[] bytes = Base64.decode(call.getString("data"), Base64.DEFAULT);
            Uri uri = writeToDownloads(name, mime, bytes);
            JSObject ret = new JSObject();
            ret.put("uri", uri != null ? uri.toString() : "");
            ret.put("name", name);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("保存失败：" + e.getMessage());
        }
    }

    private Uri writeToDownloads(String name, String mime, byte[] bytes) throws IOException {
        Context ctx = getContext();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ContentResolver cr = ctx.getContentResolver();
            ContentValues cv = new ContentValues();
            cv.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
            cv.put(MediaStore.MediaColumns.MIME_TYPE, mime);
            cv.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
            cv.put(MediaStore.MediaColumns.IS_PENDING, 1);
            Uri item = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
            if (item == null) throw new IOException("无法在下载目录创建文件");
            try (OutputStream os = cr.openOutputStream(item)) {
                if (os == null) throw new IOException("无法写入下载目录");
                os.write(bytes);
            }
            cv.clear();
            cv.put(MediaStore.MediaColumns.IS_PENDING, 0);
            cr.update(item, cv, null, null);
            return item;
        }
        File dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
        if (!dir.exists() && !dir.mkdirs()) throw new IOException("下载目录不可用");
        File f = new File(dir, name);
        try (FileOutputStream fos = new FileOutputStream(f)) {
            fos.write(bytes);
        }
        MediaScannerConnection.scanFile(ctx, new String[] { f.getAbsolutePath() }, new String[] { mime }, null);
        return Uri.fromFile(f);
    }

    // ---------------------------------------------------------------- 下载安装包
    @PluginMethod
    public void downloadApk(PluginCall call) {
        final String url = call.getString("url");
        final String rawName = call.getString("path", "Token-update.apk");
        if (url == null) {
            call.reject("缺少 url");
            return;
        }
        final String fileName = rawName.replaceAll(".*/", "");
        new Thread(() -> {
            HttpURLConnection conn = null;
            try {
                File dir = new File(getContext().getCacheDir(), "updates");
                if (!dir.exists() && !dir.mkdirs()) throw new IOException("缓存目录不可用");
                File out = new File(dir, fileName);
                if (out.exists() && !out.delete()) throw new IOException("无法覆盖旧安装包");

                String current = url;
                for (int hop = 0; hop < 8; hop++) {
                    HttpURLConnection c = (HttpURLConnection) new URL(current).openConnection();
                    c.setInstanceFollowRedirects(false);
                    c.setConnectTimeout(15000);
                    c.setReadTimeout(60000);
                    c.setRequestProperty("User-Agent",
                        "Mozilla/5.0 (Linux; Android " + Build.VERSION.RELEASE + "; TokenApp) AppleWebKit/537.36 Chrome/124.0 Mobile Safari/537.36");
                    c.setRequestProperty("Accept", "*/*");
                    c.connect();
                    conn = c;
                    int code = c.getResponseCode();
                    if (code >= 300 && code < 400) {
                        String loc = c.getHeaderField("Location");
                        c.disconnect();
                        conn = null;
                        if (loc == null) throw new IOException("重定向缺少 Location");
                        current = loc.startsWith("http") ? loc : new URL(new URL(current), loc).toString();
                        continue;
                    }
                    if (code != 200) throw new IOException("HTTP " + code);

                    long total = c.getContentLengthLong();
                    long got = 0, lastTick = 0;
                    try (InputStream is = c.getInputStream(); FileOutputStream fos = new FileOutputStream(out)) {
                        byte[] buf = new byte[64 * 1024];
                        int n;
                        while ((n = is.read(buf)) > 0) {
                            fos.write(buf, 0, n);
                            got += n;
                            long now = System.currentTimeMillis();
                            if (now - lastTick > 60) {
                                lastTick = now;
                                JSObject p = new JSObject();
                                p.put("bytes", got);
                                p.put("contentLength", total);
                                notifyListeners("progress", p);
                            }
                        }
                    }
                    if (got < 1024) throw new IOException("文件太小，疑似被拦截");
                    if (!isApk(out)) throw new IOException("下载到的不是安装包");
                    JSObject ret = new JSObject();
                    ret.put("path", out.getAbsolutePath());
                    ret.put("size", out.length());
                    call.resolve(ret);
                    return;
                }
                throw new IOException("重定向次数过多");
            } catch (Exception e) {
                call.reject("下载失败：" + (e.getMessage() == null ? e.toString() : e.getMessage()));
            } finally {
                if (conn != null) conn.disconnect();
            }
        }, "token-apk-download").start();
    }

    private boolean isApk(File f) {
        try (InputStream is = new java.io.FileInputStream(f)) {
            int a = is.read(), b = is.read();
            return a == 'P' && b == 'K';
        } catch (IOException e) {
            return false;
        }
    }

    // ---------------------------------------------------------------- 系统栏高度
    /**
     * v3.4.0：边到边模式下，网页铺满整屏，需要自己避让状态栏与导航栏。
     * WebView 里 env(safe-area-inset-*) 在 Android 上恒为 0，所以由原生把实测高度给 JS。
     * 返回单位是 dp（= CSS px），JS 直接写进 --safe-top / --safe-bottom。
     */
    @PluginMethod
    public void getInsets(PluginCall call) {
        float density = getContext().getResources().getDisplayMetrics().density;
        int top = 0, bottom = 0;
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                android.view.WindowInsets ins = getActivity().getWindow().getDecorView().getRootWindowInsets();
                if (ins != null) {
                    android.graphics.Insets bars = ins.getInsets(android.view.WindowInsets.Type.systemBars());
                    top = bars.top;
                    bottom = bars.bottom;
                }
            }
            if (top == 0) top = dimenPx("status_bar_height");
            if (bottom == 0) bottom = dimenPx("navigation_bar_height");
        } catch (Exception e) {
            // 拿不到就用 0，网页端会退回 env() 与默认留白
        }
        JSObject ret = new JSObject();
        ret.put("top", Math.round(top / density));
        ret.put("bottom", Math.round(bottom / density));
        call.resolve(ret);
    }

    private int dimenPx(String name) {
        int id = getContext().getResources().getIdentifier(name, "dimen", "android");
        return id > 0 ? getContext().getResources().getDimensionPixelSize(id) : 0;
    }

    // ---------------------------------------------------------------- 调起安装
    @PluginMethod
    public void installApk(PluginCall call) {
        String path = call.getString("path");
        if (path == null || path.isEmpty()) {
            call.reject("缺少 path");
            return;
        }
        Context ctx = getContext();
        try {
            Uri apkUri;
            if (path.startsWith("content://") || path.startsWith("file://")) {
                apkUri = Uri.parse(path);
            } else {
                File f = new File(path);
                if (!f.exists()) {
                    call.reject("安装包不存在：" + path);
                    return;
                }
                if (!isApk(f)) {
                    call.reject("文件不是有效的安装包");
                    return;
                }
                apkUri = FileProvider.getUriForFile(ctx, ctx.getPackageName() + ".fileprovider", f);
            }

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                    && !ctx.getPackageManager().canRequestPackageInstalls()) {
                Intent settingsIntent = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + ctx.getPackageName()));
                settingsIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(settingsIntent);
                JSObject ret = new JSObject();
                ret.put("needPermission", true);
                call.resolve(ret);
                return;
            }

            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(apkUri, APK_MIME);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            ctx.startActivity(intent);
            JSObject ret = new JSObject();
            ret.put("needPermission", false);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("调起安装失败：" + e.getMessage());
        }
    }

    /**
     * v3.4.5：设置系统栏 padding 区背景色（状态栏 / 手势条露出的区域）。
     * Android 15+ 强制边到边后，setStatusBarColor 失效，这片区域显示的是
     * content 根视图的背景 —— JS 按主题传入页面同色即可无缝衔接。
     */
    @PluginMethod
    public void setBarColor(PluginCall call) {
        String color = call.getString("color", "#FFFFFF");
        getActivity().runOnUiThread(() -> {
            try {
                View content = getActivity().findViewById(android.R.id.content);
                content.setBackgroundColor(Color.parseColor(color));
            } catch (Exception ignored) { }
            call.resolve();
        });
    }
}
