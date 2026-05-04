# Flipbooks 工程实施蓝图

> 本文是 `spec/flipbooks_design.md` 的实施补充版，目标不是重复设计原则，而是把方案进一步落成“工程任务清单 + 目标目录树 + 关键文件草图”，用于指导实际开发。

---

## 1. 文档定位

这份文档主要解决三个问题：

1. **先做什么，后做什么**：把设计方案拆成可执行任务；
2. **项目应该长什么样**：给出推荐目录树；
3. **关键文件要怎么写**：给出关键文件的职责与草图。

使用建议：

- `spec/flipbooks_design.md`：回答“为什么这样设计”；
- `spec/flipbooks_engineering_blueprint.md`：回答“具体怎么开工”。

---

## 2. 实施目标

本阶段目标不是一步到位做完所有交互，而是优先完成一条稳定的生产链路：

1. 读取 `content/math/` 下的现有 Markdown；
2. 归一化为 `manifest + page-data + search-index`；
3. 生成可访问、可索引、可预览的静态 HTML；
4. 在章节级别上支持 flipbook，在移动端支持 slipbook；
5. 输出到 `html/` 目录，便于部署与验收。

阶段性交付物：

- 一套可运行的静态构建工程；
- 一套稳定的内容扫描与校验脚本；
- 一套页面模板与样式 token；
- 一套最小可用的阅读器、搜索与导航体系。

---

## 3. 实施阶段拆解

建议按 `P0 -> P1 -> P2 -> P3` 四个阶段推进。

### P0：工程初始化

目标：搭建基础工程骨架，不碰复杂交互。

交付：

- 初始化 `package.json`
- 初始化 Astro 工程
- 约定输出目录为 `html/`
- 搭建基础目录、类型定义、脚本入口
- 跑通本地 `build` 与 `preview`

完成标准：

- 能执行 `npm run build`
- 能在 `html/` 下产出一个基础页面
- 工程结构稳定，后续脚本有落点

### P1：内容接入与数据层

目标：把现有 Markdown 变成结构化数据。

交付：

- 内容扫描器
- 内容校验器
- `manifest.json`
- Mermaid SVG 产物
- 基础搜索索引

完成标准：

- 能识别全部年级、册次、章节、知识点
- 能输出稳定 ID、路由、上下级关系
- 发现坏链或结构缺失时构建失败

### P2：静态页面与样式系统

目标：生成可读的内容站，并接入 Apple-inspired 视觉系统。

交付：

- 首页 / 年级页 / 册次页 / 章节页 / 知识点页
- 全站布局组件
- 样式 Token
- 章节封面 Hero
- 例题、图示、知识点模块样式

完成标准：

- 所有内容都能映射到 HTML 页面
- 视觉风格统一
- 几何图、列表、例题都正常排版

### P3：阅读器与增强功能

目标：补齐阅读体验与检索能力。

交付：

- 章节 flipbook 模式
- 移动端 slipbook 模式
- 搜索页
- 学习路径
- 阅读进度
- 基础无障碍支持

完成标准：

- 桌面端翻页稳定
- 移动端切页自然
- 搜索能命中知识点
- 可以连续学习并回到上次位置

---

## 4. 工程任务清单

下面的任务清单按“可以直接创建 issue / checklist”的粒度组织。

### 4.1 P0 工程初始化任务

- [ ] 初始化 `Node.js 20+` 工程
- [ ] 初始化 Astro 项目并配置输出目录到 `html/`
- [ ] 增加 TypeScript 配置
- [ ] 增加基础脚本命令：`build` / `preview` / `validate:content`
- [ ] 建立 `src/`、`scripts/`、`types/`、`public/` 目录
- [ ] 约定环境变量与站点配置位置

### 4.2 P1 内容接入任务

