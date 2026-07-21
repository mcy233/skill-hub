/**
 * skill-hub/server.mjs — 技能库展示系统后端
 *
 * 两种模式：
 *   1. 独立运行：node server.mjs → 浏览器打开 http://localhost:3000
 *   2. 被 WorkBuddy 调用：通过 API 端点执行技能操作
 *
 * 核心职责：
 *   - 静态文件服务（前端页面）
 *   - API Key 保管（.env，前端永远接触不到）
 *   - 生成代理（SFX→ElevenLabs, 图片→OpenRouter）
 *   - 案例资源服务（音频/图片文件）
 */
import { createServer } from 'node:http';
import { readFile, readdir, stat, mkdir, writeFile, unlink } from 'node:fs/promises';
import { createReadStream, existsSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { writeFile as writeFileCb, unlink as unlinkCb } from 'node:fs';
import { promisify } from 'node:util';
const writeFileAsync = promisify(writeFileCb);
const unlinkAsync = promisify(unlinkCb);
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { tmpdir } from 'node:os';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const HUB_ROOT = __dirname;

// --- 加载 .env ---
await loadDotEnv(path.join(HUB_ROOT, '.env'));

const PORT = Number(process.env.PORT || 3000);
const SKILLS_DIR = path.resolve(HUB_ROOT, process.env.SKILLS_DIR || './skills');
const RESOURCES_DIR = path.resolve(HUB_ROOT, process.env.RESOURCES_DIR || './resources');
const TOOLS_DIR = path.resolve(HUB_ROOT, process.env.TOOLS_DIR || './sfx-pipeline');

const ELEVENLABS_API_KEY = process.env.ELEVENLABS_API_KEY || '';
const HUIYUN_API_KEY = process.env.HUIYUN_API_KEY || process.env.OPENROUTER_API_KEY || '';
const HUIYUN_API_URL = process.env.HUIYUN_API_URL || 'https://zgc.apihy.com/v1';
const HUIYUN_DEFAULT_MODEL = process.env.HUIYUN_DEFAULT_MODEL || 'gemini-2.5-flash-image';
const HUB_PROXY_PASSWORD = process.env.HUB_PROXY_PASSWORD || '';
const LIBTV_BIN = path.join(process.env.USERPROFILE || process.env.HOME || '', '.libtv', process.platform === 'win32' ? 'libtv.exe' : 'libtv');
const DATA_DIR = path.join(HUB_ROOT, 'data');
const GENERATED_BGM_DIR = path.join(DATA_DIR, 'audio', 'bgm');
const SFX_PIPELINE_DIR = path.join(TOOLS_DIR, 'sfx-pipeline');
const SFX_CACHE_DIR = path.join(SFX_PIPELINE_DIR, 'cache');
const SFX_MASTERED_DIR = path.join(SFX_PIPELINE_DIR, 'mastered');
const SFX_PICKS_PATH = path.join(SFX_PIPELINE_DIR, 'picks.json');
const SFX_PLAN_PATH = path.join(SFX_PIPELINE_DIR, 'generation-plan.json');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.mp3': 'audio/mpeg', '.wav': 'audio/wav',
  '.mp4': 'video/mp4', '.webm': 'video/webm',
  '.gif': 'image/gif',
  '.woff2': 'font/woff2',
};

// --- 技能元数据（从 skills/ 目录扫描 SKILL.md frontmatter）---
// --- 汇云图片API 模型列表（从 /v1/models 实测可用）---
const IMAGE_MODELS = [
  { id: 'gemini-2.5-flash-image', name: 'Gemini 2.5 Flash', category: 'Google', size: ['1024x1024','auto'], desc: '默认推荐，最快最稳定（约8s）' },
  { id: 'gemini-3.1-flash-image-preview', name: 'Gemini 3.1 Flash', category: 'Google', size: ['1024x1024','auto'], desc: '预览版，速度不错（约10s）' },
  { id: 'gemini-3-pro-image-preview', name: 'Gemini 3 Pro', category: 'Google', size: ['1024x1024','auto'], desc: '高质量（约16s）' },
  { id: 'gpt-image-2', name: 'GPT Image-2', category: 'OpenAI', size: ['1024x1024','1024x1536','1536x1024','auto'], desc: 'OpenAI原生格式，速度不稳定（13-52s）' },
];
const SKILL_META = {
  'generate-game-sfx': { name: 'generate-game-sfx', label: 'AI 音效生成', category: 'ai-gen', desc: 'ElevenLabs 批量生成短音效 + FFmpeg 后处理 + 49槽位管理', tags: ['Python', 'ElevenLabs', 'FFmpeg'] },
  'generate-game-images': { name: 'generate-game-images', label: 'AI 美术生成', category: 'ai-gen', desc: '汇云图片API 4 模型 + Pillow 优化', tags: ['Python', '汇云API', 'Pillow'] },
  'generate-game-bgm': { name: 'generate-game-bgm', label: 'AI 音乐生成', category: 'ai-gen', desc: 'LibTV CLI 生成 BGM + FFmpeg 后处理 + 本地下载', tags: ['Python', 'LibTV', 'FFmpeg'] },
  'sprite-generate': { name: 'sprite-generate', label: '精灵动画', category: 'image', desc: '视频/宫格图 → RGBA 序列帧 → 动画 GIF/WebP', tags: ['Python', 'OpenCV', 'Pillow'] },
  'convert-images-webp': { name: 'convert-images-webp', label: '图片处理', category: 'image', desc: 'Pillow 批量图片转 WebP，体积缩减 87%', tags: ['Python', 'Pillow'] },
  'geojson-to-svg-map': { name: 'geojson-to-svg-map', label: '地图可视化', category: 'tool', desc: '从 GeoJSON 生成 SVG 地图 + 标记坐标', tags: ['Python', 'GeoJSON', 'SVG'] },
};

