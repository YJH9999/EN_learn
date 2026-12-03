#!/usr/bin/env bash
# =============================================================================
# release.sh —— 一条命令走完发版：打包 APK → 同步网页源码 → 提交推送 → 上传 Release
#
#   bash tools/release.sh              # 打包 + 推送 + 上传 APK
#   bash tools/release.sh --no-apk     # 只同步网页版（跳过 Android 打包）
#   bash tools/release.sh --no-push    # 打包 + 本地提交，不推送、不上传
#   bash tools/release.sh --force      # 同版本 APK 已存在时覆盖上传
#
# 版本号唯一来源是 app.js 的 APP_VERSION：脚本会自动把它写进
# android/app/build.gradle（versionName + versionCode）和 APK 文件名。
# =============================================================================
set -e

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"

# 编辑目录与发布目录是两个：这里写代码，发布目录是 git 仓库。
# 在仓库里直接跑本脚本时（HERE 就是仓库），就原地发布。
REPO_DIR="${REPO_DIR:-E:/github/yjh9999/EN_learn}"
if [ -d "$REPO_DIR/.git" ]; then :; else REPO_DIR="$HERE"; fi

WITH_APK=1
PUSH=1
FORCE=""
for arg in "$@"; do
  case "$arg" in
    --no-apk) WITH_APK=0 ;;
    --no-push) PUSH=0 ;;
    --force) FORCE="--force" ;;
    *) echo "未知参数：$arg" >&2; exit 1 ;;
  esac
done

VER="$(grep -o "const APP_VERSION = '[0-9.]*'" app.js | head -1 | sed "s/.*'\([0-9.]*\)'/\1/")"
[ -z "$VER" ] && { echo "✗ 读不到 app.js 里的 APP_VERSION" >&2; exit 1; }
VCODE="$(python -c "
v='$VER'.split('.')
print(int(v[0])*10000 + int(v[1])*100 + int(v[2]))
")"
echo "→ 版本 v$VER（versionCode $VCODE）"

# ---------------------------------------------------------------- 1. Android
if [ "$WITH_APK" = "1" ]; then
  export JAVA_HOME="${JAVA_HOME:-$HERE/../_toolchain/jdk-21.0.13.1+2}"
  export ANDROID_SDK_ROOT="${ANDROID_SDK_ROOT:-$HERE/../_toolchain/android-sdk}"
  [ -x "$JAVA_HOME/bin/java" ] || { echo "✗ 找不到 JDK：$JAVA_HOME（可用 JAVA_HOME=... 指定）" >&2; exit 1; }
  [ -d "$ANDROID_SDK_ROOT/platforms" ] || { echo "✗ 找不到 Android SDK：$ANDROID_SDK_ROOT" >&2; exit 1; }

  # 版本号同步进 Gradle（唯一来源是 app.js）
  python - "$VER" "$VCODE" <<'PY'
import re, sys
ver, code = sys.argv[1], sys.argv[2]
p = 'android/app/build.gradle'
s = open(p, encoding='utf-8').read()
s = re.sub(r'versionCode \d+', 'versionCode ' + code, s, count=1)
s = re.sub(r'versionName "[^"]*"', 'versionName "%s"' % ver, s, count=1)
open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('  · build.gradle → %s / %s' % (ver, code))
PY

  node tools/prepare-web.mjs
  # 关键：把 build/web 同步进 android/app/src/main/assets/public
  # （以前漏了这一步，Gradle 会沿用上一次 cap copy 的旧网页资源，打出来的包是旧界面）
  if [ -x node_modules/.bin/cap ]; then
    node_modules/.bin/cap copy android >/dev/null || { echo "✗ cap copy 失败" >&2; exit 1; }
  else
    npx --no-install cap copy android >/dev/null || { echo "✗ cap copy 失败（先 npm install）" >&2; exit 1; }
  fi
  echo "  · 网页资源已同步进 android 工程"
  echo "→ 打包 APK（首次会下载依赖，之后约 1–2 分钟）…"
  ( cd android && ./gradlew.bat --no-daemon assembleRelease -q )
  mkdir -p release
  cp "android/app/build/outputs/apk/release/Token-v$VER.apk" "release/Token-v$VER.apk"
  echo "✓ 安装包：release/Token-v$VER.apk（$(du -h "release/Token-v$VER.apk" | cut -f1)）"
fi

# ---------------------------------------------------------------- 2. 网页版
if [ "$REPO_DIR" = "$HERE" ]; then
  APP_SRC="$HERE" bash tools/publish.sh --no-push
else
  # 先把最新的发布脚本带过去，再让仓库那边的脚本把源码拉过来
  cp tools/publish.sh "$REPO_DIR/tools/publish.sh"
  APP_SRC="$HERE" bash "$REPO_DIR/tools/publish.sh" --no-push
  mkdir -p "$REPO_DIR/release"
  [ "$WITH_APK" = "1" ] && cp "release/Token-v$VER.apk" "$REPO_DIR/release/"
fi
cd "$REPO_DIR"

# ---------------------------------------------------------------- 3. 推送
if [ "$PUSH" = "1" ]; then
  echo "→ 推送到 origin/main …"
  # 这个网络下 git 走代理会 502，直连反而通
  if ! env -u https_proxy -u HTTPS_PROXY -u http_proxy -u HTTP_PROXY git push -u origin main 2>/dev/null; then
    echo "→ 直连失败，改用 GitHub API 提交 …"
    python tools/push-via-api.py --sync-local || { echo "✗ 推送失败" >&2; exit 1; }
  fi

  if [ "$WITH_APK" = "1" ]; then
    # 令牌：优先 GITHUB_TOKEN，其次由 git 凭据管理器取出（本机已登录过就不用再配）
    TOKEN="${GITHUB_TOKEN:-}"
    if [ -z "$TOKEN" ]; then
      TOKEN="$(printf 'protocol=https\nhost=github.com\n\n' | GIT_TERMINAL_PROMPT=0 git credential fill 2>/dev/null \
        | sed -n 's/^password=//p')"
    fi
    if [ -z "$TOKEN" ]; then
      echo "✗ 拿不到 GitHub 令牌：设置 GITHUB_TOKEN 或先 git 登录一次" >&2
      exit 1
    fi
    APK_DIR="$REPO_DIR/release" GITHUB_TOKEN="$TOKEN" bash tools/upload-releases.sh $FORCE
  fi
else
  echo "· 已跳过推送与上传（--no-push）"
fi

echo "✓ 完成：v$VER"
