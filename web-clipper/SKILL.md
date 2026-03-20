---
name: web-clipper
description: >
  从浏览器已打开的网页中提取完整内容（文字+图片），生成结构化 Markdown 文档。
  使用 Chrome DevTools MCP 操作已登录页面，下载原图，调用豆包模型理解图片内容。
  触发场景：用户说"提取这个页面"、"把这篇文章保存下来"、"clipper"、"clip"、
  "抓取网页内容"、"保存网页为markdown"、"提取网页知识"、"保存这个页面"等。
  不要在用户只是浏览或讨论网页时触发——只在明确要求提取/保存时触发。
---

# Web Clipper — 网页内容提取与知识归档

将浏览器中已打开的网页（含需登录页面）提取为结构化 Markdown + 原图，作为 AI Coding 知识输入。

## 前置条件与环境安装

触发 skill 后，按以下顺序逐项检查。如果某项缺失，**先帮用户安装/配置，再继续工作流程**。

### 1. Node.js（npx 可用）

检查：`which npx`

如果不存在，提示用户安装 Node.js（推荐 nvm）：
```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash
source ~/.bashrc
nvm install --lts
```

### 2. Chrome DevTools MCP

检查：确认 `~/.claude/mcp.json` 中是否已配置 `chrome-devtools`。

如果未配置，帮用户写入配置：
```bash
# 如果 mcp.json 不存在，创建它；如果已存在，合并 chrome-devtools 条目
```

需要写入的 JSON 内容（合并到 `mcpServers` 下）：
```json
{
  "chrome-devtools": {
    "type": "stdio",
    "command": "npx",
    "args": ["-y", "chrome-devtools-mcp@latest", "--browser-url=http://127.0.0.1:9223"],
    "env": {}
  }
}
```

写入后提示用户：**需要重启 Claude Code 会话才能加载新的 MCP 配置**。

### 3. Chrome 调试浏览器

检查：`curl -s http://127.0.0.1:9223/json/version`

如果端口未监听，帮用户启动调试浏览器：

**Linux（有 DISPLAY / VNC 环境）：**
```bash
DISPLAY=:1 google-chrome \
  --remote-debugging-port=9223 \
  --user-data-dir=/tmp/chrome-debug-profile-9223 \
  --no-first-run --no-default-browser-check \
  "about:blank" &>/dev/null &
```

**macOS：**
```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9223 \
  --user-data-dir=/tmp/chrome-debug-profile-9223 \
  --no-first-run --no-default-browser-check \
  "about:blank" &>/dev/null &
```

启动后验证：`curl -s http://127.0.0.1:9223/json/version` 应返回 JSON。

然后告诉用户在这个浏览器中打开目标页面并完成登录。

### 4. ARK_API_KEY 环境变量（图片理解用）

检查：`echo $ARK_API_KEY`

如果为空，提示用户：
> 图片理解功能需要豆包模型 API Key。请在火山引擎控制台获取 API Key，然后设置环境变量：
> `export ARK_API_KEY="your-key-here"`（建议写入 `~/.bashrc` 或 `~/.zshrc`）

**如果文章没有图片，此项可跳过。**

### 5. Python 环境与依赖

检查：skill 的 scripts 目录下的 Python 脚本需要 `openai` 和 `requests`。

在当前项目目录安装：
```bash
# 确保 requirements.txt 包含 openai 和 requests
uv venv  # 如果还没有虚拟环境
source .venv/bin/activate
uv pip install -i https://pypi.tuna.tsinghua.edu.cn/simple openai requests
```

**如果文章没有图片，此项可跳过。**

## 路径约定

- **Skill 脚本目录**: `~/.claude/skills/web-clipper/scripts/`
- **输出目录**: 当前项目目录下的 `output/{slug}/`
- `{slug}` 从文章标题生成，用英文小写 + 短横线，例如 `canvas-vs-webgl`（目录名需兼容所有文件系统）
- **最终 Markdown 文件名**：使用文章中文标题（如 `关键词推广指南.md`），便于人类快速识别
- **图片文件名**：使用中文语义描述（如 `搜索卡位操作界面.png`），从文档上下文提炼

## 工作流程

### Step 1: 定位目标页面

1. 调用 `list_pages` 列出浏览器中所有已打开的页面
   - **注意**：如果之前选中的页面已被关闭，`list_pages` 可能报错。此时直接用 `new_page` 打开目标 URL 即可绕过。
