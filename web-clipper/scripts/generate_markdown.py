#!/usr/bin/env python3
"""
generate_markdown.py
将提取的结构化内容 + 图片理解结果组装为 Markdown 文档

用法:
  python scripts/generate_markdown.py \
    --content content.json \
    --image-descriptions image_descriptions.json \
    --output output/article/article.md
"""
import argparse
import json
import os
import sys
from datetime import datetime


def element_to_markdown(el: dict, image_desc_map: dict, images_rel_dir: str) -> str:
    """将单个结构化元素转为 Markdown"""
    t = el['type']

    if t == 'heading':
        level = el.get('level', 2)
        return f"\n{'#' * level} {el['content']}\n"

    if t == 'paragraph':
        content = el['content']
        emphasis = el.get('emphasis')
        if emphasis == 'strong' and len(content) < 80:
            return f"\n**{content}**\n"
        return f"\n{content}\n"

    if t == 'code_block':
        lang = el.get('language', '')
        return f"\n```{lang}\n{el['content']}\n```\n"

    if t == 'inline_code':
        return f"`{el['content']}`"

    if t == 'image':
        idx = el.get('index', 0)
        alt = el.get('alt', '')
        desc_info = image_desc_map.get(idx, {})
        filename = desc_info.get('filename', f"img_{idx:03d}.png")
        description = desc_info.get('description', '')
        img_path = f"{images_rel_dir}/{filename}"

        lines = [f"\n![{alt or f'图片 {idx+1}'}]({img_path})\n"]
        if description:
            lines.append(f"*{description}*\n")
        return '\n'.join(lines)

    if t == 'blockquote':
        lines = el['content'].split('\n')
        quoted = '\n'.join(f"> {line}" for line in lines)
        return f"\n{quoted}\n"

    if t == 'hr':
        return "\n---\n"

    if t == 'unordered_list':
        items = el.get('items', [])
        return '\n' + '\n'.join(f"- {item}" for item in items) + '\n'

    if t == 'ordered_list':
        items = el.get('items', [])
        return '\n' + '\n'.join(f"{i+1}. {item}" for i, item in enumerate(items)) + '\n'

    if t == 'table':
        rows = el.get('rows', [])
        if not rows:
            return ''
        lines = []
        # 表头
        lines.append('| ' + ' | '.join(rows[0]) + ' |')
        lines.append('| ' + ' | '.join('---' for _ in rows[0]) + ' |')
        for row in rows[1:]:
            lines.append('| ' + ' | '.join(row) + ' |')
        return '\n' + '\n'.join(lines) + '\n'

    if t == 'text':
        return el.get('content', '')

    return el.get('content', '')


def main():
    parser = argparse.ArgumentParser(description='生成 Markdown 文档')
    parser.add_argument('--content', required=True, help='结构化内容 JSON')
    parser.add_argument('--image-descriptions', default='', help='图片理解结果 JSON')
    parser.add_argument('--output', required=True, help='输出 Markdown 路径')
    parser.add_argument('--images-rel-dir', default='images', help='Markdown 中引用图片的相对目录')
    args = parser.parse_args()

    # 读取内容
    with open(args.content, 'r', encoding='utf-8') as f:
        data = json.load(f)

    meta = data.get('meta', {})
    elements = data.get('elements', [])

    # 读取图片描述
    image_desc_map = {}
    if args.image_descriptions and os.path.exists(args.image_descriptions):
        with open(args.image_descriptions, 'r', encoding='utf-8') as f:
            desc_data = json.load(f)
        for img in desc_data.get('images', []):
            image_desc_map[img['index']] = img

    # 组装 Markdown
    md_lines = []

    # 标题和元信息
    title = meta.get('title', '未知标题')
    md_lines.append(f"# {title}\n")
    md_lines.append(f"> **来源**: {meta.get('url', '')}")
    if meta.get('author'):
        md_lines.append(f"> **作者**: {meta['author']}")
    if meta.get('publishTime'):
        md_lines.append(f"> **发布时间**: {meta['publishTime']}")
    md_lines.append(f"> **提取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    md_lines.append('')

    # 正文
    for el in elements:
        md = element_to_markdown(el, image_desc_map, args.images_rel_dir)
        if md:
            md_lines.append(md)

    # 写入文件
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    content = '\n'.join(md_lines)
    # 清理多余空行（超过2个连续空行缩为2个）
    import re
    content = re.sub(r'\n{4,}', '\n\n\n', content)

    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"Markdown 已生成: {args.output}")
    print(f"共 {len(elements)} 个内容元素, {len(image_desc_map)} 张带描述图片")


if __name__ == '__main__':
    main()