- [ ] 编写内容扫描器，遍历 `content/math/**/*.md`
- [ ] 实现路径到稳定 ID 的映射
- [ ] 区分章节页与单知识点页
- [ ] 提取 H1、固定 H2 区块、相对链接
- [ ] 生成 `tree.json`
- [ ] 生成 `manifest.json`
- [ ] 生成 `topics.json` / `chapters.json`
- [ ] 检测坏链、空标题、缺失区块
- [ ] 编写 Mermaid 提取与 SVG 缓存逻辑
- [ ] 生成初版 `search-core.json`

### 4.3 P2 页面生成任务

- [ ] 实现全站布局 `BaseLayout`
- [ ] 实现顶部导航、面包屑、页脚
- [ ] 实现首页模板
- [ ] 实现年级页模板
- [ ] 实现册次页模板
- [ ] 实现章节页模板
- [ ] 实现知识点页模板
- [ ] 重写 Markdown 相对链接到 HTML 路由
- [ ] 接入 Apple-inspired design tokens
- [ ] 实现例题、解答分析、几何图容器样式

### 4.4 P3 阅读器与交互任务

- [ ] 实现章节分页器
- [ ] 生成 `reading-desktop.json`
- [ ] 生成 `reading-mobile.json`
- [ ] 接入桌面端 flipbook 容器
- [ ] 接入移动端 `scroll-snap` slipbook 容器
- [ ] 实现页码与进度条
- [ ] 实现上下知识点导航
- [ ] 实现搜索输入与结果页
- [ ] 实现最近阅读记录 `localStorage`
- [ ] 实现 `prefers-reduced-motion` 降级策略

### 4.5 质量保障任务

- [ ] 构建前内容校验
- [ ] 构建后坏链检查
- [ ] Mermaid 渲染失败列表输出
- [ ] 页面 smoke test
- [ ] 关键页面截图回归
- [ ] 构建产物发布检查

---

## 5. 里程碑验收标准

### M1：数据层打通

验收标准：

- 可输出全站 `manifest`
- 全部 Markdown 都有稳定 ID
- 构建日志中能看到校验结果

### M2：静态页面打通

验收标准：

- 首页、章节页、知识点页均可访问
- Mermaid 图能正常显示
- 样式已应用 Apple-inspired token

### M3：阅读器打通

验收标准：

- 桌面端至少一个章节可翻页
- 移动端至少一个章节可滑动阅读
- 例题与图示不会乱页

### M4：可交付版本

验收标准：

- 搜索可用
- 导航完整
- 基础无障碍可用
- `html/` 可直接部署

---

## 6. 推荐目录树

下面是建议的目标工程目录。重点不是绝对照抄，而是确保“内容、构建脚本、页面模板、静态产物”分层清晰。

```text
flipbooks-middleschool/
├─ content/
│  └─ math/
│     └─ ...                         # 现有 Markdown 内容源，保持不动
├─ html/                             # 最终静态产物输出目录
├─ public/                           # 直接复制到产物中的静态资源
│  ├─ favicon.svg
│  └─ icons/
├─ scripts/                          # 内容加工与构建辅助脚本
│  ├─ build-manifest.ts
│  ├─ build-search.ts
│  ├─ paginate.ts
│  ├─ render-mermaid.ts
│  ├─ scan-content.ts
│  ├─ validate-content.ts
│  └─ utils/
│     ├─ fs.ts
│     ├─ ids.ts
│     ├─ paths.ts
│     └─ text.ts
├─ src/
│  ├─ components/
│  │  ├─ layout/
│  │  │  ├─ BaseLayout.astro
│  │  │  ├─ Header.astro
│  │  │  ├─ Footer.astro
│  │  │  └─ Breadcrumbs.astro
│  │  ├─ content/
│  │  │  ├─ ChapterHero.astro
│  │  │  ├─ TopicCard.astro
│  │  │  ├─ ExampleBlock.astro
│  │  │  ├─ DiagramBlock.astro
│  │  │  └─ TocPanel.astro
│  │  ├─ reader/
│  │  │  ├─ FlipbookReader.astro
│  │  │  ├─ SlipbookReader.astro
│  │  │  ├─ PageFrame.astro
│  │  │  └─ ReadingProgress.astro
│  │  └─ search/
│  │     ├─ SearchBox.astro
│  │     └─ SearchResults.astro
│  ├─ layouts/
│  │  ├─ SiteLayout.astro
│  │  └─ ReaderLayout.astro
│  ├─ lib/
│  │  ├─ content.ts
│  │  ├─ manifest.ts
│  │  ├─ pagination.ts
│  │  ├─ routes.ts
│  │  └─ search.ts
│  ├─ pages/
│  │  ├─ index.astro
│  │  ├─ math/
│  │  │  ├─ index.astro
│  │  │  ├─ [grade]/index.astro
│  │  │  ├─ [grade]/[volume]/index.astro
│  │  │  ├─ [grade]/[volume]/[chapter]/index.astro
│  │  │  ├─ [grade]/[volume]/[chapter]/flipbook.astro
│  │  │  ├─ [grade]/[volume]/[chapter]/[topic]/index.astro
│  │  │  └─ search.astro
│  ├─ styles/
│  │  ├─ tokens.css
│  │  ├─ base.css
│  │  ├─ prose.css
│  │  ├─ reader.css
│  │  └─ theme-apple-edu.css
│  └─ types/
│     ├─ content.ts
│     ├─ manifest.ts
│     └─ page.ts
├─ spec/
│  ├─ flipbooks_design.md
│  └─ flipbooks_engineering_blueprint.md
├─ package.json
├─ tsconfig.json
└─ astro.config.mjs
```