2. 在列表中搜索用户提供的 URL（匹配域名+路径即可，忽略 query 参数差异）
3. **如果找到**：用 `select_page` 选中该页面
4. **如果没找到**：用 `new_page` 在调试浏览器中打开该 URL，然后等待页面加载完成
5. 对于可能有懒加载图片的页面，用 `evaluate_script` 分步滚动触发加载：
   ```javascript
   async () => {
     const step = window.innerHeight;
     for (let y = 0; y < document.body.scrollHeight; y += step) {
       window.scrollTo(0, y);
       await new Promise(r => setTimeout(r, 300));
     }
     window.scrollTo(0, 0);
     return { scrolled: true };
   }
   ```

### Step 2: 提取页面内容（三级提取策略）

采用三级策略，从最高效到最智能依次尝试：

#### Level 1: 查阅站点适配器知识库

读取 `~/.claude/skills/web-clipper/site-adapters.md`，检查当前页面的域名是否命中已有适配器。

- **如果命中**：按适配器记录的正文根选择器、特殊处理规则编写内联提取脚本，通过 `evaluate_script` 执行。
- **如果未命中**：进入 Level 2。

#### Level 2: 执行通用提取脚本

读取 `~/.claude/skills/web-clipper/scripts/extract_content.js` 的内容，通过 `evaluate_script` 在浏览器中执行。

检查返回结果：
- 如果 `site` 不是 `fallback` 且 `elementCount` 合理（≥ 5）→ 使用该结果
- 如果 `site` 为 `fallback` 或 `elementCount` 过少 → 进入 Level 3

#### Level 3: DOM 探测协议（自主适配未知站点）

当 Level 1 和 Level 2 都未能有效提取时，Claude 自主探测页面 DOM 结构：

**第一步：广度探测**

用 `evaluate_script` 查询页面中可能是正文容器的元素：

```javascript
() => {
  const keywords = ['content', 'article', 'editor', 'post', 'doc', 'main', 'body', 'text', 'entry'];
  const results = [];
  document.querySelectorAll('*').forEach(el => {
    const cls = (el.className || '').toString().toLowerCase();
    const id = (el.id || '').toLowerCase();
    const matched = keywords.some(k => cls.includes(k) || id.includes(k));
    if (matched && el.innerText.length > 200) {
      results.push({
        tag: el.tagName,
        id: el.id,
        className: (el.className || '').toString().substring(0, 100),
        textLength: el.innerText.length,
        childCount: el.children.length
      });
    }
  });
  return results.sort((a, b) => b.textLength - a.textLength).slice(0, 10);
}
```

**第二步：确认正文容器**

从返回结果中选择 `textLength` 最长且不是 `BODY`/`HTML` 的元素作为候选正文根节点。

**第三步：结构探测**

检查正文根节点内部的 DOM 特征——是否有自定义组件（tab 容器、手风琴、自定义代码高亮等）：

```javascript
(rootSelector) => {
  const root = document.querySelector(rootSelector);
  if (!root) return { error: 'root not found' };
  const tags = {};
  root.querySelectorAll('*').forEach(el => {
    const tag = el.tagName.toLowerCase();
    tags[tag] = (tags[tag] || 0) + 1;
  });
  // 检查自定义组件
  const customComponents = [];
  root.querySelectorAll('[class*="tab"], [class*="collapse"], [class*="accordion"]').forEach(el => {
    customComponents.push({
      tag: el.tagName,
      className: (el.className || '').toString().substring(0, 100),
      childCount: el.children.length
    });
  });
  return { tagDistribution: tags, customComponents, totalElements: root.querySelectorAll('*').length };
}
```

**第四步：编写内联提取脚本**

根据探测结果，编写针对该站点的提取逻辑（处理标题、段落、代码块、图片、表格等），通过 `evaluate_script` 执行。

**第五步：验证提取结果**

检查 `elementCount` 是否合理、代码块是否完整、图片是否被捕获。如果不满意，调整脚本重试。

---

**提取结果 JSON 格式**（所有 Level 统一）：

