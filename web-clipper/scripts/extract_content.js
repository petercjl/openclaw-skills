/**
 * extract_content.js
 * 在浏览器中通过 Chrome DevTools MCP evaluate_script 执行
 * 提取页面正文内容，返回结构化 JSON
 *
 * 使用方式：将整个文件内容作为 evaluate_script 的 function 参数
 */
(() => {
  // === 1. 识别正文区域 ===
  function findContentRoot() {
    // 微信公众号
    const wechat = document.getElementById('js_content');
    if (wechat) return { root: wechat, site: 'wechat' };

    // 知乎
    const zhihu = document.querySelector('.Post-RichTextContainer, .RichContent-inner');
    if (zhihu) return { root: zhihu, site: 'zhihu' };

    // 掘金
    const juejin = document.querySelector('.article-content, .markdown-body');
    if (juejin) return { root: juejin, site: 'juejin' };

    // CSDN
    const csdn = document.getElementById('content_views');
    if (csdn) return { root: csdn, site: 'csdn' };

    // 通用：article > main > .content > .post-body 等
    const candidates = [
      'article', 'main', '[role="main"]',
      '.post-content', '.article-body', '.entry-content',
      '.post-body', '.content-body', '.markdown-body'
    ];
    for (const sel of candidates) {
      const el = document.querySelector(sel);
      if (el && el.innerText.length > 200) return { root: el, site: 'generic' };
    }

    // 最后兜底：body
    return { root: document.body, site: 'fallback' };
  }

  // === 2. 获取页面元信息 ===
  function getMeta() {
    const title =
      document.getElementById('activity-name')?.innerText.trim() ||  // 微信
      document.querySelector('h1.Post-Title')?.innerText.trim() ||   // 知乎
      document.querySelector('h1.article-title')?.innerText.trim() || // 掘金
      document.querySelector('h1')?.innerText.trim() ||
      document.title;

    const author =
      document.getElementById('js_name')?.innerText.trim() ||       // 微信
      document.querySelector('.AuthorInfo-name')?.innerText.trim() || // 知乎
      document.querySelector('.username')?.innerText.trim() ||
      '';

    const publishTime =
      document.getElementById('publish_time')?.innerText.trim() ||   // 微信
      document.querySelector('time')?.getAttribute('datetime') ||
      document.querySelector('.publish-time, .time, .date')?.innerText.trim() ||
      '';

    return { title, author, publishTime, url: location.href };
  }

  // === 3. 解析 DOM 节点为结构化元素 ===
  let imageIndex = 0;

  function parseNode(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = node.textContent.trim();
      if (!text) return [];
      return [{ type: 'text', content: text }];
    }

    if (node.nodeType !== Node.ELEMENT_NODE) return [];

    const tag = node.tagName;
    const style = window.getComputedStyle(node);

    // 跳过不可见元素
    if (style.display === 'none' || style.visibility === 'hidden') return [];

    // 标题
    if (/^H[1-6]$/.test(tag)) {
      return [{ type: 'heading', level: parseInt(tag[1]), content: node.innerText.trim() }];
    }

    // 代码块
    if (tag === 'PRE') {
      const code = node.querySelector('code');
      // 清理零宽字符（U+200B, U+FEFF）——多个站点都存在此问题
      const text = (code || node).innerText.replace(/[\u200B\uFEFF]/g, '');
      // 尝试从 class 提取语言
      const langClass = (code || node).className.match(/lang(?:uage)?-(\w+)/);
      const language = langClass ? langClass[1] : '';
      return [{ type: 'code_block', language, content: text }];
    }

    // 行内代码（直接子级的 code，不在 pre 内）
    if (tag === 'CODE' && node.parentElement?.tagName !== 'PRE') {
      return [{ type: 'inline_code', content: node.innerText }];
    }

    // 图片
    if (tag === 'IMG') {
      const src = node.getAttribute('data-src') || node.getAttribute('data-original') || node.src;
      if (!src || src.length < 10) return [];
      const width = node.naturalWidth || parseInt(node.getAttribute('width')) || 0;
      const height = node.naturalHeight || parseInt(node.getAttribute('height')) || 0;
      // 过滤小图标（宽高都小于 50px 的）
      if (width > 0 && height > 0 && width < 50 && height < 50) return [];
      const alt = node.alt || '';
      const idx = imageIndex++;
      return [{ type: 'image', src, alt, index: idx, width, height }];
    }

    // 引用块
    if (tag === 'BLOCKQUOTE') {
      return [{ type: 'blockquote', content: node.innerText.trim() }];
    }

    // 分割线
    if (tag === 'HR') {
      return [{ type: 'hr' }];
    }

    // 无序列表
    if (tag === 'UL') {
      const items = Array.from(node.querySelectorAll(':scope > li')).map(li => li.innerText.trim());
      return [{ type: 'unordered_list', items }];
    }

    // 有序列表
    if (tag === 'OL') {
      const items = Array.from(node.querySelectorAll(':scope > li')).map(li => li.innerText.trim());
      return [{ type: 'ordered_list', items }];
    }

    // 表格
    if (tag === 'TABLE') {
      const rows = Array.from(node.querySelectorAll('tr')).map(tr =>
        Array.from(tr.querySelectorAll('th, td')).map(cell => cell.innerText.trim())
      );
      return [{ type: 'table', rows }];
    }

    // 段落 — 需要处理内部的 strong/em/code/img 混合内容
    if (tag === 'P') {
      const elements = [];
      // 先检查内部是否有图片
      const imgs = node.querySelectorAll('img');
      if (imgs.length > 0) {
        imgs.forEach(img => {
          elements.push(...parseNode(img));
        });
      }

      const text = node.innerText.trim();
      if (text) {
        // 检查是否有 strong/em 标记
        const hasStrong = node.querySelector('strong, b');
        const hasEm = node.querySelector('em, i');
        elements.unshift({
          type: 'paragraph',
          content: text,
          emphasis: hasStrong ? 'strong' : (hasEm ? 'em' : null)
        });
      }
      return elements;
    }

    // Section / div 等容器：递归子节点
    if (['SECTION', 'DIV', 'SPAN', 'FIGURE', 'FIGCAPTION'].includes(tag)) {
      const results = [];
      for (const child of node.children) {
        results.push(...parseNode(child));
      }
      return results;
    }

    // 默认：提取文本
    const text = node.innerText?.trim();
    if (text) {
      return [{ type: 'paragraph', content: text }];
    }
    return [];
  }

  // === 4. 执行提取 ===
  const { root, site } = findContentRoot();
  const meta = getMeta();
  const elements = [];

  for (const child of root.children) {
    elements.push(...parseNode(child));
  }

  // === 5. 合并连续的纯文本段落（去重） ===
  const merged = [];
  for (const el of elements) {
    // 跳过空内容
    if (el.type === 'paragraph' && !el.content) continue;
    if (el.type === 'text' && !el.content) continue;
    merged.push(el);
  }

  return {
    meta,
    site,
    elementCount: merged.length,
    imageCount: imageIndex,
    elements: merged
  };
})()
