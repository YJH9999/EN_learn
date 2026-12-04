package com.cheri.token;

import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // 本地插件：导出文件写「下载」、应用内下载与安装 APK
        registerPlugin(DownloadSaverPlugin.class);
        super.onCreate(savedInstanceState);
        // v3.4.5：targetSdk 35 在 Android 15+ 设备上强制边到边（系统行为，XML 关不掉），
        // WebView 会铺到状态栏 / 手势条下面 → 正文与系统栏重叠。
        // 修法：把系统栏 inset 转成 content 根视图的 padding，正文永远从系统栏下方开始；
        // padding 区背景色由 JS 按主题调 DownloadSaverPlugin.setBarColor 同步。
        View content = findViewById(android.R.id.content);
        ViewCompat.setOnApplyWindowInsetsListener(content, (v, insets) -> {
            Insets bars = insets.getInsets(
                    WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        // padding 区默认白底（JS 主题就绪后按深浅色改写）
        content.setBackgroundColor(Color.WHITE);
    }
}