```json
{
  "meta": { "title": "...", "author": "...", "url": "...", "publishTime": "..." },
  "site": "wechat|zhihu|juejin|volcengine|generic|custom",
  "imageCount": 4,
  "elements": [
    { "type": "heading", "level": 2, "content": "..." },
    { "type": "paragraph", "content": "...", "emphasis": "strong|em|null" },
    { "type": "code_block", "language": "js", "content": "..." },
    { "type": "image", "src": "https://...", "alt": "...", "index": 0 },
    { "type": "blockquote", "content": "..." },
    { "type": "table", "rows": [["col1", "col2"], ...] }
  ]
}
```

将返回的 JSON 保存为 `output/{slug}/content.json`。

**代码块清理（通用）**：所有站点的代码块都需要清理零宽字符（`U+200B`、`U+FEFF`）和多余行号注入。微信公众号尤其严重，但其他站点也可能存在。

### Step 2.5: 目录型文档检测与批量提取

**触发条件**：用户明确指出「这是目录型文档」/「提取整个目录」，或 Claude 检测到页面属于 Wiki/知识库类型（侧边栏存在树形目录导航）。

此步骤替代对单页的简单提取，改为遍历目标节点下的整棵文档子树。

> **设计原则**：不从页面正文中追踪链接（不可控、空文件夹丢信息），而是从侧边栏目录树获取完整的文档层级结构。

#### Step 2.5.1: 读取目录树

用 `evaluate_script` 获取侧边栏所有目录项及其层级：

```javascript
() => {
  const items = document.querySelectorAll('.portal-tree-selection-target');
  const result = [];
  items.forEach(item => {
    const id = item.getAttribute('data-rbd-draggable-id');
    const text = item.innerText.trim();
    if (!text || !id) return;
    // 通过文本节点的实际 x 坐标确定层级（每级缩进 16px）
    let textX = 0;
    item.querySelectorAll('span').forEach(span => {
      if (span.innerText.trim().length > 3) {
        const rect = span.getBoundingClientRect();
        if (rect.x > 0 && (textX === 0 || rect.x < textX)) {
          textX = Math.round(rect.x);
        }
      }
    });
    result.push({ text, id, textX, dataIndex: item.getAttribute('data-index') });
  });
  return result;
}
```

**层级计算**：`level = (textX - minTextX) / 16`，其中 `minTextX` 为所有节点的最小 textX 值。

**虚拟滚动注意**：如果目录很长（超出侧边栏可视区域），需要滚动侧边栏容器分段获取，类似正文虚拟滚动策略。

输出保存为 `output/{slug}/catalog_tree.json`。

#### Step 2.5.2: 确定提取范围

1. 在目录树中找到**目标节点**（当前页面 URL 中的节点 ID 匹配 `data-rbd-draggable-id`）
2. 记录目标节点的 `level` 为 `targetLevel`
3. 从目标节点的下一个节点开始遍历，所有 `level > targetLevel` 的**连续**节点都是其后代
4. 遇到 `level <= targetLevel` 的节点时停止——该节点是目标的兄弟或更高层级

示例（关键词推广案例）：
```
L1 二、我要推广 (textX=72)
  L2 00-关键词推广 (textX=88) ← 目标节点, targetLevel=2
    L3 趋势AI内测报名表 (textX=104) ← 后代
    L3 趋势速递&趋势明星 (textX=104) ← 后代
    L3 产品手册 (textX=104) ← 后代（文件夹）
    L3 洞察工具 (textX=104) ← 后代（文件夹）
    L3 投放指南 (textX=104) ← 后代（文件夹）
    L3 福利活动 (textX=104) ← 后代
  L2 01-人群推广 (textX=88) ← 停止！level <= targetLevel
```

**展开折叠的文件夹**：如果目录中某些文件夹节点处于折叠状态（其子节点不可见），需要点击展开箭头或通过其他方式展开后重新读取目录树，以获取完整的后代列表。

输出：待提取文档列表 `[{name, id, level}, ...]`。

#### Step 2.5.3: 逐文档提取

对每个待提取文档：

1. `navigate_page` 到 `https://alidocs.dingtalk.com/i/nodes/{id}`
2. 等待 iframe 加载（`wait_for` 目标文档标题）
3. **检测是否为空文件夹**：
   - 页面显示 "0 words" 或 iframe 内无 `article.body-editor-content` 内容
   - 如果是空文件夹：**跳过提取**（其子文档已在目录树中，会被单独提取）
   - 如果有内容：使用虚拟滚动提取法提取内容
4. 保存为 `output/{slug}/sub_docs/{序号}_{中文标题}.json`

#### Step 2.5.4: 合并内容

