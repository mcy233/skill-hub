#!/usr/bin/env python3
"""生成精灵动画演示用 4×4 宫格图"""
import math, os
from PIL import Image, ImageDraw

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'sprite-demo')
os.makedirs(OUT_DIR, exist_ok=True)

CELL = 256  # 每格 256x256
GRID = 4    # 4x4 = 16 帧
SIZE = CELL * GRID  # 1024x1024

def draw_spinner(draw, x, y, frame):
    """旋转弧线 loading 动画"""
    angle = frame * 22.5  # 每帧旋转 22.5 度
    for i in range(8):
        a1 = angle + i * 45
        a2 = a1 + 30
        alpha = int(255 * (i + 1) / 8)
        color = (100, 168, 255, alpha)
        bbox = [x+CELL//4, y+CELL//4, x+CELL*3//4, y+CELL*3//4]
        draw.arc(bbox, a1, a2, fill=color, width=8)

def draw_pulse(draw, x, y, frame):
    """扩散波纹动画"""
    t = frame / 15.0
    for ring in range(3):
        r = int((t + ring * 0.33) % 1.0 * CELL * 0.4)
        alpha = max(0, int(255 * (1 - r / (CELL * 0.4))))
        color = (93, 202, 165, alpha)
        cx, cy = x + CELL//2, y + CELL//2
        draw.ellipse([cx-r, cy-r, cx+r, cy+r], outline=color, width=3)

def draw_flame(draw, x, y, frame):
    """火焰跳动动画"""
    t = frame / 15.0
    cx, cy = x + CELL//2, y + CELL*2//3
    for i in range(6):
        h = int(60 + 20 * math.sin(t * math.pi * 2 + i * 0.5))
        w = int(40 - i * 4)
        alpha = max(0, 200 - i * 30)
        if i < 2: color = (255, 200, 80, alpha)
        elif i < 4: color = (255, 123, 50, alpha)
        else: color = (220, 60, 30, alpha)
        draw.ellipse([cx-w, cy-h, cx+w, cy+h//4], fill=color)

# 生成三个 4×4 宫格图
demos = [
    ('spinner', 'Loading 旋转', draw_spinner),
    ('pulse', '扩散波纹', draw_pulse),
    ('flame', '火焰跳动', draw_flame),
]

for name, label, draw_fn in demos:
    img = Image.new('RGBA', (SIZE, SIZE), (15, 20, 35, 255))
    draw = ImageDraw.Draw(img)
    for row in range(GRID):
        for col in range(GRID):
            frame = row * GRID + col
            x, y = col * CELL, row * CELL
            draw_fn(draw, x, y, frame)
    grid_path = os.path.join(OUT_DIR, f'{name}_grid.png')
    img.save(grid_path)
    print(f'生成: {grid_path} ({os.path.getsize(grid_path)//1024}KB) - {label}')

print(f'\n输出目录: {OUT_DIR}')
print('共生成 3 个 4×4 宫格图，每个 16 帧')
