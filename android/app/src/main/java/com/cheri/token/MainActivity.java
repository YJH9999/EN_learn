package com.cheri.token;

import android.graphics.Color;
import android.os.Bundle;
import androidx.core.view.WindowCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // 本地插件：导出文件写「下载」、应用内下载与安装 APK、读取系统栏高度
        registerPlugin(DownloadSaverPlugin.class);
        super.onCreate(savedInstanceState);
        // v3.4.0：边到边（内容铺到状态栏 / 导航栏下面），系统栏透明，
        // 由网页用 --safe-top / --safe-bottom 自己避让，顶部与状态栏自然过渡
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Color.TRANSPARENT);
    }
}
