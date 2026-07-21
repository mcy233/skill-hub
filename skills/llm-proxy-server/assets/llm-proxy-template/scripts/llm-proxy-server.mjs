/**
 * llm-proxy-server.mjs — 通用 LLM API 代理服务器。
 *
 * 在客户端和上游 LLM API 之间做代理，密钥留在服务端，可选密码门控。
 * 兼容 OpenAI 格式，可接任意模型。端点路径可通过 API_PREFIX 配置。
 *
 * 功能端点（前缀默认 /api/llm，可通过 API_PREFIX 修改）：
 *   GET  <prefix>/health    — 健康检查
 *   POST <prefix>/unlock    — 验证代理密码，返回 API 信息
 *   POST <prefix>           — 代理转发到上游 LLM
 *   GET  <prefix>/models    — 列出可用模型
 *
 * 用法：
 *   node scripts/llm-proxy-server.mjs                # 默认 3000 端口
 *   node scripts/llm-proxy-server.mjs --port 8080
 *   node scripts/llm-proxy-server.mjs --static ../   # 同时托管静态文件
 */
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { createReadStream, existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// --- 加载 .env ---
await loadDotEnv(path.join(__dirname, '..', '.env'));

// 兼容旧变量名 AI_COACH_* → 新变量名 LLM_*
const PORT = Number(process.env.LLM_PORT || process.env.AI_COACH_PORT || process.env.PORT || 3000);
const LLM_API_URL = ensureChatUrl(process.env.LLM_API_URL || process.env.AI_COACH_API_URL || '');
const LLM_API_KEY = process.env.LLM_API_KEY || process.env.AI_COACH_API_KEY || '';
const LLM_MODEL = process.env.LLM_MODEL || process.env.AI_COACH_MODEL || 'deepseek-chat';
const PROXY_PASSWORD = process.env.LLM_PROXY_PASSWORD || process.env.AI_COACH_PROXY_PASSWORD || '';
const API_PREFIX = (process.env.API_PREFIX || '/api/llm').replace(/\/+$/, '');

const MIME = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp',
    '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg', '.woff2': 'font/woff2',
};

// 解析 --port 和 --static 参数
let staticDir = null;
const args = process.argv.slice(2);
for (let i = 0; i < args.length; i++) {
    if (args[i] === '--port' && args[i + 1]) { process.env.PORT = args[++i]; }
    else if (args[i] === '--static' && args[i + 1]) { staticDir = path.resolve(args[++i]); }
}
const actualPort = Number(process.env.PORT) || PORT;

createServer(async (req, res) => {
    try {
        const url = new URL(req.url || '/', `http://${req.headers.host || 'localhost'}`);
        const p = url.pathname;

        if (p === `${API_PREFIX}/unlock` && req.method === 'POST') {
            return await handleUnlock(req, res);
        }
        if (p === API_PREFIX && req.method === 'POST') {
            return await handleChat(req, res);
        }
        if (p === `${API_PREFIX}/models` && req.method === 'GET') {
            return await handleModels(req, res);
        }
        if (p === `${API_PREFIX}/health` && req.method === 'GET') {
            return sendJSON(res, 200, {
                ok: !!(LLM_API_URL && LLM_API_KEY),
                model: LLM_MODEL,
                passwordRequired: !!PROXY_PASSWORD,
                prefix: API_PREFIX,
            });
        }
        if (staticDir) {
            return await serveStatic(url.pathname, res, staticDir);
        }
        sendJSON(res, 404, { error: 'Not found' });
    } catch (err) {
        console.error('[llm-proxy] request failed:', err);
        sendJSON(res, 500, { error: 'Internal server error' });
    }
}).listen(actualPort, () => {
    console.log(`LLM proxy server running at http://localhost:${actualPort}`);
    console.log(`  endpoints under: ${API_PREFIX}/*`);
    console.log(LLM_API_KEY ? '  upstream configured.' : '  WARNING: LLM_API_KEY missing.');
    if (staticDir) console.log(`  static dir: ${staticDir}`);
});

async function handleChat(req, res) {
    if (!LLM_API_URL || !LLM_API_KEY) {
        return sendJSON(res, 503, { error: 'LLM proxy is not configured.' });
    }
    if (!isPasswordValid(req)) {
        return sendJSON(res, 401, { error: 'Invalid proxy password.' });
    }
    const body = await readBody(req);
    const payload = JSON.parse(body || '{}');
    const upstream = await fetch(LLM_API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${LLM_API_KEY}` },
        body: JSON.stringify({ ...payload, model: payload.model || LLM_MODEL }),
    });
    const text = await upstream.text();
    res.writeHead(upstream.status, {
        'Content-Type': upstream.headers.get('content-type') || 'application/json',
        'Cache-Control': 'no-store',
    });
    res.end(text);
}

async function handleModels(req, res) {
    if (!LLM_API_URL || !LLM_API_KEY) {
        return sendJSON(res, 503, { error: 'Not configured.' });
    }
    if (!isPasswordValid(req)) {
        return sendJSON(res, 401, { error: 'Invalid proxy password.' });
    }
    const modelsUrl = LLM_API_URL.replace(/\/chat\/completions$/, '/models');
    const upstream = await fetch(modelsUrl, { headers: { Authorization: `Bearer ${LLM_API_KEY}` } });
    if (!upstream.ok) {
        return sendJSON(res, 200, { data: [{ id: LLM_MODEL, owned_by: 'proxy' }] });
    }
    const text = await upstream.text();
    res.writeHead(upstream.status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    res.end(text);
}

async function handleUnlock(req, res) {
    if (!LLM_API_URL || !LLM_API_KEY) {
        return sendJSON(res, 503, { error: 'Not configured.' });
    }
    const body = await readBody(req);
    const payload = JSON.parse(body || '{}');
    if (PROXY_PASSWORD && String(payload.password || '') !== PROXY_PASSWORD) {
        return sendJSON(res, 401, { error: 'Invalid password.' });
    }
    sendJSON(res, 200, {
        ok: true,
        apiUrl: API_PREFIX,
        model: LLM_MODEL,
        passwordRequired: !!PROXY_PASSWORD,
    });
}

function isPasswordValid(req) {
    if (!PROXY_PASSWORD) return true;
    return String(req.headers['x-proxy-password'] || req.headers['x-ai-coach-proxy-password'] || '') === PROXY_PASSWORD;
}

async function serveStatic(urlPath, res, root) {
    const safe = decodeURIComponent(urlPath.split('?')[0]).replace(/\\/g, '/').replace(/\.\.+/g, '');
    let fp = path.join(root, safe === '/' ? 'index.html' : safe);
    if (existsSync(fp) && !path.extname(fp)) fp = path.join(fp, 'index.html');
    if (!existsSync(fp)) return sendJSON(res, 404, { error: 'Not found' });
    const ext = path.extname(fp).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
    createReadStream(fp).pipe(res);
}

function sendJSON(res, status, data) {
    res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
    res.end(JSON.stringify(data));
}

function readBody(req) {
    return new Promise((resolve, reject) => {
        let body = '';
        req.on('data', c => { body += c; if (body.length > 1048576) req.destroy(new Error('body too large')); });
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

function ensureChatUrl(url) {
    if (!url) return '';
    const n = url.replace(/\/+$/, '');
    return n.endsWith('/chat/completions') ? n : `${n}/chat/completions`;
}
