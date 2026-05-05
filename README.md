# flipbooks-middleschool

一个基于 Markdown 内容源和 Python 生成器构建的初中数学 / 英语翻页式静态站点，现已补齐 PWA 能力并可通过 Capacitor 打包为 Android / iOS App。

## 项目介绍

本项目围绕“初中数学 / 英语翻页教材统一入口”这一使用场景组织内容与站点产物：

- `content/` 保存教材内容源，当前包含 `math/` 与 `english/` 两个学科；
- `scripts/generate_flipbooks.py` 负责把单学科内容编译为 `html/` 下的学科站点与统一入口；
- `scripts/prepare_app_bundle.py` 负责顺序聚合数学与英语内容，并输出供 App 壳消费的 `html-combined/`；
- 生成后的站点保留统一入口、学科目录页、章节页、知识点页、搜索页和阅读器能力；
- 站点已补齐 `manifest.webmanifest`、`sw.js`、图标资源与离线缓存，可作为 PWA 安装；
- `app-shell/` 提供 Capacitor 原生壳工程，可直接同步 `html-combined/` 产物并构建 APK / iOS 工程。

当前方案的主要优点：

1. **复用现有内容生产链**：继续以 Markdown + Python 为主，不需要重写前端。
2. **一套内容，多种交付形态**：同一套 Markdown 内容既可生成网页 / PWA，也可汇总为 `html-combined/` 供原生 App 消费。
3. **离线可用**：核心页面、静态资源与搜索数据可被 Service Worker 缓存。
4. **打包边界清晰**：App 壳只消费 `html-combined/`，不直接依赖 `content/` 源文件。

## 目录结构

```text
.
├── app-shell/                 # Capacitor Android / iOS 原生壳工程
├── content/                   # Markdown 内容源
├── html/                      # 本地生成的学科站点与统一入口预览产物
├── html-combined/             # App 壳消费的统一入口产物
├── scripts/                   # 站点生成与 App 打包准备脚本
├── spec/                      # 方案、蓝图与设计文档
└── test/verify/scripts/       # 验证脚本
```

关键目录说明：

- `html/_assets/`：本地预览使用的 CSS、JS、SVG、PWA 图标等静态资源；
- `html-combined/_data/`：统一入口搜索索引、App 打包元数据、内容版本元数据；
- `scripts/prepare_app_bundle.py`：顺序生成数学 / 英语内容到 `html-combined/` 并补齐 App 所需元数据；
- `test/verify/scripts/verify_app_phase_a0.sh` ~ `verify_app_phase_a4.sh`：对应 App 化 A0-A4 阶段验收；
- `test/verify/scripts/verify_generator_build.sh`：验证生成器语法、图示渲染与站点产物完整性。

## 快速开始

### 1. 生成静态站点

默认会生成数学学科到 `html/math/`，并刷新 `html/index.html` 统一入口：

```bash
python3 scripts/generate_flipbooks.py
```

若要单独生成英语学科到同一入口，可执行：

```bash
FLIPBOOK_CONTENT_ROOT=content/english FLIPBOOK_HTML_ROOT=html FLIPBOOK_SUBJECT_SLUG=english python3 scripts/generate_flipbooks.py
```

### 2. 本地预览站点

```bash
python3 -m http.server 8000 --directory html
```

然后在浏览器打开 `http://127.0.0.1:8000/`。

### 3. 验证生成结果

```bash
bash test/verify/scripts/verify_generator_build.sh
bash test/verify/scripts/verify_generated_site.sh
```

### 4. 准备 App 打包输入

```bash
python3 scripts/prepare_app_bundle.py
```

该脚本会重新生成 `html-combined/`，并确认 `html-combined/_data/app-bundle.json`、`content-version.json`、`content-update.json` 以及资源白名单完整可用。

### 5. 构建 Android 调试包

```bash
cd app-shell
npm install
npm run build:android:debug
```

调试 APK 默认输出到 `app-shell/android/app/build/outputs/apk/debug/app-debug.apk`。

## 使用手册

### 前置条件

根据当前工程结构，本项目分为“站点生成”和“App 打包”两条依赖链：

#### 站点生成所需

- `Python 3`
- 可执行 `python3` 命令的本地环境

#### Android 打包所需

- `Node.js` 与 `npm`
- `Java 21`（需包含 `jlink`；`app-shell` 的 Android 构建脚本会优先复用当前 `JAVA_HOME`，否则自动探测 `/usr/libexec/java_home -v 21`、Homebrew `openjdk@21`、`openjdk`）
- Android SDK command-line tools
- Android SDK `platform-tools`
- Android SDK `platforms;android-35`
- Android SDK `build-tools;35.0.0`

#### iOS 打包所需

- `macOS`
- `Xcode`
- `CocoaPods`

### 安装与初始化

#### 初始化站点生成环境

项目当前以仓库内脚本为主，无额外 Python 包安装说明时，可直接执行：

```bash
python3 scripts/generate_flipbooks.py
```

若命令成功并生成 `html/` 下的学科站点与统一入口，说明基础生成环境已可用。

#### 初始化 App 壳依赖

```bash
cd app-shell
npm install
```

安装完成后，可通过以下命令检查 Capacitor Android 环境：

```bash
npm run doctor:android
```

### 配置说明

#### `app-shell/capacitor.config.json`

该文件定义原生壳对站点产物的消费方式，当前关键配置如下：

- `appId`：原生应用包名，当前为 `com.arieszhan.flipbooksmiddleschool`；
- `appName`：桌面展示名称，当前为 `Middle School Flipbooks`；
- `webDir`：Capacitor 消费的网页目录，当前指向 `../html-combined`；
- `plugins.SplashScreen`：启动页的时长、背景色和展示策略；
- `plugins.StatusBar`：状态栏颜色与是否覆盖 WebView。

