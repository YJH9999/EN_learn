package com.cheri.token;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // 本地插件：导出文件写「下载」、应用内下载与安装 APK
        registerPlugin(DownloadSaverPlugin.class);
        super.onCreate(savedInstanceState);
    }
}