// --- 图片案例数据（从 image-pipeline/prompts.yml 提取）---
const IMAGE_CASES = [
  { id: 'map_beijing', name: '北京', prompt: "Stylized hand-drawn anime ink-painting map of Beijing from a bird's-eye view. Shows elegant representations of Forbidden City walls, the Great Wall on far hills, and modern Sanlitun lights. Keep the center relatively clean for game UI. Soft colors, Chinese ink brush texture, warm lighting.", assetPath: 'bg/cities/beijing_map.webp' },
  { id: 'map_chengdu', name: '成都', prompt: "Stylized hand-drawn anime ink-painting map of Chengdu from a bird's-eye view. Depicts ancient Wuhou Temple gardens, bamboo forests, giant panda sanctuary, and lively Taikoo Li streets. Keep center clean. Soft green and gold tones, Ink-painting style.", assetPath: 'bg/cities/chengdu_map.webp' },
  { id: 'map_chongqing', name: '重庆', prompt: "Stylized hand-drawn anime ink-painting map of Chongqing from a bird's-eye view. Vertical mountainous 3D cityscape with stylized Hongyadong stilt buildings, Yangtze River cableway across the river, and neon signs of Jiefangbei. Subdued center.", assetPath: 'bg/cities/chongqing_map.webp' },
  { id: 'map_shanghai', name: '上海', prompt: "Stylized hand-drawn anime ink-painting map of Shanghai from a bird's-eye view. Landmarks like the Bund waterfront, Oriental Pearl Tower, KPL Esports arena, and traditional Yuyuan garden. Peaceful clean center. Elegant navy and gold tones, cinematic.", assetPath: 'bg/cities/shanghai_map.webp' },
  { id: 'map_hangzhou', name: '杭州', prompt: "Stylized hand-drawn anime ink-painting map of Hangzhou from a bird's-eye view. Shows peaceful West Lake with the broken bridge, Leifeng Pagoda, and quiet Lingyin temple hidden in trees. Soft green and blue ink wash, empty calm center.", assetPath: 'bg/cities/hangzhou_map.webp' },
  { id: 'map_xian', name: '西安', prompt: "Stylized hand-drawn anime ink-painting map of Xi'an from a bird's-eye view. Giant Wild Goose Pagoda, historic Bell and Drum Towers, Terracotta Army soldiers lined up on the border, and glowing Tang dynasty night market streets. Subdued center.", assetPath: 'bg/cities/xian_map.webp' },
];

// --- BGM 案例数据 ---
const BGM_CASES = [
  { id: 'menu', type: 'loop', bpm: '70', dur: '90s', loop: true, prompt: 'Esports lobby menu theme, deep electronic ambient pads, slow cinematic build, 70 BPM, futuristic but welcoming, no vocals, 90 seconds, seamless loop, cinematic production quality' },
  { id: 'home', type: 'loop', bpm: '90', dur: '120s', loop: true, prompt: 'Warm esports management game home theme, synth pads + pluck melody, 90 BPM, uplifting but calm, 120 seconds, seamless loop, modern electronic production, no vocals' },
  { id: 'bp', type: 'loop', bpm: '70', dur: '120s', loop: true, prompt: 'Pre-match strategic tension, slow build-up 70 BPM, heartbeat sub-bass, ticking clock, minimal synth, cinematic esports draft, 120 seconds, seamless loop, rising tension' },
  { id: 'battle', type: 'loop', bpm: '125', dur: '120s', loop: true, prompt: 'Intense esports match arena music, 125 BPM, hybrid orchestral + EDM drops, driving percussion, rising tension chorus, 120 seconds, seamless loop with clean loop point, no vocals' },
  { id: 'explore', type: 'loop', bpm: '80', dur: '100s', loop: true, prompt: 'Chinese lo-fi city exploration theme, guzheng samples + lo-fi beat, 80 BPM, relaxing travel mood, 100 seconds, seamless loop, oriental electronic chill, no vocals' },
  { id: 'victory', type: 'sting', bpm: '—', dur: '5s', loop: false, prompt: 'Triumphant cinematic victory sting, 5 seconds, brass rise + cymbal crash + electronic hit, esports arena fanfare, highly compressed, epic and uplifting, no vocals' },
  { id: 'defeat', type: 'sting', bpm: '—', dur: '4s', loop: false, prompt: 'Somber cinematic defeat sting, 4 seconds, minor piano + low strings, not too heavy, ends on a subtle upward note suggesting retry, controlled dynamics, no vocals' },
];

// ========== 任务追踪（生成状态持久化）==========
const jobs = new Map();

