#!/usr/bin/env python3
"""汇云图片API 代理：读请求文件 → 调API → 保存图片到本地 → 输出文件路径"""
import sys, json, os, base64, requests

def main():
    # 参数：请求JSON文件路径 输出图片路径
    req_file = sys.argv[1]
    out_image = sys.argv[2]
    
    # 读 .env
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    api_key = ''
    api_url = 'https://zgc.apihy.com/v1'
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line.startswith('HUIYUN_API_KEY='):
                    api_key = line.split('=', 1)[1]
                elif line.startswith('HUIYUN_API_URL='):
                    api_url = line.split('=', 1)[1]
    
    # 读请求
    with open(req_file, 'r', encoding='utf-8') as f:
        req_data = json.load(f)
    
    # 调 API（requests 自动 gzip）
    url = f"{api_url.rstrip('/')}/images/generations"
    resp = requests.post(url, json=req_data, headers={
        'Authorization': f'Bearer {api_key}',
    }, timeout=60)
    
    if resp.status_code != 200:
        print(json.dumps({'error': f'HTTP {resp.status_code}: {resp.text[:300]}'}))
        sys.exit(1)
    
    data = resp.json()
    images = data.get('data', [])
    if not images:
        print(json.dumps({'error': 'No images in response'}))
        sys.exit(1)
    
    # 保存图片到本地
    img = images[0]
    if img.get('b64_json'):
        img_bytes = base64.b64decode(img['b64_json'])
        with open(out_image, 'wb') as f:
            f.write(img_bytes)
        print(json.dumps({'ok': True, 'image_path': out_image, 'size': len(img_bytes)}))
    elif img.get('url'):
        # 下载远程 URL
        img_resp = requests.get(img['url'], timeout=30)
        with open(out_image, 'wb') as f:
            f.write(img_resp.content)
        print(json.dumps({'ok': True, 'image_path': out_image, 'size': len(img_resp.content)}))
    else:
        print(json.dumps({'error': 'No image data'}))
        sys.exit(1)

if __name__ == '__main__':
    main()
