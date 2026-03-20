#!/usr/bin/env python3
"""
understand_images.py
调用豆包模型 (doubao-seed-2-0-pro-260215) 理解图片内容

用法:
  python scripts/understand_images.py --images-dir output/article/images --context "文章主题描述" --output results.json

依赖: openai
环境变量: ARK_API_KEY
"""
import argparse
import base64
import json
import os
import sys
from pathlib import Path

from openai import OpenAI


def get_client():
    api_key = os.environ.get("ARK_API_KEY")
    if not api_key:
        print("[ERROR] 环境变量 ARK_API_KEY 未设置", file=sys.stderr)
        sys.exit(1)
    return OpenAI(
        api_key=api_key,
        base_url="https://ark.cn-beijing.volces.com/api/v3",
    )


def to_data_url(image_path: str) -> str:
    """将本地图片转为 data URL"""
    ext = Path(image_path).suffix.lower()
    mime_map = {
        '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
        '.png': 'image/png', '.gif': 'image/gif',
        '.webp': 'image/webp', '.bmp': 'image/bmp',
    }
    mime = mime_map.get(ext, 'image/jpeg')
    with open(image_path, 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('ascii')
    return f"data:{mime};base64,{b64}"


def describe_image(client: OpenAI, image_path: str, context: str) -> dict:
    """调用豆包模型理解单张图片"""
    data_url = to_data_url(image_path)

    prompt = (
        f"这张图片来自一篇文章，文章主题是：{context}\n"
        "请完成以下任务：\n"
        "1. 描述图片的主要内容（50-150字）\n"
        "2. 说明这张图片在文章中可能起到的作用\n"
        "用中文回答。"
    )

    resp = client.chat.completions.create(
        model="doubao-seed-2-0-pro-260215",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        }],
        extra_body={"thinking": {"type": "disabled"}},
    )

    content = resp.choices[0].message.content
    usage = {
        "prompt_tokens": resp.usage.prompt_tokens,
        "completion_tokens": resp.usage.completion_tokens,
        "total_tokens": resp.usage.total_tokens,
    }

    return {"description": content, "usage": usage}


def main():
    parser = argparse.ArgumentParser(description='豆包模型图片理解')
    parser.add_argument('--images-dir', required=True, help='图片目录')
    parser.add_argument('--context', required=True, help='文章主题/上下文描述')
    parser.add_argument('--output', required=True, help='输出 JSON 文件路径')
    parser.add_argument('--download-results', default='', help='download_results.json 路径，用于关联图片信息')
    args = parser.parse_args()

    images_dir = Path(args.images_dir)
    if not images_dir.exists():
        print(f"[ERROR] 图片目录不存在: {images_dir}", file=sys.stderr)
        sys.exit(1)

    # 收集图片文件
    image_exts = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
    image_files = sorted([
        f for f in images_dir.iterdir()
        if f.suffix.lower() in image_exts and not f.name.startswith('_')
    ])

    if not image_files:
        print("没有找到图片文件")
        result = {"images": [], "total_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        return

    # 加载下载结果（如果有）
    download_info = {}
    if args.download_results and os.path.exists(args.download_results):
        with open(args.download_results, 'r') as f:
            for item in json.load(f):
                if item.get('filename'):
                    download_info[item['filename']] = item

    client = get_client()
    results = []
    total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    print(f"共 {len(image_files)} 张图片待理解")
    for i, img_path in enumerate(image_files):
        print(f"[{i+1}/{len(image_files)}] 处理: {img_path.name} ...", end=" ", flush=True)

        try:
            result = describe_image(client, str(img_path), args.context)
            print(f"OK ({result['usage']['total_tokens']} tokens)")

            # 累加 token 用量
            for key in total_usage:
                total_usage[key] += result['usage'][key]

            # 关联下载信息
            info = download_info.get(img_path.name, {})
            results.append({
                "filename": img_path.name,
                "local_path": str(img_path),
                "original_src": info.get('src', ''),
                "original_alt": info.get('alt', ''),
                "index": info.get('index', i),
                "description": result['description'],
                "usage": result['usage'],
            })

        except Exception as e:
            print(f"FAILED: {e}")
            results.append({
                "filename": img_path.name,
                "local_path": str(img_path),
                "index": i,
                "description": f"[图片理解失败: {e}]",
                "error": str(e),
            })

    # 保存结果
    output_data = {
        "context": args.context,
        "images": results,
        "total_usage": total_usage,
    }
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"\n完成! Token 用量: {total_usage}")
    print(f"结果文件: {args.output}")


if __name__ == '__main__':
    main()
