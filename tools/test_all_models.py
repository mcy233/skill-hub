#!/usr/bin/env python3
"""逐个测试所有图片模型，保存生成的图片用于对比"""
import requests, json, base64, os, time, sys

env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
api_key = ''
api_url = 'https://zgc.apihy.com/v1'
with open(env_path, 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if line.startswith('HUIYUN_API_KEY='): api_key = line.split('=', 1)[1]
        elif line.startswith('HUIYUN_API_URL='): api_url = line.split('=', 1)[1]

out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'model-comparison')
os.makedirs(out_dir, exist_ok=True)

models = [
    'gemini-2.5-flash-image',
    'gpt-image-2',
    'gemini-3-pro-image-preview',
    'gemini-3.1-flash-image-preview',
    'grok-imagine-image-quality',
]
prompt = 'A beautiful red circle on white background'

results = []
for model in models:
    print(f'\n--- {model} ---')
    start = time.time()
    try:
        resp = requests.post(
            f'{api_url.rstrip("/")}/images/generations',
            json={'model': model, 'prompt': prompt, 'n': 1, 'size': '1024x1024'},
            headers={'Authorization': f'Bearer {api_key}'},
            timeout=90
        )
        elapsed = time.time() - start
        print(f'HTTP {resp.status_code}, {elapsed:.1f}s')
        
        if resp.status_code != 200:
            print(f'错误: {resp.text[:200]}')
            results.append({'model': model, 'status': 'failed', 'error': resp.text[:100], 'time': elapsed})
            continue
        
        data = resp.json()
        images = data.get('data', [])
        if not images:
            print('无图片数据')
            results.append({'model': model, 'status': 'no_data', 'time': elapsed})
            continue
        
        img = images[0]
        if img.get('b64_json'):
            img_bytes = base64.b64decode(img['b64_json'])
            out_path = os.path.join(out_dir, f'{model}.png')
            with open(out_path, 'wb') as f:
                f.write(img_bytes)
            print(f'✓ 保存: {out_path} ({len(img_bytes)//1024}KB)')
            results.append({'model': model, 'status': 'ok', 'size_kb': len(img_bytes)//1024, 'time': elapsed, 'path': out_path})
        elif img.get('url'):
            img_resp = requests.get(img['url'], timeout=30)
            out_path = os.path.join(out_dir, f'{model}.png')
            with open(out_path, 'wb') as f:
                f.write(img_resp.content)
            print(f'✓ 下载: {out_path} ({len(img_resp.content)//1024}KB)')
            results.append({'model': model, 'status': 'ok', 'size_kb': len(img_resp.content)//1024, 'time': elapsed, 'path': out_path})
        else:
            print('图片格式未知')
            results.append({'model': model, 'status': 'unknown_format', 'time': elapsed})
    except Exception as e:
        elapsed = time.time() - start
        print(f'失败: {e}')
        results.append({'model': model, 'status': 'error', 'error': str(e)[:100], 'time': elapsed})

print('\n=== 汇总 ===')
for r in results:
    status_icon = '✓' if r['status'] == 'ok' else '✗'
    size = f'{r.get("size_kb", 0)}KB' if r.get('size_kb') else ''
    print(f'{status_icon} {r["model"]:<35} {r["time"]:.1f}s  {size}  {r.get("error", "")}')