将主文档和所有子文档的提取结果合并：

1. 主文档的 `content.json` 作为基础
2. 各子文档按目录树顺序追加，保留层级信息
3. 子文档的标题根据其在目录树中的层级映射到 Markdown 标题级别
4. 所有图片统一编入 `image_urls.json`（index 全局递增，避免冲突）
5. 最终合并后的内容用于后续 Step 3（下载图片）和 Step 5（生成 Markdown）

---

### Step 3: 下载图片

**如果没有图片（imageCount == 0），跳过 Step 3 和 Step 4。**

从提取结果中筛选所有 `type: "image"` 元素，保存为 `output/{slug}/image_urls.json`。

#### Step 3.1: 语义化图片命名

在下载之前，Claude 根据文档上下文为每张图片生成**中文语义化文件名**：

1. 遍历提取结果的 elements 数组，定位每张 image 元素
2. 收集上下文信息：最近的前置 heading、相邻段落的关键描述
3. 生成中文命名 `{语义描述}.{ext}`，规则：
   - 使用中文描述图片内容，不超过 20 个汉字
   - 从前置标题 + 相邻段落提炼关键词
   - 同标题下多张图追加 `-1`, `-2` 后缀
   - 保留原始扩展名（从 URL 推断，默认 png）
   - 示例：`关键词推广演变图.png`、`搜索卡位操作界面.png`、`趋势明星客户案例.jpg`
4. 保存命名映射到 `output/{slug}/image_names.json`：
   ```json
   [
     {"index": 0, "src": "原始URL", "filename": "关键词推广演变图.png", "context": "一、什么是关键词推广？"},
     {"index": 1, "src": "原始URL", "filename": "搜索卡位操作界面.png", "context": "三、操作指南 > 搜索卡位"}
   ]
   ```

#### Step 3.2: 两级下载策略

根据图片 URL 特征选择下载策略：

**策略一：浏览器重定向法**（优先，适用于需登录/复杂认证的站点）

适用场景：图片 src 是相对路径（如 `/core/api/...`），或 `site-adapters.md` 标注了「需浏览器重定向下载」，或 cookie-based curl 返回 302/403。

```
对每张图片：
1. 用 new_page 在浏览器中打开完整图片 URL（浏览器有完整 session，自动处理认证）
2. 浏览器完成 302 重定向后，从返回的页面列表中读取最终 CDN URL（带签名参数）
3. 用 Bash 执行 curl -s -L -o {语义文件名} "{CDN URL}" 下载原图
4. 用 close_page 关闭图片标签页
```

原理：浏览器拥有完整 session，访问需认证的图片 URL 时服务器会 302 到带签名的 CDN 地址，该 CDN 地址自带认证参数，可直接 curl 下载。

**策略二：Cookie-based curl**（回退，适用于简单认证站点）

适用场景：微信公众号（`mmbiz.qpic.cn`）、绝对 URL 的 CDN 图片等。

```bash
source .venv/bin/activate
python ~/.claude/skills/web-clipper/scripts/download_images.py \
  --urls-file output/{slug}/image_urls.json \
  --output-dir output/{slug}/images \
  --cookies "{从浏览器获取的cookie}" \
  --base-url "{页面URL}" \
  --names-file output/{slug}/image_names.json
```

获取 cookie：`evaluate_script: () => document.cookie`

**策略选择逻辑**：
- 图片 src 是相对路径 / site-adapters.md 标注需浏览器下载 → 策略一
- 图片 src 是绝对 CDN URL → 先尝试策略二，失败则回退策略一
- 混合情况（部分相对、部分绝对）→ 逐张判断

下载完成后，保存 `output/{slug}/images/_download_results.json` 记录每张图片的下载映射。

### Step 4: 图片理解（豆包模型）

```bash
python ~/.claude/skills/web-clipper/scripts/understand_images.py \
  --images-dir output/{slug}/images \
  --context "{文章标题和简要主题}" \
  --output output/{slug}/image_descriptions.json \
  --download-results output/{slug}/images/_download_results.json
```

### Step 5: 生成 Markdown

```bash
python ~/.claude/skills/web-clipper/scripts/generate_markdown.py \
  --content output/{slug}/content.json \
  --image-descriptions output/{slug}/image_descriptions.json \
  --output "output/{slug}/{中文标题}.md" \
  --images-rel-dir images
```

输出文件使用中文标题命名（如 `关键词推广指南.md`），便于人类识别。

