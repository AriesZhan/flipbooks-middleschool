# Flipbooks 交互与图示优化实施方案

> 本文用于承接当前 3 个重点优化方向：左侧树状目录、知识点动态交互、几何图替代方案。它不是替代 `spec/flipbooks_design.md` 与 `spec/flipbooks_engineering_blueprint.md`，而是在现有静态站点已经生成的前提下，给出一份可直接进入开发阶段的分期实施方案与任务表。

---

## 1. 文档目标

本文主要回答四个问题：

1. **这 3 个优化点应该先做什么、后做什么**；
2. **每个阶段要改哪些文件、补哪些数据结构**；
3. **如何按 commit 粒度拆解成可执行任务**；
4. **哪些事情现在不要做，避免范围失控**。

建议配合阅读：

- `spec/flipbooks_design.md`：回答“为什么这样设计”；
- `spec/flipbooks_engineering_blueprint.md`：回答“现有工程如何组织”；
- `spec/flipbooks_interaction_optimization_plan.md`：回答“围绕交互与图示，下一步怎么落地”。

---

## 2. 当前现状与约束

当前站点已经具备：

- 基于 `content/math/` 的分层内容源；
- 生成后的静态站点输出目录 `html/`；
- 本地搜索、基础阅读器、章节级 flipbook 与移动端 slipbook；
- 构建期 Mermaid 转 SVG 的图示方案；
- 基础验证脚本：
  - `test/verify/scripts/verify_generated_site.sh`
  - `test/verify/scripts/verify_generator_build.sh`

当前还存在几个重要约束：

1. 生成器主脚本仍依赖仓库外临时路径 `/tmp/generate_flipbooks.py`；
2. `manifest.json` 可以表达层级，但缺少“树节点到 reader 页码”的强映射；
3. `page-data/*.json` 仍以 `html` 字符串为主，不利于做动态交互；
4. Mermaid 更适合关系图，不适合教材型几何图，后续维护成本高。

因此，后续优化的顺序建议为：

`P1：树状导航骨架` → `P2：内容动态化` → `P3：几何图引擎替换`

---

## 3. 分期目标总览

### P1：树状目录与阅读骨架升级

目标：

- 在桌面端引入左侧可折叠树状目录；
- 点击目录节点后，右侧展示对应章节/知识点内容；
- 保持移动端为抽屉式或折叠式目录；
- 为后续动态题解和图示替换提供稳定阅读容器。

### P2：示例与讲解的动态化

目标：

- 将“示例/解答分析”从纯静态 HTML 升级为“静态 fallback + 轻交互增强”；
- 首批支持分步揭示、提示折叠、答案校验三类交互；
- 不破坏 Markdown 内容源的可维护性。

### P3：几何图方案替换

目标：

- 将教材型几何图从 Mermaid 迁移到更适合的几何 SVG 方案；
- 保持页面层仍以静态图片或轻量 SVG 嵌入为主；
- 在少量知识点上预留轻交互几何演示能力。

---

## 4. P1：树状目录与阅读骨架升级

### 4.1 阶段目标

- 桌面端形成“左侧目录 + 右侧阅读区”的双栏结构；
- 左侧目录支持折叠、展开、高亮、跳转；
- flipbook 页支持“树节点 -> 页码范围”的直接映射；
- 当前页变化时，左侧目录同步更新高亮状态。

### 4.2 需要完成的任务

1. 将生成器迁回仓库，建立正式脚本入口；
2. 增加树结构数据输出，建议生成 `html/_data/tree.json`；
3. 扩展 `page-data/*.json`，让每一页带上 `ownerId / ownerType / sectionType / pageRange`；
4. 调整章节 flipbook 页模板，加入左侧目录容器与移动端目录触发器；
5. 升级 `html/_assets/js/reader.js`，实现树与 reader 双向同步；
6. 升级 `html/_assets/css/main.css`，增加侧栏布局、折叠节点、抽屉态样式；
7. 扩展验证脚本，检查树节点与页码映射完整性。

### 4.3 关键文件改动清单

**修改文件**

- `test/verify/scripts/verify_generator_build.sh`
- `test/verify/scripts/verify_generated_site.sh`
- `html/_assets/js/reader.js`
- `html/_assets/css/main.css`
- `html/_data/manifest.json`
- `html/_data/page-data/g7-v1-c04.desktop.json`
- `html/_data/page-data/g7-v1-c04.mobile.json`
- `html/math/g7/v1/c04/flipbook/index.html`

**新增文件**

- `scripts/generate_flipbooks.py`
- `html/_data/tree.json`

### 4.4 验收标准

- 在 `html/math/g7/v1/c04/flipbook/index.html` 中可见左侧目录；
- 点击知识点节点后，右侧跳转到对应知识点首个页面；
- 翻页时，当前知识点在目录中自动高亮；
- 移动端不出现常驻侧栏，而以抽屉/折叠面板形式访问目录；
- 无坏链、无空节点、无越界页码范围。

### 4.5 风险与控制

- 风险：生成器不在仓库内，后续维护无法收口。
  - 控制：P1 第一项必须先做生成器回收。