function createJob(type, params) {
  const id = `job_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  jobs.set(id, { id, type, params, status: 'running', result: null, error: null, startTime: Date.now() });
  // 10分钟后自动清理
  setTimeout(() => jobs.delete(id), 10 * 60 * 1000);
  return id;
}

function completeJob(id, result) {
  const job = jobs.get(id);
  if (job) { job.status = 'completed'; job.result = result; job.endTime = Date.now(); }
}

function failJob(id, error) {
  const job = jobs.get(id);
  if (job) { job.status = 'failed'; job.error = error; job.endTime = Date.now(); }
}

// ========== HTTP 服务器 ==========
createServer(async (req, res) => {
  try {
    const url = new URL(req.url || '/', `http://${req.headers.host || 'localhost'}`);
    const p = url.pathname;

    // --- API 路由 ---
    if (p === '/api/skills' && req.method === 'GET') return handleSkillsList(req, res);
    if (p === '/api/env/status' && req.method === 'GET') return handleEnvStatus(req, res);
    if (p === '/api/cases/sfx' && req.method === 'GET') return handleSfxCases(req, res);
    if (p === '/api/cases/images' && req.method === 'GET') return handleImageCases(req, res);
    if (p === '/api/cases/bgm' && req.method === 'GET') return handleBgmCases(req, res);
    if (p === '/api/generate/sfx' && req.method === 'POST') return handleGenerateSfx(req, res);
    if (p === '/api/generate/images' && req.method === 'POST') return handleGenerateImages(req, res);
    if (p === '/api/image-models' && req.method === 'GET') return handleImageModels(req, res);
    if (p === '/api/generate/bgm' && req.method === 'POST') return handleGenerateBgm(req, res);
    if (p === '/api/generated/bgm' && req.method === 'GET') return handleListGeneratedBgm(req, res);
    if (p.startsWith('/api/assets/')) return handleAssets(p, req, res);
    if (p.startsWith('/api/generated/audio/')) return handleGeneratedAsset(p, req, res);
    if (p.startsWith('/api/generated/image/')) return handleGeneratedImage(p, req, res);
    if (p.startsWith('/api/sprite-demo/')) return handleSpriteDemo(p, req, res);
    if (p === '/api/sfx-panel/status' && req.method === 'GET') return handleSfxPanelStatus(req, res);
    if (p === '/api/sfx-panel/launch' && req.method === 'POST') return handleSfxPanelLaunch(req, res);
    if (p === '/api/sfx/state' && req.method === 'GET') return handleSfxState(req, res);
    if (p === '/api/sfx/pick' && req.method === 'POST') return handleSfxPick(req, res);
    if (p === '/api/sfx/delete' && req.method === 'POST') return handleSfxDelete(req, res);
    if (p === '/api/sfx/deploy' && req.method === 'POST') return handleSfxDeploy(req, res);
    if (p === '/api/sfx/generate-slot' && req.method === 'POST') return handleSfxGenerateSlot(req, res);
    if (p.startsWith('/api/sfx/file/cache/')) return handleSfxCacheFile(p, req, res);
    if (p.startsWith('/api/sfx/file/mastered/')) return handleSfxMasteredFile(p, req, res);

    // --- 任务状态 ---
    if (p.startsWith('/api/job/') && req.method === 'GET') return handleJobStatus(p, req, res);

    // --- 静态文件 ---
    return serveStatic(p, res);
  } catch (err) {
    console.error('[hub] error:', err);
    sendJSON(res, 500, { error: 'Internal server error' });
  }
}).listen(PORT, () => {
  console.log(`\n  Skill Hub running at http://localhost:${PORT}`);
  console.log(`  Skills dir:  ${SKILLS_DIR}`);
  console.log(`  Resources:   ${RESOURCES_DIR}`);
  console.log(`  ElevenLabs:  ${ELEVENLABS_API_KEY ? '✓ configured' : '✗ missing'}`);
  console.log(`  OpenRouter:  ${HUIYUN_API_KEY ? '✓ configured (legacy)' : '✗ missing'}`);
  console.log(`  汇云图片API:  ${HUIYUN_API_KEY ? '✓ configured' : '✗ missing'} (${HUIYUN_DEFAULT_MODEL})`);
  console.log(`  LibTV CLI:   ${existsSync(LIBTV_BIN) ? '✓ installed' : '✗ missing'}`);
  console.log('');
});

// ========== API Handlers ==========

async function handleSkillsList(req, res) {
  const skills = Object.values(SKILL_META);
  sendJSON(res, 200, { skills });
}

async function handleEnvStatus(req, res) {
  sendJSON(res, 200, {
    elevenlabs: !!ELEVENLABS_API_KEY,
    huiyun: !!HUIYUN_API_KEY,
    huiyunModel: HUIYUN_DEFAULT_MODEL,
    libtv: existsSync(LIBTV_BIN),
    passwordRequired: !!HUB_PROXY_PASSWORD,
  });
}

async function handleSfxCases(req, res) {
  try {
    const planPath = path.join(TOOLS_DIR, 'sfx-pipeline', 'generation-plan.json');
    const plan = JSON.parse(await readFile(planPath, 'utf-8'));
    const assets = (plan.assets || []).slice(0, 16).map(a => ({
      id: a.id,
      type: a.type,
      priority: a.priority,
      duration: a.durationSeconds,
      prompt: a.prompt,
      audioPath: a.output.replace('resources/', ''),
    }));
    sendJSON(res, 200, { cases: assets });
  } catch (err) {
    sendJSON(res, 500, { error: `Failed to read SFX cases: ${err.message}` });
  }
}