**注意**：generate_markdown 生成的初稿可能需要人工润色（尤其是代码块格式和图片描述文字）。Claude 应读取生成的 Markdown 进行质量检查并修正问题后再输出最终版。

### Step 6: 质量检查

1. 读取生成的 `{中文标题}.md`，检查：
   - 标题和元信息是否完整
   - 正文内容是否连贯（无乱码、无丢段）
   - 代码块语法是否正确（无混入行号、无多余空行）
   - 图片引用路径是否正确
   - 图片描述是否合理

2. 如有问题，直接修正 Markdown 内容

3. 向用户报告完成情况：
   - 文章标题
   - 提取的内容量（段落数、代码块数、图片数）
   - 输出路径
   - Token 用量（如有图片理解）
   - 使用的提取策略级别（Level 1/2/3）

### Step 7: 自进化——记录新站点适配器

**触发条件**：本次提取使用了 Level 3（DOM 探测协议）且最终提取成功（Step 6 质量检查通过）。

**操作**：

1. 读取 `~/.claude/skills/web-clipper/site-adapters.md`
2. 追加一个新的站点适配器条目，包含以下信息：
   - **站点 ID**：用域名关键词命名，如 `volcengine-docs`、`medium`、`notion`
   - **域名匹配**：URL 模式，如 `*.volcengine.com/docs/*`
   - **正文根选择器**：探测到的正文容器 CSS 选择器
   - **元信息提取**：标题、作者的获取方式
   - **特殊处理**：自定义组件的处理逻辑（如 tab 容器、手风琴、自定义代码高亮等）
   - **代码块清理**：该站点特有的清理规则
   - **首次适配时间**：当前日期
3. 写入文件

**如果本次是 Level 1 命中但发现了新的 DOM 特征**（例如同一站点新出现的组件），则更新已有条目而非新建。

> 此步骤使 skill 越用越聪明：第一次遇到新站点需要探测，之后再遇到同域名的页面直接复用经验。

## 输出结构

```
output/{slug}/
├── {中文标题}.md                  # 最终 Markdown 文档（中文文件名）
├── content.json                  # 结构化提取结果
├── image_urls.json               # 图片 URL 列表
├── image_names.json              # 语义化命名映射
├── image_descriptions.json       # 图片理解结果
└── images/                       # 原图（中文语义化文件名）
    ├── 关键词推广演变图.png
    ├── 搜索卡位操作界面.png
    └── _download_results.json    # 下载结果映射
```

### 命名规范

- **目录 `{slug}`**：从文章标题生成，英文小写+短横线（如 `keyword-promotion-guide`），用于目录名兼容所有文件系统
- **最终 Markdown 文件**：使用文章中文标题命名（如 `关键词推广指南.md`），便于人类快速识别
- **图片文件**：使用中文语义描述命名（如 `搜索卡位操作界面.png`），从文档上下文提炼
- **中间数据文件**（`.json`）：保持英文命名，供脚本读取

## 站点适配

### 内置适配（extract_content.js，Level 2）

| 站点 | 正文选择器 | 备注 |
|------|-----------|------|
| 微信公众号 | `#js_content` | 图片可能用 `data-src` 懒加载 |
| 知乎 | `.Post-RichTextContainer` | |
| 掘金 | `.article-content` | |
| CSDN | `#content_views` | |
| 通用 | `article`, `main`, `.markdown-body` 等 | 按优先级逐个尝试 |

### 自动学习的适配（site-adapters.md，Level 1）

更多站点的适配经验记录在 `~/.claude/skills/web-clipper/site-adapters.md` 中，该文件由 skill 在 Step 7 自动维护。每次成功适配新站点后自动追加。

查阅该文件可了解已积累的站点适配经验。

## 注意事项

- 提取前确保页面已完全加载（等待 networkidle 或手动确认）
- 对于长页面，先滚动到底部触发懒加载，再提取
- 微信公众号的图片域名是 `mmbiz.qpic.cn`，需要携带 cookie 下载
- 如果文章没有图片，跳过图片下载和理解步骤，直接生成 Markdown
- 所有站点的代码块提取后都应清理零宽字符（`U+200B`、`U+FEFF`），这是通用问题而非仅限于某个站点
- `list_pages` 在之前选中的页面被用户关闭后可能报错，此时直接使用 `new_page` 打开目标 URL 即可绕过
