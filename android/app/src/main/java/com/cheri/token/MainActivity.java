package com.cheri.token;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // 本地插件：导出文件写「下载」、应用内下载与安装 APK
        registerPlugin(DownloadSaverPlugin.class);
        super.onCreate(savedInstanceState);
        // v3.4.1：撤回 v3.4.0 的边到边方案 —— WebView 不再铺到状态栏/导航栏下面，
        // 正文从系统栏下方开始；状态栏底色由 JS 按主题写成页面同色，
        // 顶端与正文在任何设备上都不会堆叠（也不依赖 insets 是否测得准）
    }
}