async function handleImageCases(req, res) {
  sendJSON(res, 200, { cases: IMAGE_CASES });
}

async function handleBgmCases(req, res) {
  sendJSON(res, 200, { cases: BGM_CASES });
}

async function handleGenerateSfx(req, res) {
  if (!ELEVENLABS_API_KEY) return sendJSON(res, 503, { error: 'ELEVENLABS_API_KEY not configured' });
  if (!checkPassword(req)) return sendJSON(res, 401, { error: 'Invalid proxy password' });

  const body = await readBody(req);
  const { prompt, duration = 1.5, promptInfluence = 0.5 } = JSON.parse(body || '{}');
  if (!prompt) return sendJSON(res, 400, { error: 'Missing "prompt" field' });

  const dur = Math.max(0.5, Math.min(22, Number(duration)));
  const jobId = createJob('sfx', { prompt, duration: dur, promptInfluence });

  // 立即返回 jobId，后台异步处理
  sendJSON(res, 200, { jobId, status: 'running' });

  (async () => {
    try {
      console.log(`[sfx] job ${jobId} fetching ElevenLabs...`);
      const resp = await fetch('https://api.elevenlabs.io/v1/sound-generation', {
        method: 'POST',
        headers: { 'xi-api-key': ELEVENLABS_API_KEY, 'Content-Type': 'application/json', 'Accept': 'audio/mpeg' },
        body: JSON.stringify({ text: prompt, duration_seconds: dur, prompt_influence: Number(promptInfluence) }),
        signal: AbortSignal.timeout(60000),
      });
      console.log(`[sfx] job ${jobId} response ${resp.status}`);
      if (!resp.ok) {
        const errText = await resp.text();
        throw new Error(`ElevenLabs API error: ${errText.slice(0, 300)}`);
      }
      const audioBuffer = Buffer.from(await resp.arrayBuffer());
      console.log(`[sfx] job ${jobId} completed ${audioBuffer.length}B`);
      completeJob(jobId, { audioBase64: audioBuffer.toString('base64'), sizeBytes: audioBuffer.length });
    } catch (err) {
      failJob(jobId, err.message);
    }
  })();
}

async function handleGenerateImages(req, res) {
  if (!HUIYUN_API_KEY) return sendJSON(res, 503, { error: 'HUIYUN_API_KEY not configured' });
  if (!checkPassword(req)) return sendJSON(res, 401, { error: 'Invalid proxy password' });

  const body = await readBody(req);
  const { prompt, model = HUIYUN_DEFAULT_MODEL, size = '1024x1024', n = 1 } = JSON.parse(body || '{}');
  if (!prompt) return sendJSON(res, 400, { error: 'Missing "prompt" field' });

  const jobId = createJob('image', { prompt, model, size });
  sendJSON(res, 200, { jobId, status: 'running' });

  (async () => {
    try {
      console.log(`[image] job ${jobId} spawning python...`);
      const pyScript = path.join(HUB_ROOT, 'tools', 'huiyun_generate.py');
      const pyBin = process.env.PYTHON || 'python';
      const reqFile = path.join(tmpdir(), `hub_req_${Date.now()}.json`);
      const imgDir = path.join(DATA_DIR, 'images');
      await mkdir(imgDir, { recursive: true });
      const imgFile = path.join(imgDir, `${jobId}.png`);
      await writeFileAsync(reqFile, JSON.stringify({ model, prompt, n, size }), 'utf8');
      
      const result = await new Promise((resolve, reject) => {
        const child = spawn(pyBin, [pyScript, reqFile, imgFile], { stdio: ['pipe', 'pipe', 'pipe'] });
        let stdout = '', stderr = '';
        child.stdout.on('data', c => stdout += c);
        child.stderr.on('data', c => stderr += c);
        child.on('error', reject);
        child.on('close', code => {
          try { unlinkAsync(reqFile); } catch {}
          if (code !== 0) reject(new Error(`Python exited ${code}: ${stderr.slice(0, 200)}`));
          else resolve(stdout.trim());
        });
      });
      
      console.log(`[image] job ${jobId} python done: ${result.slice(0, 100)}`);
      const parsed = JSON.parse(result);
      if (parsed.error) throw new Error(parsed.error);
      
      const imageUrl = `/api/generated/image/${jobId}.png`;
      console.log(`[image] job ${jobId} completed ${parsed.size}B`);
      completeJob(jobId, { imageUrl, model, sizeBytes: parsed.size });
    } catch (err) {
      console.error(`[image] job ${jobId} failed: ${err.message}`);
      failJob(jobId, err.message);
    }
  })();
}

function handleImageModels(req, res) {
  sendJSON(res, 200, { models: IMAGE_MODELS });
}