---

## 7. 目录职责说明

### `content/`

- 唯一内容源
- 不在实现阶段主动改结构
- 只允许做“兼容性读取”，不建议让页面模板直接耦合原始路径细节

### `scripts/`

- 负责业务型内容加工
- 处理 ID 生成、分页、Mermaid、搜索索引、校验
- 不负责最终 HTML 模板输出

### `src/`

- 负责 Astro 站点本身
- 接收脚本产出的标准化数据
- 输出 HTML 页面与阅读器壳层

### `html/`

- 最终构建产物
- 应保证可直接部署
- 不能混入开发期源文件

---

## 8. 关键文件草图

这里的“草图”不是完整实现，而是说明每个关键文件应该承担什么职责、暴露什么接口。

### 8.1 `scripts/scan-content.ts`

职责：

- 扫描 `content/math/`
- 识别 grade / volume / chapter / topic 层级
- 产出统一的原始记录 `RawDoc[]`

建议接口草图：

```ts
export interface RawDoc {
  sourcePath: string
  kind: 'grade-index' | 'volume-index' | 'chapter-index' | 'topic'
  gradeSlug?: string
  volumeSlug?: string
  chapterSlug?: string
  topicSlug?: string
  title: string
  rawMarkdown: string
}

export async function scanContent(rootDir: string): Promise<RawDoc[]> {
  // 1. 遍历目录
  // 2. 判断文件类型
  // 3. 读取 H1 与原始内容
  // 4. 返回统一数组
}
```

### 8.2 `scripts/build-manifest.ts`

职责：

- 把 `RawDoc[]` 转成 `Grade / Volume / Chapter / Topic` 实体
- 生成稳定 ID
- 生成上下篇关系与 HTML 路由

建议接口草图：

```ts
export interface SiteManifest {
  grades: Grade[]
  volumes: Volume[]
  chapters: Chapter[]
  topics: Topic[]
}

export async function buildManifest(rawDocs: RawDoc[]): Promise<SiteManifest> {
  // 1. 按路径归类
  // 2. 建立层级关系
  // 3. 生成稳定 ID 和 route
  // 4. 输出 manifest
}
```

### 8.3 `scripts/validate-content.ts`

职责：

- 在构建前做结构校验
- 发现问题时明确报错并退出

最低检查项：

- H1 是否唯一
- 固定区块是否存在
- 相对链接是否能解析
- Mermaid 代码块是否闭合
- 是否存在重复 ID

建议接口草图：