#### `app-shell/content-update.config.json`

该文件描述内容更新机制的基础约束，当前关键配置如下：

- `embeddedVersionFile`：内置内容版本信息来源；
- `embeddedUpdateFile`：内置内容更新清单来源；
- `activeBundlePointer`：当前启用内容包指针文件；
- `versionsDir` / `stagingDir`：本地版本目录与暂存目录；
- `remoteManifestUrl`：远端内容清单地址，当前留空，表示尚未接入远端发布源；
- `integrityAlgorithm`：内容校验算法，当前为 `sha256`。

#### `app-shell/android/local.properties`

本地 Android SDK 路径通过 `sdk.dir` 指定。当前仓库中的示例值为：

```properties
sdk.dir=/opt/homebrew/share/android-commandlinetools
```

如果你的 SDK 安装目录不同，需要按本机环境修改该值。

#### `app-shell/package.json`

Android 调试包推荐通过统一脚本构建：

- `npm run build:android:debug`

该脚本会先同步 `html-combined/` 到 Capacitor Android 工程，再自动选择可用的 Java 21：

1. 当前 shell 已导出的 `JAVA_HOME`；
2. `/usr/libexec/java_home -v 21`；
3. Homebrew `openjdk@21`；
4. Homebrew `openjdk`。

脚本会额外校验 `jlink` 是否存在，避免误用 JetBrains Runtime 这类缺少 `jlink` 的 JBR 导致 Gradle 失败。

### 如何验证安装成功

#### 验证站点生成链

```bash
bash test/verify/scripts/verify_generator_build.sh
bash test/verify/scripts/verify_generated_site.sh
```

建议关注以下输出：

- 生成器路径是否正确；
- `SyntaxWarning` 数量是否为 `0`；
- Mermaid/几何图示是否全部正常渲染；
- PWA 资源、页面入口、搜索索引是否完整。

#### 验证 App 化阶段结果

```bash
bash test/verify/scripts/verify_app_phase_a0.sh
bash test/verify/scripts/verify_app_phase_a1.sh
bash test/verify/scripts/verify_app_phase_a2.sh
bash test/verify/scripts/verify_app_phase_a3.sh
bash test/verify/scripts/verify_app_phase_a4.sh
```

这组脚本分别覆盖：资源边界、PWA 资源、App 打包元数据、Capacitor 工程结构、内容更新元数据。

### 日常使用方式

#### 作为静态站点使用

1. 更新 `content/` 下的 Markdown 内容；
2. 运行对应学科的 `scripts/generate_flipbooks.py` 命令；
3. 将 `html/` 部署到静态文件服务器，或用本地 HTTP 服务预览。

#### 作为 PWA 使用

1. 通过 HTTP/HTTPS 打开部署后的站点；
2. 在移动端浏览器中将站点添加到主屏幕；
3. 首次加载后，核心页面与搜索数据会被缓存，可支持离线访问。

#### 作为 Android App 使用

1. 先执行 `python3 scripts/prepare_app_bundle.py`；
2. 在 `app-shell/` 下执行 `npm run build:android:debug`；
3. 如需继续联调，可再执行 `npm run open:android` 或直接用 Android Studio 打开 `app-shell/android/`。

## 开发指南

### 二次开发原则

- 内容改动优先落在 `content/`，不要手改 `html/` 或 `html-combined/` 产物；
- 页面、PWA 与 App 打包逻辑优先复用 `scripts/generate_flipbooks.py` 和 `scripts/prepare_app_bundle.py`；
- App 壳只消费 `html-combined/`，避免在 `app-shell/` 中直接耦合内容源目录；
- 每次功能变更后，都应补充或执行对应验证脚本，保证结果可回归。

### 常见开发任务

#### 新增或修改教材内容

1. 在 `content/math/` 或 `content/english/` 对应年级、册次、章节目录下编辑 Markdown；
2. 重新运行对应学科的 `scripts/generate_flipbooks.py` 命令；
3. 执行 `bash test/verify/scripts/verify_generated_site.sh` 验证站点结构与资源。

#### 调整 PWA / App 打包行为

1. 修改 `scripts/generate_flipbooks.py` 中的 PWA 资源生成逻辑；
2. 重新运行 `python3 scripts/prepare_app_bundle.py`；
3. 执行 A1 ~ A4 验证脚本，确认 manifest、sw、bundle 元数据和原生壳同步未退化。

#### 调整原生壳配置

1. 修改 `app-shell/capacitor.config.json` 或平台工程配置；
2. 执行 `npm run sync:android` 或 `npm run sync:ios`；
3. 用对应平台工具链重新编译并验证启动效果。

### 提交前建议检查

```bash
bash test/verify/scripts/verify_generator_build.sh
bash test/verify/scripts/verify_generated_site.sh
bash test/verify/scripts/verify_app_phase_a0.sh
bash test/verify/scripts/verify_app_phase_a1.sh
bash test/verify/scripts/verify_app_phase_a2.sh
bash test/verify/scripts/verify_app_phase_a3.sh
bash test/verify/scripts/verify_app_phase_a4.sh
```

## 贡献说明

如果你要继续扩展本项目，建议优先遵循以下边界：

- 内容源与生成产物分离；
- 站点逻辑与 App 壳逻辑分离；
- 先补验证，再落地改动；
- 尽量保持 `html-combined/` 作为唯一 App 打包输入目录。

## 许可证

当前仓库中未提供单独的 `LICENSE` 文件。如需对外分发或开源发布，请在确认版权边界后补充正式许可证文本。