async function handleGenerateBgm(req, res) {
  if (!existsSync(LIBTV_BIN)) return sendJSON(res, 503, { error: 'libtv CLI not installed' });
  if (!checkPassword(req)) return sendJSON(res, 401, { error: 'Invalid proxy password' });

  const body = await readBody(req);
  const { prompt, model = 'Mureka V8' } = JSON.parse(body || '{}');
  if (!prompt) return sendJSON(res, 400, { error: 'Missing "prompt" field' });

  const jobId = createJob('bgm', { prompt, model });
  sendJSON(res, 200, { jobId, status: 'running' });

  (async () => {
    try {
      const nodeName = `hub-bgm-${Date.now()}`;
      const args = ['node','create',nodeName,'-t','audio','--prompt',prompt,'--set',`model=${model}`,'--set','scene=Music','--set','instrumental=1','--run'];
      const result = await runLibtv(args);
      const jsonBlocks = result.stdout.match(/\{[\s\S]*?\}(?=\s*$|\s*\{)/g) || [];
      let lastJson = null;
      for (const block of jsonBlocks) {
        try { const p = JSON.parse(block); if (p.data?.url?.length) lastJson = p; } catch {}
      }
      if (!lastJson) { try { lastJson = JSON.parse(result.stdout); } catch {} }
      if (!lastJson || !lastJson.data?.url?.[0]) throw new Error('No audio URL in libtv output');

      const remoteUrl = lastJson.data.url[0];
      const ts = Date.now();
      const fileName = `${ts}.mp3`;
      const localPath = path.join(GENERATED_BGM_DIR, fileName);
      const metaPath = path.join(GENERATED_BGM_DIR, `${ts}.json`);
      await mkdir(GENERATED_BGM_DIR, { recursive: true });
      const audioResp = await fetch(remoteUrl);
      if (!audioResp.ok) throw new Error('Failed to download BGM');
      const audioBuffer = Buffer.from(await audioResp.arrayBuffer());
      await writeFile(localPath, audioBuffer);
      const meta = { ts, fileName, prompt, model, nodeKey: lastJson.nodeKey, remoteUrl, sizeBytes: audioBuffer.length };
      await writeFile(metaPath, JSON.stringify(meta, null, 2), 'utf-8');
      completeJob(jobId, { audioUrl: `/api/generated/audio/bgm/${fileName}`, remoteUrl, nodeKey: lastJson.nodeKey, modelName: model, fileName, sizeBytes: audioBuffer.length });
    } catch (err) {
      failJob(jobId, err.message);
    }
  })();
}

// ========== 任务状态查询 ==========
function handleJobStatus(p, req, res) {
  const jobId = p.replace('/api/job/', '').split('/')[0];
  const job = jobs.get(jobId);
  if (!job) return sendJSON(res, 404, { error: 'Job not found' });
  const { id, type, status, error, startTime, endTime } = job;
  sendJSON(res, 200, { id, type, status, error, result: job.result, startTime, endTime, elapsed: endTime ? endTime - startTime : Date.now() - startTime });
}

function runLibtv(args) {
  return new Promise((resolve, reject) => {
    const child = spawn(LIBTV_BIN, args, {
      cwd: HUB_ROOT,
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, LANG: 'en_US.UTF-8' },
    });
    let stdout = '', stderr = '';
    child.stdout.on('data', c => { stdout += c; });
    child.stderr.on('data', c => { stderr += c; });
    child.on('error', err => reject(err));
    child.on('close', code => {
      if (code !== 0 && !stdout.includes('"url"')) {
        reject(new Error(`libtv exited ${code}: ${stderr.slice(0, 300)}`));
      } else {
        resolve({ stdout, stderr });
      }
    });
  });
}

async function handleListGeneratedBgm(req, res) {
  try {
    if (!existsSync(GENERATED_BGM_DIR)) {
      return sendJSON(res, 200, { items: [] });
    }
    const files = await readdir(GENERATED_BGM_DIR);
    const jsonFiles = files.filter(f => f.endsWith('.json')).sort().reverse();
    const items = [];
    for (const f of jsonFiles) {
      try {
        const meta = JSON.parse(await readFile(path.join(GENERATED_BGM_DIR, f), 'utf-8'));
        items.push({
          ...meta,
          audioUrl: `/api/generated/audio/bgm/${meta.fileName}`,
        });
      } catch {}
    }
    sendJSON(res, 200, { items });
  } catch (err) {
    sendJSON(res, 500, { error: `Failed to list: ${err.message}` });
  }
}

async function handleGeneratedAsset(p, req, res) {
  // /api/generated/audio/bgm/1234567890.mp3 → data/audio/bgm/1234567890.mp3
  const relPath = p.replace('/api/generated/audio/', '');
  const filePath = path.join(DATA_DIR, 'audio', relPath);
  if (!existsSync(filePath)) {
    return sendJSON(res, 404, { error: `Not found: ${relPath}` });
  }
  const ext = path.extname(filePath).toLowerCase();
  const stats = await stat(filePath);
  res.writeHead(200, {
    'Content-Type': MIME[ext] || 'application/octet-stream',
    'Content-Length': stats.size,
    'Cache-Control': 'public, max-age=3600',
  });
  createReadStream(filePath).pipe(res);
}

async function handleGeneratedImage(p, req, res) {
  // /api/generated/image/job_xxx.png → data/images/job_xxx.png
  const fileName = p.replace('/api/generated/image/', '');
  const filePath = path.join(DATA_DIR, 'images', fileName);
  if (!existsSync(filePath)) {
    return sendJSON(res, 404, { error: `Not found: ${fileName}` });
  }
  const stats = await stat(filePath);
  res.writeHead(200, {
    'Content-Type': 'image/png',
    'Content-Length': stats.size,
    'Cache-Control': 'public, max-age=3600',
  });
  createReadStream(filePath).pipe(res);
}