```ts
export interface ValidationIssue {
  level: 'error' | 'warning'
  file: string
  message: string
}

export async function validateContent(rawDocs: RawDoc[]): Promise<ValidationIssue[]> {
  // 返回问题数组，error 存在则构建失败
}
```

### 8.4 `scripts/render-mermaid.ts`

职责：

- 识别 Mermaid 图
- 构建期转 SVG
- 根据 hash 做缓存

建议接口草图：

```ts
export interface MermaidAsset {
  hash: string
  source: string
  svgPath: string
  width?: number
  height?: number
}

export async function renderMermaidBlocks(docs: RawDoc[]): Promise<MermaidAsset[]> {
  // 1. 提取 mermaid 源
  // 2. 渲染 svg
  // 3. 写入 html/_assets/svg 或缓存目录
}
```

### 8.5 `scripts/paginate.ts`

职责：

- 将章节或知识点内容切成页面模型
- 同时生成桌面版和移动版分页数据

建议接口草图：

```ts
export interface PageBlock {
  type: 'heading' | 'paragraph' | 'list' | 'example' | 'solution' | 'diagram'
  html: string
  weight: number
}

export interface ReadingPage {
  id: string
  ownerId: string
  pageNo: number
  blocks: PageBlock[]
}

export function paginateForDesktop(blocks: PageBlock[]): ReadingPage[] {
  // 使用较高预算
}

export function paginateForMobile(blocks: PageBlock[]): ReadingPage[] {
  // 使用较低预算
}
```

### 8.6 `src/lib/routes.ts`

职责：

- 统一管理 ID 到页面路由的映射
- 避免页面组件手工拼路由

建议接口草图：

```ts
export function gradeRoute(grade: string) {
  return `/math/${grade}/`
}

export function volumeRoute(grade: string, volume: string) {
  return `/math/${grade}/${volume}/`
}

export function chapterRoute(grade: string, volume: string, chapter: string) {
  return `/math/${grade}/${volume}/${chapter}/`
}

export function topicRoute(grade: string, volume: string, chapter: string, topic: string) {
  return `/math/${grade}/${volume}/${chapter}/${topic}/`
}
```

### 8.7 `src/components/layout/BaseLayout.astro`

职责：

- 提供全站通用布局
- 注入全站 token、header、footer、SEO 元信息

建议结构草图：

```astro
---
interface Props {
  title: string
  description?: string
}
const { title, description } = Astro.props
---

<html lang="zh-CN">
  <head>
    <title>{title}</title>
    <meta name="description" content={description} />
  </head>
  <body>
    <Header />
    <main>
      <slot />
    </main>
    <Footer />
  </body>
</html>
```

### 8.8 `src/components/content/ChapterHero.astro`

职责：

- 渲染章节封面 Hero
- 接入 Apple-inspired 大标题、摘要、CTA

最小 props 建议：

- `chapterTitle`
- `chapterSummary`
- `gradeTitle`
- `volumeTitle`
- `flipbookRoute`
- `tocRoute`
- `theme: 'light' | 'dark'`

### 8.9 `src/components/reader/FlipbookReader.astro`

职责：

- 渲染桌面端章节翻页壳层
- 消费 `reading-desktop.json`

建议：

- 页面内容本身仍然来自结构化 HTML block
- 不要在组件内部再做复杂的 Markdown 解析
- 动画与分页逻辑分离

### 8.10 `src/components/reader/SlipbookReader.astro`

职责：

- 渲染移动端阅读卡片
- 优先使用 `scroll-snap`

最小功能：

- 单页横滑
- 当前页高亮
- 前后页按钮
- 回到目录入口

### 8.11 `src/pages/math/[grade]/[volume]/[chapter]/flipbook.astro`

职责：

- 章节 flipbook 专属路由
- 拉取章节分页数据
- 选择桌面 / 移动阅读器壳层

建议页面流程：

1. 根据路由参数找到章节实体；
2. 读取桌面 / 移动分页数据；
3. 输出章节元信息；
4. 渲染 `FlipbookReader` 或 `SlipbookReader`。

### 8.12 `src/styles/tokens.css`

职责：

