#!/usr/bin/env bash
# =============================================================================
# publish.sh —— 把主工程（背单词工坊）的网页源码同步到本仓库并推送
#
#   bash tools/publish.sh             // 复制 → 提交 → 推送
#   bash tools/publish.sh --no-push   // 只复制 + 提交
#   APP_SRC="/d/other/path" bash tools/publish.sh
#
# 只同步运行所需文件：index.html / app.js / styles.css / sync.js / data / lib / tools
# =============================================================================
set -e

SRC="${APP_SRC:-D:/User Tools/背单词工坊}"
DEST="$(cd "$(dirname "$0")/.." && pwd)"
PUSH=1
[ "$1" = "--no-push" ] && PUSH=0

if [ ! -f "$SRC/app.js" ]; then
  echo "✗ 找不到主工程：$SRC（可用 APP_SRC=... 指定）" >&2
  exit 1
fi

VER="$(grep -oP "const APP_VERSION = '\K[0-9.]+" "$SRC/app.js" | head -1)"
echo "→ 同步 v${VER:-unknown} 到 $DEST"

cp "$SRC/index.html" "$SRC/app.js" "$SRC/styles.css" "$SRC/sync.js" "$SRC/supabase-setup.sql" "$DEST/"
mkdir -p "$DEST/data" "$DEST/lib"
cp "$SRC/data/words.js" "$SRC/data/courses.js" "$SRC/data/exam-corpus.js" "$SRC/data/logo.png" "$SRC/data/icon-source.png" "$DEST/data/" 2>/dev/null || cp "$SRC/data/words.js" "$SRC/data/courses.js" "$SRC/data/exam-corpus.js" "$SRC/data/logo.png" "$DEST/data/"
cp "$SRC/lib/supabase.js" "$SRC/lib/xlsx.full.min.js" "$DEST/lib/"
# 词库维护脚本（抓取 / 构建）与 Excel 词表源文件一并带走，保证数据可复现
cp "$SRC"/tools/*.py "$SRC"/tools/*.sh "$DEST/tools/" 2>/dev/null || true
mkdir -p "$DEST/data/source"
cp "$SRC"/data/source/*.xlsx "$DEST/data/source/" 2>/dev/null || true

# Capacitor 壳工程：android/ 与配置文件一起同步（排除构建产物与本地签名配置）
if [ -d "$SRC/android" ]; then
  tar -C "$SRC" -cf - \
    --exclude=node_modules --exclude=.gradle --exclude=build \
    --exclude='app/build' --exclude='app/src/main/assets/public' \
    --exclude=keystore.properties --exclude=local.properties \
    android package.json capacitor.config.json 2>/dev/null \
    | tar -C "$DEST" -xf -
  echo "→ 已同步 android/ 与 package.json"
fi

# 版本历史表：随 CHANGELOG 自动更新（没装 python 就跳过）
if command -v python >/dev/null 2>&1; then
  python "$DEST/tools/gen-versions.py" "$SRC/app.js" "$DEST/VERSIONS.md" || true
fi

cd "$DEST"
git add -A
if git diff --cached --quiet; then
  echo "→ 没有改动，跳过提交"
else
  git commit -m "release: v${VER:-update}"
  echo "✓ 已提交 v${VER:-update}"
fi

if [ "$PUSH" = "1" ]; then
  echo "→ 推送到 origin/main ..."
  ok=1
  if ! git push -u origin main; then
    echo "→ 代理不通，改用直连重试 ..."
    if ! env -u https_proxy -u HTTPS_PROXY -u http_proxy -u HTTP_PROXY git push -u origin main; then
      ok=0
    fi
  fi
  if [ "$ok" = "1" ]; then
    echo "✓ 已推送"
  else
    # github.com:443 被拦时，git 协议完全走不通；api.github.com 通常还能连，
    # 于是改用 Git Data API 提交同样的内容（按 blob 内容比对，历史分叉也不影响）
    echo "→ git 协议不通，改用 GitHub API 提交 ..."
    if python "$DEST/tools/push-via-api.py"; then
      echo "✓ 已通过 API 提交"
    else
      echo "✗ 提交失败：内容已保存在本地 commit，联网后在终端执行"
      echo "    git push -u origin main   或   python tools/push-via-api.py"
      exit 1
    fi
  fi
fi