async function handleSpriteDemo(p, req, res) {
  // /api/sprite-demo/spinner_grid.png → data/sprite-demo/spinner_grid.png
  const relPath = p.replace('/api/sprite-demo/', '');
  const filePath = path.join(DATA_DIR, 'sprite-demo', relPath);
  if (!existsSync(filePath)) return sendJSON(res, 404, { error: 'Not found' });
  const ext = path.extname(filePath).toLowerCase();
  const stats = await stat(filePath);
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Content-Length': stats.size, 'Cache-Control': 'public, max-age=3600' });
  createReadStream(filePath).pipe(res);
}

// --- SFX Panel (panel.py) 联动 ---
const SFX_PANEL_PORT = 5188;
const SFX_PANEL_URL = `http://localhost:${SFX_PANEL_PORT}/audition.html`;
const SFX_PANEL_SCRIPT = path.join(SFX_PIPELINE_DIR, 'scripts', 'panel.py');

async function handleSfxPanelStatus(req, res) {
  try {
    const resp = await fetch(SFX_PANEL_URL, { signal: AbortSignal.timeout(2000) });
    sendJSON(res, 200, { running: resp.ok, url: SFX_PANEL_URL });
  } catch {
    sendJSON(res, 200, { running: false, url: SFX_PANEL_URL, scriptPath: existsSync(SFX_PANEL_SCRIPT) ? SFX_PANEL_SCRIPT : null });
  }
}

async function handleSfxPanelLaunch(req, res) {
  if (!existsSync(SFX_PANEL_SCRIPT)) {
    return sendJSON(res, 404, { error: `panel.py not found: ${SFX_PANEL_SCRIPT}` });
  }
  try {
    const python = process.env.PYTHON || 'python';
    const child = spawn(python, [SFX_PANEL_SCRIPT], {
      cwd: SFX_PIPELINE_DIR,
      stdio: 'ignore',
      detached: true,
    });
    child.unref();
    sendJSON(res, 200, { ok: true, message: 'panel.py launching, wait 2s then open', url: SFX_PANEL_URL });
  } catch (err) {
    sendJSON(res, 500, { error: `Failed to launch: ${err.message}` });
  }
}

// ========== SFX 统一管理（读取真实数据，调用真实脚本）==========

const UI_IDS = new Set(['click','hover','confirm','cancel','navigate','toast','modal-open','modal-close','card-flip','card-play','discard','qte-tap']);
const COMBAT_IDS = new Set(['battle-start','ban','pick','kill','tower','objective','counter-win','counter-lose','victory-sting','defeat-sting','crowd-cheer','qte-perfect']);

function sfxCategory(asset) {
  if (asset.type === 'bgm') return 'bgm';
  if (asset.type === 'ambient') return 'ambient';
  if (COMBAT_IDS.has(asset.id)) return 'combat';
  if (UI_IDS.has(asset.id)) return 'ui';
  return 'prog';
}

async function handleSfxState(req, res) {
  try {
    // 1. 读 generation-plan.json
    if (!existsSync(SFX_PLAN_PATH)) {
      return sendJSON(res, 404, { error: 'generation-plan.json not found' });
    }
    const plan = JSON.parse(await readFile(SFX_PLAN_PATH, 'utf-8'));
    const assets = plan.assets || [];

    // 2. 读 picks.json
    let picks = {};
    if (existsSync(SFX_PICKS_PATH)) {
      try { picks = JSON.parse(await readFile(SFX_PICKS_PATH, 'utf-8')); } catch {}
    }

    // 3. 为每个槽位扫描候选
    const slots = [];
    for (const asset of assets) {
      const slotId = asset.id;
      const slotDir = path.join(SFX_CACHE_DIR, slotId);

      // 读 meta.json
      let metaRows = [];
      const metaPath = path.join(slotDir, 'meta.json');
      if (existsSync(metaPath)) {
        try { metaRows = JSON.parse(await readFile(metaPath, 'utf-8')); } catch {}
      }

      // 扫描 MP3 文件
      let candidates = [];
      if (existsSync(slotDir)) {
        const files = await readdir(slotDir);
        const mp3Files = files.filter(f => f.endsWith('.mp3')).sort().reverse();
        for (const f of mp3Files) {
          const meta = metaRows.find(m => m.file === f) || {};
          const masteredName = `${slotId}__${f.replace(/\.mp3$/, '')}.mp3`;
          const masteredPath = path.join(SFX_MASTERED_DIR, masteredName);
          candidates.push({
            file: f,
            rawUrl: `/api/sfx/file/cache/${slotId}/${f}`,
            masteredUrl: existsSync(masteredPath) ? `/api/sfx/file/mastered/${masteredName}` : null,
            promptInfluence: meta.prompt_influence ?? null,
            source: meta.source || 'generated',
            generatedAt: meta.generated_at || null,
            sizeBytes: meta.size_bytes || 0,
          });
        }
      }

      // 检查部署状态
      const deployedPath = path.join(RESOURCES_DIR, 'audio', 'sfx', `${slotId}.mp3`);
      const deployed = existsSync(deployedPath);

      // 当前选定
      const pickedFile = picks[slotId] || null;

      slots.push({
        id: slotId,
        type: asset.type,
        priority: asset.priority,
        category: sfxCategory(asset),
        prompt: asset.prompt,
        duration: asset.durationSeconds,
        output: asset.output,
        candidates,
        pickedFile,
        deployed,
        candidateCount: candidates.length,
      });
    }

    sendJSON(res, 200, { slots, totalSlots: slots.length, picks });
  } catch (err) {
    sendJSON(res, 500, { error: `Failed to read SFX state: ${err.message}` });
  }
}