- 存放 Apple-inspired educational UI 的全局 token
- 作为所有组件样式的单一来源

建议至少包含：

- 颜色 token
- 字体 token
- 间距 token
- 圆角 token
- 阴影 token
- 焦点态 token

### 8.13 `src/styles/theme-apple-edu.css`

职责：

- 将 `tokens.css` 真正映射到页面组件
- 定义 Hero、正文卡片、例题区、几何图区的视觉风格

建议不要把所有样式堆在 `base.css` 中，避免后期失控。

---

## 9. 推荐开发顺序

为了减少返工，建议开发顺序如下：

1. `scan-content.ts`
2. `validate-content.ts`
3. `build-manifest.ts`
4. `routes.ts`
5. `BaseLayout.astro`
6. 章节页 / 知识点页模板
7. `render-mermaid.ts`
8. `tokens.css` + `theme-apple-edu.css`
9. `paginate.ts`
10. `FlipbookReader.astro`
11. `SlipbookReader.astro`
12. `build-search.ts`

原因：

- 没有 `manifest`，页面没法稳定生成；
- 没有基础页面，阅读器也无从接入；
- 没有样式 token，后续 UI 会反复返工；
- 搜索和阅读进度是增强能力，应该后置。

---

## 10. 每周推进建议

如果按 2~3 周冲刺节奏，可以这样安排：

### 第 1 周

- 初始化工程
- 打通内容扫描与校验
- 生成 manifest
- 跑通基础页面

### 第 2 周

- 完成章节页、知识点页、年级页、册次页
- 接入 Mermaid SVG
- 接入 Apple-inspired 视觉系统

### 第 3 周

- 接入章节分页
- 实现桌面 flipbook / 移动 slipbook
- 接入搜索与基础阅读进度
- 补齐无障碍与部署流程

---

## 11. 开发时的决策边界

以下事项建议提前定死，避免开发中反复摇摆：

1. **内容源不改结构**：实现层适配内容，不要求内容先大改；
2. **ASCII 路由不妥协**：内部路径和输出路由必须稳定；
3. **章节是 flipbook 最小单元**：不要把整册做成一个翻页对象；
4. **移动端优先 `scroll-snap`**：先轻量，再考虑更重依赖；
5. **MVP 不强制 KaTeX**：先兼容现有数学写法；
6. **Mermaid 构建期转 SVG**：不走客户端实时渲染。

---

## 12. 推荐的首批关键文件

如果只允许先创建最少的一批文件，建议优先是：

- `package.json`
- `astro.config.mjs`
- `scripts/scan-content.ts`
- `scripts/validate-content.ts`
- `scripts/build-manifest.ts`
- `src/lib/routes.ts`
- `src/layouts/SiteLayout.astro`
- `src/pages/math/index.astro`
- `src/pages/math/[grade]/[volume]/[chapter]/index.astro`
- `src/pages/math/[grade]/[volume]/[chapter]/[topic]/index.astro`
- `src/styles/tokens.css`
- `src/styles/theme-apple-edu.css`

这一组文件足够把“内容站基础版”先跑起来。

---

## 13. 与设计文档的对应关系

建议后续开发时始终对照：

- 视觉规范、技术原则、分页策略：看 `spec/flipbooks_design.md`
- 工程任务、目录结构、关键文件职责：看 `spec/flipbooks_engineering_blueprint.md`

二者关系可以理解为：

- `flipbooks_design.md` 决定方向；
- `flipbooks_engineering_blueprint.md` 决定落地顺序与工程组织。

---

## 14. 最终建议

如果下一步准备真正进入编码阶段，建议直接以这份蓝图为基准开工，不再继续泛化讨论“大而全”的终局设计，而是先把以下主链路做出来：

1. 内容扫描
2. Manifest 生成
3. 静态 HTML 页面
4. Mermaid SVG
5. 样式 Token
6. 章节 flipbook
7. 移动端 slipbook

只要这条主链路跑通，后续再往上叠搜索、练习题、学习进度和更复杂交互都会顺很多。