- 风险：树与页码不同步。
  - 控制：在 `page-data` 中补结构化字段，不再依赖文本 label 推断。
- 风险：目录层级太深影响可用性。
  - 控制：桌面端默认展开到章节层，知识点层按需展开。

---

## 5. P2：示例与讲解的动态化

### 5.1 阶段目标

- 保留原始静态讲解内容；
- 对高价值知识点的“示例与解答分析”做轻交互增强；
- 交互失败时仍可回退为纯静态阅读体验。

### 5.2 需要完成的任务

1. 定义一套轻量交互标记格式，用于 Markdown 中描述互动示例；
2. 扩展生成器，使其把互动区块输出为“静态 HTML + interactive payload”；
3. 新增前端运行时 `html/_assets/js/interactive.js`；
4. 在 `.example-block` 区域增加交互挂载点；
5. 先试点 3～4 个知识点，不一次性覆盖全站；
6. 扩展搜索索引字段，为后续基于例题检索预留 `exampleText`、`keywords`；
7. 扩展验证脚本，检查交互数据存在且 fallback 可用。

### 5.3 推荐试点内容

- `content/math/grade-7/volume-1/01-有理数/02-数轴.md`
- `content/math/grade-7/volume-1/03-一元一次方程/03-一元一次方程的基本解法.md`
- `content/math/grade-7/volume-2/03-平面直角坐标系/02-平面直角坐标系.md`
- `content/math/grade-7/volume-1/04-几何图形初步/04-角平分线.md`

### 5.4 关键文件改动清单

**修改文件**

- `html/_data/page-data/g7-v1-c04.desktop.json`
- `html/_data/page-data/g7-v1-c04.mobile.json`
- `html/_assets/css/main.css`
- `html/_data/search-core.json`
- `html/math/g7/v1/c04/index.html`
- `html/math/g7/v1/c04/flipbook/index.html`
- `content/math/grade-7/volume-1/01-有理数/02-数轴.md`
- `content/math/grade-7/volume-1/03-一元一次方程/03-一元一次方程的基本解法.md`
- `content/math/grade-7/volume-2/03-平面直角坐标系/02-平面直角坐标系.md`
- `content/math/grade-7/volume-1/04-几何图形初步/04-角平分线.md`

**新增文件**

- `html/_assets/js/interactive.js`
- `scripts/build_interactives.py`（可选，视生成器拆分方式决定）

### 5.5 验收标准

- 试点知识点至少出现一种“分步揭示”交互；
- 试点知识点至少出现一种“答案输入/校验”交互；
- JS 关闭后，示例区仍能完整阅读；
- flipbook 与普通知识点页中的互动区表现一致；
- 页面体积与加载时间没有明显劣化。

### 5.6 风险与控制

- 风险：Markdown 互动语法设计过重，内容维护复杂。
  - 控制：先只支持少量题型，避免抽象过度。
- 风险：交互块高度不稳定，影响翻页布局。
  - 控制：对交互容器设置最小/最大高度和折叠策略。
- 风险：过早追求复杂动画。
  - 控制：先做“分步揭示 + 简单输入校验”，暂不做重型小应用。

---

## 6. P3：几何图方案替换

### 6.1 阶段目标

- 将教材型几何图从 Mermaid 迁移到更适合的 SVG 方案；
- 页面结构仍保持当前 `.diagram-block` 容器；
- 为后续轻交互图示预留能力，但不引入重型运行时。

### 6.2 需要完成的任务

1. 定义几何专用源格式，例如 `geometry` DSL 或 JSON；
2. 实现构建期几何渲染器，直接输出 SVG；
3. 对未迁移章节保留旧 Mermaid fallback 兼容；
4. 优先迁移几何图密集章节；
5. 统一图示尺寸、标签布局、移动端 viewBox 策略；
6. 更新验证逻辑，确保已迁移章节不再依赖 Mermaid 错误回退。

### 6.3 推荐试点内容

- `content/math/grade-7/volume-1/04-几何图形初步/01-点-线-面-体.md`
- `content/math/grade-8/volume-2/02-勾股定理/01-勾股定理.md`
- `content/math/grade-8/volume-1/01-三角形/01-三角形的概念与分类.md`

### 6.4 关键文件改动清单

**修改文件**

- `html/_assets/css/main.css`
- `html/_data/mermaid-errors.json`
- `html/math/g7/v1/c04/index.html`
- `html/math/g7/v1/c04/flipbook/index.html`
- `content/math/grade-7/volume-1/04-几何图形初步/01-点-线-面-体.md`
- `content/math/grade-8/volume-2/02-勾股定理/01-勾股定理.md`
- `content/math/grade-8/volume-1/01-三角形/01-三角形的概念与分类.md`

**新增文件**

- `scripts/render_geometry.py`
- `html/_assets/svg/geometry/`

### 6.5 验收标准

- 试点章节图示由新几何渲染器输出，不再依赖 Mermaid；
- 试点章节在 `mermaid-errors.json` 中不再出现相关错误；
- SVG 在章节页、知识点页、flipbook 页显示一致；
- 移动端不发生图形裁切或文字重叠失控。