async function handleSfxPick(req, res) {
  try {
    const body = await readBody(req);
    const { id, file } = JSON.parse(body || '{}');
    if (!id) return sendJSON(res, 400, { error: 'Missing "id"' });

    let picks = {};
    if (existsSync(SFX_PICKS_PATH)) {
      try { picks = JSON.parse(await readFile(SFX_PICKS_PATH, 'utf-8')); } catch {}
    }
    if (file) {
      picks[id] = file;
    } else {
      delete picks[id];
    }
    await writeFile(SFX_PICKS_PATH, JSON.stringify(picks, null, 2), 'utf-8');
    sendJSON(res, 200, { ok: true, picks });
  } catch (err) {
    sendJSON(res, 500, { error: `Failed to pick: ${err.message}` });
  }
}

async function handleSfxDelete(req, res) {
  try {
    const body = await readBody(req);
    const { id, file } = JSON.parse(body || '{}');
    if (!id || !file) return sendJSON(res, 400, { error: 'Missing "id" or "file"' });

    const rawPath = path.join(SFX_CACHE_DIR, id, file);
    const masteredName = `${id}__${file.replace(/\.mp3$/, '')}.mp3`;
    const masteredPath = path.join(SFX_MASTERED_DIR, masteredName);
    const removed = [];

    // 删除原始文件
    if (existsSync(rawPath)) {
      await unlink(rawPath);
      removed.push(`cache/${id}/${file}`);
    }
    // 删除后处理文件
    if (existsSync(masteredPath)) {
      await unlink(masteredPath);
      removed.push(`mastered/${masteredName}`);
    }

    // 更新 meta.json
    const metaPath = path.join(SFX_CACHE_DIR, id, 'meta.json');
    if (existsSync(metaPath)) {
      const metaRows = JSON.parse(await readFile(metaPath, 'utf-8'));
      const filtered = metaRows.filter(m => m.file !== file);
      await writeFile(metaPath, JSON.stringify(filtered, null, 2), 'utf-8');
    }

    // 清除 pick
    let picks = {};
    if (existsSync(SFX_PICKS_PATH)) {
      picks = JSON.parse(await readFile(SFX_PICKS_PATH, 'utf-8'));
      if (picks[id] && (picks[id].includes(file) || picks[id] === file)) {
        delete picks[id];
        await writeFile(SFX_PICKS_PATH, JSON.stringify(picks, null, 2), 'utf-8');
      }
    }

    sendJSON(res, 200, { ok: true, removed });
  } catch (err) {
    sendJSON(res, 500, { error: `Failed to delete: ${err.message}` });
  }
}

async function handleSfxDeploy(req, res) {
  try {
    const body = await readBody(req);
    const { ids } = JSON.parse(body || '{}');

    let picks = {};
    if (existsSync(SFX_PICKS_PATH)) {
      picks = JSON.parse(await readFile(SFX_PICKS_PATH, 'utf-8'));
    }

    // 读 plan 获取 output 路径
    const plan = JSON.parse(await readFile(SFX_PLAN_PATH, 'utf-8'));
    const assetMap = {};
    for (const a of plan.assets) assetMap[a.id] = a;

    const wanted = new Set(ids || Object.keys(picks));
    const results = [];

    for (const id of wanted) {
      const asset = assetMap[id];
      if (!asset) { results.push({ id, ok: false, message: 'Unknown slot' }); continue; }

      const pickedFile = picks[id];
      if (!pickedFile) { results.push({ id, ok: false, message: 'No pick' }); continue; }

      // pickedFile 可能是 cache 路径或 mastered 路径
      let src;
      if (pickedFile.includes('mastered/')) {
        src = path.join(SFX_PIPELINE_DIR, pickedFile);
      } else if (pickedFile.includes('cache/')) {
        src = path.join(SFX_PIPELINE_DIR, pickedFile);
      } else {
        // 尝试 cache 和 mastered
        const masteredName = `${id}__${pickedFile.replace(/\.mp3$/, '')}.mp3`;
        const masteredPath = path.join(SFX_MASTERED_DIR, masteredName);
        src = existsSync(masteredPath) ? masteredPath : path.join(SFX_CACHE_DIR, id, pickedFile);
      }

      if (!existsSync(src)) { results.push({ id, ok: false, message: `Source not found: ${pickedFile}` }); continue; }

      const dst = path.join(RESOURCES_DIR, asset.output.replace('resources/', ''));
      await mkdir(path.dirname(dst), { recursive: true });
      const { copyFile } = await import('node:fs/promises');
      await copyFile(src, dst);
      results.push({ id, ok: true, output: asset.output, bytes: (await stat(dst)).size });
    }

    sendJSON(res, 200, { ok: true, results });
  } catch (err) {
    sendJSON(res, 500, { error: `Deploy failed: ${err.message}` });
  }
}

