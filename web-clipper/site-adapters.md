# Web Clipper 站点适配器知识库

> 此文件由 web-clipper skill 自动维护。每次成功适配新站点后自动追加记录。
> Claude 在执行 web-clipper 时会先查阅此文件，复用已有适配经验。

---

## volcengine-docs

- **域名匹配**：`*.volcengine.com/docs/*`
- **正文根选择器**：`.zone-container.editor-kit-container`
- **元信息提取**：
  - 标题：正文内第一个 H1，或 `document.title`
  - 作者：`火山引擎`（文档站统一作者）
- **特殊处理**：
  - 多语言代码标签页：`doc-tabs-container` 组件，tab 标题在 `.doc-tabs-tab-title`，代码内容在 `.doc-tabs-editable-container`
  - 需将每个 tab 提取为独立的 code_block，language 从 tab 标题映射（Python→python, Curl→bash, Go→go, Java→java, Node.js→javascript）
  - 页面使用自定义编辑器组件 `volc-doceditor`，标准 `extract_content.js` 无法命中正文区域
- **代码块清理**：包含零宽字符 U+200B，需在提取后清理
- **首次适配**：2026-03-13

---

## dingtalk-docs (钉钉文档/Wiki)

- **域名匹配**：`alidocs.dingtalk.com/i/nodes/*`
- **正文根选择器**：iframe `#wiki-doc-iframe` 内的 `article.body-editor-content`
- **元信息提取**：
  - 标题：iframe 内 `h4` 标题，或页面 `document.title`（格式为 `{标题} · DingTalk Docs`）
  - 作者：iframe 内元信息区域的用户名
  - 创建时间/浏览量：iframe 内元信息区域
- **特殊处理**：
  - **虚拟滚动**：内容在 iframe 内使用虚拟化渲染，仅可见区域的 DOM 节点存在。必须使用「滚动-提取-去重」策略：找到 iframe 内 `scrollHeight` 最大的 div 容器，以 400px 步长逐步滚动，每次暂停 300ms 后提取当前可见的元素，用 `Set` 按内容前缀去重
  - **滚动容器定位**：在 iframe `contentDocument` 中搜索 `scrollHeight > clientHeight + 500 && scrollHeight > 2000` 的 div
  - **去重键策略**：`h:` + 标题前80字符、`p:` + 段落前80字符、`img:` + src前100字符、`t:` + 表格内容前80字符
  - **iframe 访问**：通过 `document.getElementById('wiki-doc-iframe').contentDocument` 获取 iframe 文档对象
- **目录树遍历模式**（用于批量提取 Wiki 文档，替代旧的页面内链接追踪）：
  - 侧边栏使用 React Virtualized，目录项选择器为 `.portal-tree-selection-target`
  - 每项有 `data-rbd-draggable-id` 属性，对应文档 URL 中的节点 ID
  - **层级检测**：通过 `getBoundingClientRect().x` 获取文本节点的实际 x 坐标
    - 每级缩进 16px（实测：L1=72px, L2=88px, L3=104px）
    - 计算公式：`level = (textX - minTextX) / 16`
  - **子节点范围**：目标节点后所有 `level > targetLevel` 的连续节点即为其后代，遇到 `level <= targetLevel` 时停止
  - **空文件夹检测**：页面显示 "0 words" 或 iframe 内无 `article.body-editor-content` 内容 → 跳过提取（其子文档已在目录树中，会被单独访问）
  - **文档 URL 模式**：`https://alidocs.dingtalk.com/i/nodes/{data-rbd-draggable-id}`
  - **导航方式**：直接 `navigate_page` 到 URL（不点击侧边栏，click 不生效）
  - **虚拟滚动注意**：如果目录很长（超出侧边栏视口），需滚动侧边栏容器分段获取所有节点
- **图片处理**：
  - 部分图片使用相对路径 `/core/api/resources/img/...`，需拼接 `https://alidocs.dingtalk.com` 为完整 URL
  - 部分图片使用 `alidocs.oss-cn-zhangjiakou.aliyuncs.com` 绝对路径
  - 虚拟滚动下需在每个滚动位置提取图片 src，避免获取到占位符
  - **下载方式**：必须使用浏览器重定向法（cookie-based curl 会被 302 到 `noAuth.png`）。用 `new_page` 打开图片 URL → 浏览器 302 到带签名的 CDN URL（`alidocs2-zjk-cdn.dingtalk.com/...?Signature=...`）→ curl 下载签名 URL
- **代码块清理**：无特殊需求
- **首次适配**：2026-03-14
