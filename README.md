# Token · 背单词工坊（网页版）

一个纯前端的背单词工作台：内置 CET-4/6、考研等词库，支持学习卡片（艾宾浩斯复习）、速记、课程单元背诵、测验、词库管理与学习统计；数据默认存在浏览器本地，登录后可云端同步。

v3.3.2 起，四级 / 六级 / 考研三本词书接入了[懒笔记 · 英语真题站](https://english-exam.lazynote.cn/)的真题语料：每个词能查到它在历年真题里出现过多少句（考频）、CEFR 难度，以及带出处、中文翻译和语境解析的真题例句。

- 网页版地址：直接在浏览器打开 `index.html`（或本地起一个静态服务器，见下）
- Android 安装包：见 [Releases](https://github.com/YJH9999/EN_learn/releases)
- 历史版本清单：[VERSIONS.md](VERSIONS.md)

## 本地运行

```bash
# 任选一种静态服务器（不要用 file:// 打开，fetch data/*.js 与本地存储行为会不一致）
python -m http.server 8080
# 然后浏览器访问 http://127.0.0.1:8080/index.html
```

## 目录结构

```
/index.html            单页应用骨架（所有视图都在这一份 HTML 里）
/app.js                全部业务逻辑（词库、复习算法、渲染、设置、同步钩子）
/styles.css            全部样式（含移动端 / 平板断点、深浅色主题）
/sync.js               云端账户与同步（Supabase 客户端封装，可选）
/supabase-setup.sql    云端建表脚本（token_sync 表 + 行级安全策略）
/data/words.js         内置词库（含考研、四级词汇表 690 词）
/data/exam-corpus.js   真题语料（考频 / CEFR / 音标 / 真题例句），只供学习与词库读取
/data/courses.js       课程（教材单元）数据
/lib/supabase.js       Supabase JS SDK（UMD 版，本地引入，不走 CDN）
/lib/xlsx.full.min.js  Excel 导入解析
/tools/                维护脚本（同步源码、发布到 GitHub、抓取与构建词库数据）
```

## 词库与真题语料（v3.3.2）

| 词书 | 词数 | 来源 |
| --- | --- | --- |
| 大学英语四级 | 4926 | kajweb/dict 考纲词表 + 真题站四级高频词 382 个 |
| 大学英语六级 | 7057 | kajweb/dict 考纲词表 + 真题站六级高频词 395 个 |
| 考研英语 | 1199 | 真题站考研高频词表 |
| 四级词汇表（690 词） | 690 | 仓库同目录的《四级词汇表》Excel |
| 专四 / 专八 / 雅思 / 托福 | — | kajweb/dict 考纲词表 |

真题语料单独放在 `data/exam-corpus.js`（`window.EXAM_CORPUS`），按词条存：

```js
"account": {
  i: "ə.ˈkaʊnt",                       // 音标
  c: "A2",                             // CEFR 难度
  fb: { cet4: 61, cet6: 93, kaoyan: 42 },   // 各考试的考频（出现过的真题句数）
  tb: { cet4: 61, cet6: 93, kaoyan: 42 },   // 命中的真题句总数
  d: [["长篇阅读（信息匹配）", 21], ...],     // 题型分布（Top 3）
  x: [["英文原句", "中文翻译", "本句释义", "出处", "语境解析"], ...]
}
```

- **只在「学习」卡片与「词库」里用**：学习卡背面是「真题档案」，词库表有「考频」列；速记页不读这份数据（速记只求快）
- 考频口径跟着当前词书走：四级词书显示四级考频，六级显示六级，考研显示考研；自建/合并词书按「当前词书 → 四级 → 六级 → 考研」回退

### 重新抓取 / 重建数据

```bash
python tools/fetch-exam-vocab.py                # 抓四级/六级/考研词表与例句 → data/exam-vocab-*.json
python tools/fetch-exam-vocab.py cet4 --ex=3    # 只抓四级，每词最多 3 条例句
python tools/build-v332-data.py                 # 清洗 + 合并，生成 data/words.js 与 data/exam-corpus.js
```

`build` 脚本会顺手做格式统一：去多余空格、中文标点前空格、括号内空格、音标里的 `(for v.)` 注释，
词性之间统一用 `｜` 分段，例句译文补句末标点，语境解析截断在句末标点上。

## 合并词库（v3.3.2）

设置 → 词书管理 → 合并词库：勾选两本以上词书，按词去重后生成一本新词书，重复的词自动取更全的音标、释义、例句。

- **保留原词库**（默认）：原词书仍在列表里
- **不保留**：自建词书直接删除，内置词书只是收进「已隐藏」，可在同一页「恢复」

## 云端同步（可选）

不登录也能完全离线使用。想启用同步：

1. 在 [Supabase](https://supabase.com) 新建项目，SQL Editor 里执行 `supabase-setup.sql`；
2. Authentication → 关闭 Confirm email（否则注册后要先去邮箱点确认链接）；
3. 想让「忘记密码」的验证码邮件带 6 位数字，需在 Authentication → Emails 的 Magic Link 模板里加上 `{{ .Token }}`；
4. 把项目 URL 与 publishable key 填进 `sync.js` 顶部的 `SUPABASE_URL` / `SUPABASE_KEY`。

同步策略：本机有改动则合并后上传，云端更新且本机干净则拉取覆盖，两端都有数据时首次登录可三选一（云端 / 合并 / 本机）。

## 同步源码到本仓库

网页源码以 `D:\User Tools\背单词工坊` 为主工程，本仓库是它的发布副本。更新流程：

```bash
bash tools/publish.sh            # 复制 → 提交 → 推送（一条命令走完）
bash tools/publish.sh --no-push  # 只复制 + 提交，稍后自己推送
```

`tools/publish.sh` 只同步真正运行需要的文件（`index.html` / `app.js` / `styles.css` / `sync.js` / `data/` / `lib/`），不会带上 `node_modules`、`release/`、教材照片等无关内容。

## 应用内更新（v3.2.2+）

安装包不再需要在电脑上手动传：App 里直接检查并升级。

- **自动检查**：原生端启动 4 秒后静默请求 `https://api.github.com/repos/YJH9999/EN_learn/releases/latest`，与新版本号比对；有更新才弹层，不打扰使用
- **手动检查**：设置 → 关于 → 检查更新
- **升级方式**：弹层显示版本号、更新说明与安装包大小 → 「立即更新」→ App 内下载（带进度条）→ 下载完直接调起系统安装界面，覆盖安装不影响学习记录
- **首次可能跳系统授权**：Android 需允许「安装未知应用」，跳到设置页授权后返回点「继续安装」即可，安装包已缓存不会重下
- **回退**：网页版或原生能力不可用时，自动改为打开下载页
- 「以后再说」只对当前这个版本生效，下次启动有新版本仍会提示

> 只有把新版本上传为 Release、且 tag 形如 `v3.2.3`，App 才能识别到——发版顺序必须是「构建 APK → 上传 Release」。

## 自己打包 APK（v3.3.2 起）

仓库现在是「网页版 + Capacitor 壳」一套源码：`android/` 是标准 Capacitor 工程，
`tools/prepare-web.mjs` 会把根目录的网页文件复制到 `build/web`，再 `cap sync` 进 APK。

```bash
bash tools/release.sh              # 打包 APK → 同步网页源码 → 推送 → 建 Release 上传安装包
bash tools/release.sh --no-apk     # 只发网页版
bash tools/release.sh --no-push    # 只打包 + 本地提交
bash tools/release.sh --force      # 同版本安装包已存在时覆盖上传
```

- **版本号只有一个来源**：`app.js` 的 `APP_VERSION`。脚本自动写进 `android/app/build.gradle`
  （`versionName` 与 `versionCode = 主×10000 + 次×100 + 修订`，v3.3.2 → 30302）
- 本机工具链（不进仓库）：`../_toolchain/`（JDK 21 / Android SDK 35 / Gradle 8.11.1），
  可用 `JAVA_HOME`、`ANDROID_SDK_ROOT` 覆盖
- 原生能力在 `android/app/src/main/java/com/cheri/token/DownloadSaverPlugin.java`：
  导出文件写入系统「下载」目录（Android 10+ 走 MediaStore，无需权限）、带进度的 APK 下载、
  调起系统安装器（未授权「安装未知应用」时跳设置并回传 `needPermission`）
- 图标与启动图由 `tools/gen-assets/GenAssets.java` 生成（纯 JDK，可复现）：
  `java tools/gen-assets/GenAssets.java android/app/src/main/res data/logo.png`

### 签名

发布签名是 `_signing/token-release.jks`（JKS，别名 `token`，有效期 30 年），
密码在 `_signing/token-release.password.txt`，构建时由 `android/keystore.properties` 读取（两者都不进仓库）。

> ⚠️ v3.3.2 换了新密钥（旧的丢了），所以这一版必须卸载旧 App 才能安装；
> 从这个版本起请**备份 `_signing/` 目录**——密钥丢了，以后就只能再卸载一次。

## 发布安装包（APK → Releases）

安装包体积大，不进 git 仓库，改走 Releases。`D:\User Tools\背单词工坊\release` 里的 45 个历史 APK（约 464MB）一次性传完即可，以后每发一版再跑一次。

**第一步：生成令牌（只需做一次）**

1. GitHub 右上角头像 → **Settings** → 左栏最下方 **Developer settings**
2. **Personal access tokens** → **Fine-grained tokens** → **Generate new token**
3. Token name 随便填（如 `token-release-upload`），Expiration 选 7 天
4. Repository access 选 **Only select repositories** → 只勾 `YJH9999/EN_learn`
5. Permissions → Repository permissions → **Contents** 设为 **Read and write**（其余保持 No access）
6. **Generate token** → 复制那串 `github_pat_...`（离开页面就再也看不到了）

> 也可以用 Tokens (classic)，勾一个 `repo` 就够，但 classic 令牌权限更大，用完记得删。

**第二步：上传**

- 双击仓库根目录的 **`upload-releases.cmd`**，粘贴令牌回车，等它跑完（464MB，看网速大概十几分钟）；
- 或者命令行：`GITHUB_TOKEN=xxx bash tools/upload-releases.sh`。

已发布且安装包已存在的版本会自动跳过，中断了再跑一次能接着传（只补缺的）；同版本重打包后用 `bash tools/upload-releases.sh --force` 覆盖旧安装包。传完在 <https://github.com/YJH9999/EN_learn/releases> 查看。

## 每个版本的更新说明

Release 的说明不再是一句干巴巴的「安装包」，而是从 `app.js` 的 `CHANGELOG` 自动生成的简练要点：

```
本次更新：修复吸顶标题抖动

· 修复首页、学习、速记等版块滚到「标题刚好收起」的位置时，顶部标题条来回抖动…
· 折叠、吸顶、头像缩小等观感与之前一致，只是不再抖

v3.2.3 · com.cheri.token · 覆盖安装不影响学习记录
```

- 上传新版本时自动带上，无需手写
- 想把历史 Release 的说明也补齐 / 改措辞：`python tools/update-release-notes.py`（内容相同的自动跳过，可反复运行；加 `--dry` 只预览）
- 单独看某版本会生成什么：`python tools/gen-release-body.py 3.2.1`
- 这段文字同时就是 App 内更新弹层里显示的「更新内容」
