# SFX Pipeline · KPL 传奇之路

一套**可复用**的 AI 游戏音效生产流水线。

- **Style Bible**（风格圣经）锁死音色语言，全项目 SFX 听起来像一家人
- **ElevenLabs** 批量生成候选（每槽 3 个）
- **ffmpeg** 统一后处理（响度归一化 + 风格 EQ + 限幅）
- **本地生成与筛选面板**：批量生成、多候选试听、选定、删除、部署
- **部署脚本** 自动放到 `generation-plan.json` 指定的输出路径

## 目录

```
tools/sfx-pipeline/
├── style-bible.yml           # 🎨 风格锚点（α/β/γ + 响度目标 + 禁止清单）
├── generation-plan.json      # 📝 新版批量生成计划（SFX/BGM/Ambient）
├── prompts.yml               # 📝 旧版 SFX 槽位 + 类型模板
├── providers.yml             # 🔌 API 配置
├── .env                      # 🔑 API key（gitignored）
├── requirements.txt
├── scripts/
│   ├── _common.py            # 共享工具
│   ├── generate.py           # ① 生成候选
│   ├── master.py             # ② 后处理
│   ├── panel.py              # ③ 本地生成 + 试听 + 选定 + 删除 + 部署
│   ├── audition.py           # 兼容入口，等同启动 panel.py
│   └── deploy.py             # ④ 部署到游戏目录
├── cache/                    # 候选池（gitignored）
│   └── <slot>/*.mp3
├── mastered/                 # 后处理成品（gitignored）
├── master_index.json         # 试听页索引
├── picks.json                # 已选定清单
└── audition.html             # 本地面板页面（自动生成）
```

## 快速开始

### 1. 装依赖（一次）

```bash
pip install -r tools/sfx-pipeline/requirements.txt
```

依赖也可以换成 `conda`。ffmpeg 需要在 PATH 中可用。

### 2. 配置 API key（一次）

复制 `.env.example` → `.env`，填入 ElevenLabs API key：

```
ELEVENLABS_API_KEY=your_key_here
```

### 3. 打开新版面板

```bash
cd tools/sfx-pipeline
python scripts/audition.py
```

默认打开 `http://127.0.0.1:5188/audition.html`。页面读取 `generation-plan.json`，支持：

- 按类型、优先级、接入状态筛选
- 批量生成当前选中的音频
- 对一个音效追加生成多条候选
- 试听原始候选与 ffmpeg 后处理版本
- 选定最终候选，写入 `picks.json`
- 删除不满意候选
- 将已选候选部署到 `generation-plan.json` 里的 `output`

### 4. 命令行生成候选（旧流程，可选）

```bash
python scripts/generate.py                    # 按旧 prompts.yml 生成全部 slot
python scripts/generate.py --slot ban pick    # 只生成指定旧 slot
python scripts/generate.py --dry-run          # 只打印 prompt，不调 API
```

新版推荐直接在面板中生成。旧流程仍可用于 `prompts.yml` 里的历史槽位。

### 5. 后处理（旧流程，可选）

```bash
python scripts/master.py                      # 处理旧 cache 下的候选
python scripts/master.py --slot ban           # 只处理指定旧 slot
python scripts/master.py --best-only          # 每槽只处理最新一条
```

新版面板生成时会自动尝试后处理。如果本机没有 `ffmpeg`，页面仍可试听和选择原始候选。

### 6. 部署到游戏（旧 SFX 流程，可选）

```bash
python scripts/deploy.py                      # 按旧 slot 规则复制到 resources/audio/sfx/
python scripts/deploy.py --dry-run            # 预览
```

新版推荐在面板里点击“部署已选择”，会按 `generation-plan.json` 的 `output` 字段复制到 SFX/BGM/Ambient 对应目录。

## 新增 SFX

1. 在 `prompts.yml` 的 `slots:` 下加一条：

    ```yaml
    slots:
      postcard_unlock:
        type: progression_reward
        style: beta
        description: "A city postcard is unlocked. Crystalline..."
        duration: 1.8
    ```

2. 重跑 `generate.py --slot postcard_unlock`

3. `master.py` → `audition.py` → `deploy.py`

## 换项目复用

只需要改 `style-bible.yml` 里的 `styles:` 字段（换参考游戏、换禁用词、换 EQ 参数），
以及 `prompts.yml` 里的 `slots:` 列表。其余脚本一行都不用动。

## 风格映射（Stage 0）

| 类别 | 风格 | slot 示例 |
|---|---|---|
| UI | α VALORANT 式（极简 / 高频亮 / 短 reverb / 机械感） | `pick` |
| 战斗 | γ LoL 赛事式（宏大 / 低频震 / brass + 合成 / 仪式感） | `ban` |
| 养成 | β 原神式（温暖 / 水晶铃 / 轻合唱 / 魔法感） | `coin`, `level_up`, `star_up` |