### 6.6 风险与控制

- 风险：SVG 标签避让和版式比 Mermaid 更难处理。
  - 控制：先覆盖教材中的常见几何模式，不追求通用绘图系统。
- 风险：如果一开始就做拖拽交互，会把范围拉得过大。
  - 控制：P3 先做静态 SVG 主线，动态几何仅作后续增量。

---

## 7. 明确现在不要做的事

为避免范围失控，当前不建议做：

- 直接手改 `html/math/**` 下的生成页面；
- 一步到位把站点重写成 Astro / React / Vue 工程；
- 一次性给全部 134 个知识点加互动能力；
- 继续把几何图长期建立在 Mermaid 上；
- 在 P1 未完成前就开始做复杂动态图组件。

---

## 8. 开发任务表（按 commit 粒度拆分）

下面的任务表按“每项尽量对应 1 个可 review 的本地 commit”组织。建议严格串行推进，每一步都补验证脚本或扩展已有验证脚本。

| 序号 | 阶段 | 任务名称 | 目标产物 | 主要改动文件 | 验证重点 |
| --- | --- | --- | --- | --- | --- |
| T01 | P1 | 生成器入仓 | 仓库内正式生成入口 | `scripts/generate_flipbooks.py`, `test/verify/scripts/verify_generator_build.sh` | 构建脚本不再依赖 `/tmp/generate_flipbooks.py` |
| T02 | P1 | 树结构数据输出 | `tree.json` 与增强版 `manifest.json` | `scripts/generate_flipbooks.py`, `html/_data/tree.json`, `html/_data/manifest.json` | 树节点数与知识点总数一致 |
| T03 | P1 | 页数据结构升级 | 带 `ownerId/pageRange` 的 `page-data` | `scripts/generate_flipbooks.py`, `html/_data/page-data/*.json` | 每个知识点都能映射到有效页码范围 |
| T04 | P1 | Flipbook 双栏骨架 | 左侧目录 + 右侧阅读区 | `scripts/generate_flipbooks.py`, `html/math/*/*/*/flipbook/index.html`, `html/_assets/css/main.css` | 桌面端双栏、移动端抽屉 |
| T05 | P1 | Reader 目录联动 | 点击树节点跳页 / 翻页高亮同步 | `html/_assets/js/reader.js`, `html/_assets/css/main.css` | 跳转准确、刷新后状态可恢复 |
| T06 | P1 | 树状目录验证补强 | 树与页数据校验 | `test/verify/scripts/verify_generated_site.sh` | 节点、页码、引用完整 |
| T07 | P2 | 交互内容 DSL 试点 | 试点 Markdown 中出现结构化互动块 | `content/math/grade-7/volume-1/01-有理数/02-数轴.md`, `content/math/grade-7/volume-1/03-一元一次方程/03-一元一次方程的基本解法.md` | Markdown 能被稳定解析 |
| T08 | P2 | 交互数据生成 | `page-data` 带 `interactives` | `scripts/generate_flipbooks.py`, `html/_data/page-data/*.json` | JS 关闭时 fallback 仍存在 |
| T09 | P2 | 前端互动运行时 | 分步揭示 / 答案校验 | `html/_assets/js/interactive.js`, `html/_assets/css/main.css` | 试点知识点交互可用 |
| T10 | P2 | 搜索索引增强 | `exampleText` / `keywords` | `scripts/generate_flipbooks.py`, `html/_data/search-core.json`, `html/_assets/js/search.js` | 可按例题关键词检索 |
| T11 | P3 | 几何 DSL 与 SVG 渲染器 | 几何专用输出链路 | `scripts/render_geometry.py`, `scripts/generate_flipbooks.py` | 试点图示正确生成 SVG |
| T12 | P3 | 几何章节迁移与校验 | Mermaid 逐步下线 | `content/math/grade-7/volume-1/04-几何图形初步/01-点-线-面-体.md`, `html/_data/mermaid-errors.json`, `test/verify/scripts/verify_generated_site.sh` | 试点章节不再依赖 Mermaid fallback |

---

## 9. 推荐实施顺序

建议按以下顺序推进：

1. `T01 -> T06`：先把阅读骨架和树状目录打通；
2. `T07 -> T10`：再做互动示例试点；
3. `T11 -> T12`：最后替换几何图生成方案。

这样安排的原因是：

- P1 是整体交互壳层；
- P2 依赖 P1 的稳定容器与数据结构；
- P3 虽然相对独立，但更适合在生成链路稳定后替换。

---

## 10. 每阶段完成后的 review 要点

每完成一项任务，都建议对照以下问题 review：

1. 是否仍然遵循“生成驱动而非手改 HTML”的原则；
2. 是否补齐了对应的验证逻辑；
3. 是否保留了静态 fallback；
4. 是否扩大了范围但没有同步调整任务表；
5. 是否还能在纯静态托管环境下正常运行。

如果后续确认进入开发阶段，建议以本文第 8 节任务表为主线逐项推进，并在每个任务完成后同步更新本文状态。
