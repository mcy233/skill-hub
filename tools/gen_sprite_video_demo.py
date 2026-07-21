#!/usr/bin/env python3
"""生成视频抠像演示：创建短视频 → 用 video_rgba_sequence.py 抠像 → 输出 RGBA 序列 + 动画"""
import cv2, numpy as np, os, subprocess, sys

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'sprite-demo')
os.makedirs(OUT_DIR, exist_ok=True)

# === 1. 创建两段演示视频 ===
demos = [
    {
        'name': 'particle',
        'label': '粒子飞散',
        'desc': '彩色粒子在黑色背景上飞散，用 screen 抠像法提取',
        'method': 'screen',
    },
    {
        'name': 'bounce',
        'label': '弹跳光球',
        'desc': '发光球体在暗色背景弹跳，用 mog2 背景减除提取',
        'method': 'mog2',
    },
]

for demo in demos:
    name = demo['name']
    video_path = os.path.join(OUT_DIR, f'{name}_input.mp4')
    
    # 生成 2 秒 30fps 视频 = 60帧, 256x256
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(video_path, fourcc, 30, (256, 256))
    
    for i in range(60):
        frame = np.zeros((256, 256, 3), dtype=np.uint8)
        frame[:] = (10, 10, 20)  # 暗色背景
        
        if name == 'particle':
            # 粒子飞散效果
            t = i / 60.0
            for j in range(12):
                angle = j * 30 + t * 360
                dist = 30 + t * 80
                cx = int(128 + np.cos(np.radians(angle)) * dist)
                cy = int(128 + np.sin(np.radians(angle)) * dist)
                radius = max(3, int(15 * (1 - t * 0.5)))
                hue = (j * 30 + i * 3) % 180
                color = cv2.cvtColor(np.array([[[hue, 255, 255]]], dtype=np.uint8), cv2.COLOR_HSV2BGR)[0][0]
                cv2.circle(frame, (cx, cy), radius, tuple(int(c) for c in color), -1)
        
        elif name == 'bounce':
            # 弹跳光球
            t = i / 60.0
            x = int(128 + 80 * np.sin(t * np.pi * 4))
            y = int(128 + 60 * np.abs(np.sin(t * np.pi * 3)) * -1 + 60)
            # 发光效果
            for r in range(40, 0, -2):
                alpha = 1 - r / 40
                intensity = int(255 * alpha)
                cv2.circle(frame, (x, y), r, (intensity, intensity // 2, intensity // 4), -1)
        
        out.write(frame)
    out.release()
    print(f'视频生成: {video_path} ({os.path.getsize(video_path) // 1024}KB) - {demo["label"]}')

print('\n视频生成完成')
