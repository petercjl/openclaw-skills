#!/usr/bin/env python3
"""
download_images.py
下载网页中提取到的图片到本地目录

用法:
  python scripts/download_images.py --urls-file urls.json --output-dir output/article/images [--cookies "key=val; ..."]

urls.json 格式:
  [{"index": 0, "src": "https://...", "alt": "..."}, ...]
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse, urljoin

import requests


def sanitize_filename(url: str, index: int) -> str:
    """从 URL 生成安全的文件名"""
    parsed = urlparse(url)
    path = parsed.path
    # 提取扩展名
    ext_match = re.search(r'\.(jpg|jpeg|png|gif|webp|svg|bmp)', path, re.IGNORECASE)
    if ext_match:
        ext = ext_match.group(1).lower()
        if ext == 'jpeg':
            ext = 'jpg'
    else:
        # 从 query 参数推断
        if 'wx_fmt=png' in url:
            ext = 'png'
        elif 'wx_fmt=jpeg' in url or 'wx_fmt=jpg' in url:
            ext = 'jpg'
        elif 'wx_fmt=gif' in url:
            ext = 'gif'
        elif 'wx_fmt=webp' in url:
            ext = 'webp'
        else:
            ext = 'png'  # 默认
    return f"img_{index:03d}.{ext}"


def download_image(url: str, output_path: str, cookies: str = "", max_retries: int = 3) -> bool:
    """下载单张图片，支持重试"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Referer': urlparse(url).scheme + '://' + urlparse(url).netloc + '/',
    }
    if cookies:
        headers['Cookie'] = cookies

    # 微信图片 URL 处理：确保获取原图
    if 'mmbiz.qpic.cn' in url:
        # 移除尺寸限制参数，获取原图
        if '/0?' not in url and '/640?' not in url:
            url = re.sub(r'/\d+\?', '/0?', url)

    for attempt in range(max_retries):
        try:
            resp = requests.get(url, headers=headers, timeout=30, stream=True)
            resp.raise_for_status()

            # 检查内容类型是否为图片
            content_type = resp.headers.get('Content-Type', '')
            if not content_type.startswith('image/') and 'octet-stream' not in content_type:
                print(f"  [WARN] 非图片内容: {content_type} -> {url[:80]}")

            with open(output_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)

            size = os.path.getsize(output_path)
            if size < 100:
                print(f"  [WARN] 图片太小({size}B)，可能下载失败: {url[:80]}")
                os.unlink(output_path)
                return False

            print(f"  [OK] {os.path.basename(output_path)} ({size/1024:.1f}KB)")
            return True

        except requests.RequestException as e:
            print(f"  [RETRY {attempt+1}/{max_retries}] {e}")
            time.sleep(1 * (attempt + 1))

    print(f"  [FAIL] 下载失败: {url[:80]}")
    return False


def main():
    parser = argparse.ArgumentParser(description='下载网页图片')
    parser.add_argument('--urls-file', required=True, help='图片 URL JSON 文件路径')
    parser.add_argument('--output-dir', required=True, help='图片输出目录')
    parser.add_argument('--cookies', default='', help='Cookie 字符串')
    parser.add_argument('--base-url', default='', help='用于解析相对 URL 的基准地址')
    parser.add_argument('--names-file', default='', help='语义化命名映射 JSON 文件路径（image_names.json）')
    args = parser.parse_args()

    # 读取 URL 列表
    with open(args.urls_file, 'r') as f:
        images = json.load(f)

    if not images:
        print("没有需要下载的图片")
        return

    # 加载语义化命名映射（如果有）
    name_map = {}
    if args.names_file and os.path.exists(args.names_file):
        with open(args.names_file, 'r', encoding='utf-8') as f:
            for item in json.load(f):
                name_map[item['index']] = item['filename']

    # 创建输出目录
    os.makedirs(args.output_dir, exist_ok=True)

    print(f"共 {len(images)} 张图片待下载")
    results = []
    for img in images:
        src = img['src']
        index = img['index']

        # 处理相对 URL
        if src.startswith('//'):
            src = 'https:' + src
        elif src.startswith('/') and args.base_url:
            src = urljoin(args.base_url, src)

        filename = name_map.get(index, sanitize_filename(src, index))
        output_path = os.path.join(args.output_dir, filename)

        success = download_image(src, output_path, args.cookies)
        results.append({
            'index': index,
            'src': src,
            'alt': img.get('alt', ''),
            'local_path': output_path if success else None,
            'filename': filename if success else None,
            'success': success
        })

    # 输出结果映射
    result_file = os.path.join(args.output_dir, '_download_results.json')
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    success_count = sum(1 for r in results if r['success'])
    print(f"\n完成: {success_count}/{len(images)} 张图片下载成功")
    print(f"结果文件: {result_file}")


if __name__ == '__main__':
    main()