async function handleSfxGenerateSlot(req, res) {
  try {
    const body = await readBody(req);
    const { id, count = 1, promptInfluence = 0.5 } = JSON.parse(body || '{}');
    if (!id) return sendJSON(res, 400, { error: 'Missing "id"' });

    const generateScript = path.join(SFX_PIPELINE_DIR, 'scripts', 'generate.py');
    if (!existsSync(generateScript)) {
      return sendJSON(res, 503, { error: 'generate.py not found in sfx-pipeline' });
    }

    const python = process.env.PYTHON || 'python';
    // generate.py 实际参数: --slot [SLOT ...] --n N
    // __missing__ 表示生成所有缺失候选槽位（不传 --slot）
    const args = [generateScript];
    if (id !== '__missing__') args.push('--slot', id);
    args.push('--n', String(count));

    const result = await new Promise((resolve, reject) => {
      const child = spawn(python, args, {
        cwd: SFX_PIPELINE_DIR,
        stdio: ['pipe', 'pipe', 'pipe'],
        // 注入 ElevenLabs API key（generate.py 从环境变量读取）
        env: { ...process.env, ELEVENLABS_API_KEY: ELEVENLABS_API_KEY || process.env.ELEVENLABS_API_KEY || '' },
      });
      let stdout = '', stderr = '';
      child.stdout.on('data', c => stdout += c);
      child.stderr.on('data', c => stderr += c);
      child.on('error', reject);
      child.on('close', code => resolve({ stdout, stderr, code }));
    });

    if (result.code !== 0) {
      const detail = (result.stderr || result.stdout || '').slice(0, 500);
      return sendJSON(res, 500, { error: `generate.py exited ${result.code}`, detail });
    }

    sendJSON(res, 200, { ok: true, output: result.stdout.slice(0, 500) });
  } catch (err) {
    sendJSON(res, 500, { error: `Generate failed: ${err.message}` });
  }
}

async function handleSfxCacheFile(p, req, res) {
  // /api/sfx/file/cache/click/deployed-current.mp3 → sfx-pipeline/cache/click/deployed-current.mp3
  const relPath = p.replace('/api/sfx/file/cache/', '');
  const filePath = path.join(SFX_CACHE_DIR, relPath);
  if (!existsSync(filePath)) return sendJSON(res, 404, { error: 'Not found' });
  const ext = path.extname(filePath).toLowerCase();
  const stats = await stat(filePath);
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Content-Length': stats.size, 'Cache-Control': 'no-cache' });
  createReadStream(filePath).pipe(res);
}

async function handleSfxMasteredFile(p, req, res) {
  const relPath = p.replace('/api/sfx/file/mastered/', '');
  const filePath = path.join(SFX_MASTERED_DIR, relPath);
  if (!existsSync(filePath)) return sendJSON(res, 404, { error: 'Not found' });
  const ext = path.extname(filePath).toLowerCase();
  const stats = await stat(filePath);
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Content-Length': stats.size, 'Cache-Control': 'no-cache' });
  createReadStream(filePath).pipe(res);
}

async function handleAssets(p, req, res) {
  // /api/assets/audio/sfx/click.mp3 → resources/audio/sfx/click.mp3
  // /api/assets/bg/cities/beijing_map.webp → resources/bg/cities/beijing_map.webp
  const relPath = p.replace('/api/assets/', '');
  const filePath = path.join(RESOURCES_DIR, relPath);

  if (!existsSync(filePath)) {
    return sendJSON(res, 404, { error: `Asset not found: ${relPath}` });
  }

  const ext = path.extname(filePath).toLowerCase();
  const stats = await stat(filePath);
  res.writeHead(200, {
    'Content-Type': MIME[ext] || 'application/octet-stream',
    'Content-Length': stats.size,
    'Cache-Control': 'public, max-age=3600',
  });
  createReadStream(filePath).pipe(res);
}

// ========== 工具函数 ==========

function checkPassword(req) {
  if (!HUB_PROXY_PASSWORD) return true;
  return req.headers['x-hub-password'] === HUB_PROXY_PASSWORD;
}

async function serveStatic(urlPath, res) {
  let filePath = path.join(HUB_ROOT, 'public', urlPath === '/' ? 'index.html' : urlPath);
  if (existsSync(filePath) && !path.extname(filePath)) {
    filePath = path.join(filePath, 'index.html');
  }
  if (!existsSync(filePath)) {
    // 尝试 skills 目录下的文件（如 demo 页面）
    const skillPath = path.join(SKILLS_DIR, urlPath);
    if (existsSync(skillPath)) {
      filePath = skillPath;
    } else {
      return sendJSON(res, 404, { error: 'Not found' });
    }
  }
  const ext = path.extname(filePath).toLowerCase();
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
  createReadStream(filePath).pipe(res);
}

function sendJSON(res, status, data) {
  const payload = JSON.stringify(data);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(payload);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', c => { body += c; if (body.length > 5 * 1024 * 1024) req.destroy(new Error('body too large')); });
    req.on('end', () => resolve(body));
    req.on('error', reject);
  });
}

async function loadDotEnv(fp) {
  if (!existsSync(fp)) return;
  const text = await readFile(fp, 'utf8');
  for (const line of text.split(/\r?\n/)) {
    const t = line.trim();
    if (!t || t.startsWith('#')) continue;
    const idx = t.indexOf('=');
    if (idx <= 0) continue;
    const k = t.slice(0, idx).trim();
    const v = t.slice(idx + 1).trim().replace(/^["']|["']$/g, '');
    if (!(k in process.env)) process.env[k] = v;
  }
}
