/**
 * generate-max-save.mjs — 生成「满级演示存档」JSON。
 *
 * 可配置的存档生成器：通过 config.yml 定义数据源路径、属性键、
 * 最大值、存档结构，生成一个全解锁/满属性的演示存档。
 *
 * 用法：
 *   node scripts/generate-max-save.mjs                          # 用 config.yml
 *   node scripts/generate-max-save.mjs --team wolves            # 指定战队
 *   node scripts/generate-max-save.mjs --out ../save.json       # 指定输出
 *   node scripts/generate-max-save.mjs --dry-run                # 预览不写文件
 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// --- 加载 config.yml（简易解析，避免依赖 js-yaml）---
function loadConfig(configPath) {
    if (!fs.existsSync(configPath)) return {};
    const text = fs.readFileSync(configPath, 'utf8');
    const cfg = {};
    let currentKey = null;
    for (const line of text.split(/\r?\n/)) {
        const t = line.trim();
        if (!t || t.startsWith('#')) continue;
        const m = t.match(/^(\w+):\s*(.*)$/);
        if (m) {
            const [, k, v] = m;
            if (v) {
                cfg[k] = v.startsWith('[') ? JSON.parse(v) : isNaN(v) ? v.replace(/^["']|["']$/g, '') : Number(v);
            } else {
                currentKey = k;
                cfg[currentKey] = {};
            }
        }
    }
    return cfg;
}

const cfg = loadConfig(path.join(__dirname, '..', 'config.yml'));

const DATA_ROOT = path.resolve(__dirname, '..', cfg.data_root || '../js/data');
const STAT_KEYS = cfg.stat_keys || ['操作', '意识', '对线', '配合', '抗压', '心态'];
const MAX_STAT = cfg.max_stat || 99;
const MAX_LEVEL = cfg.max_level || 60;
const MAX_STAR = cfg.max_star || 10;
const MAX_GOLD = cfg.max_gold || 999999;
const MAX_FANS = cfg.max_fans || 999999;
const MAX_FAME = cfg.max_fame || 9999;
const MAX_FRAGMENTS = cfg.max_fragments || 999;
const MAX_TRAINING_EXP = cfg.max_training_exp || 999999;
const DEFAULT_TEAM = cfg.default_team || 'wolves';
const DEFAULT_OUTPUT = cfg.output_path || '../saves/max_save.json';
const SAVE_VERSION = cfg.save_version || 1;

// --- 动态加载游戏数据（如果可用）---
let TEAMS = [];
let CITIES = {};
let GROWTH = { MAX_STAT, MAX_LEVEL, SKILL_POOL: {} };
let CURRENT_SAVE_VERSION = SAVE_VERSION;

try {
    const teamsMod = await import(pathToFileURL(path.join(DATA_ROOT, 'teams.js')));
    TEAMS = teamsMod.TEAMS || [];
} catch { /* 数据文件不存在时用空数组 */ }

try {
    const citiesMod = await import(pathToFileURL(path.join(DATA_ROOT, 'cities.js')));
    CITIES = citiesMod.CITIES || {};
} catch { /* */ }

try {
    const balanceMod = await import(pathToFileURL(path.join(DATA_ROOT, 'balance.js')));
    GROWTH = { ...GROWTH, ...balanceMod.GROWTH };
} catch { /* */ }

function pathToFileURL(p) {
    return 'file:///' + p.replace(/\\/g, '/');
}

function maxStats(base = {}) {
    const stats = {};
    for (const k of STAT_KEYS) stats[k] = GROWTH.MAX_STAT || MAX_STAT;
    for (const k of Object.keys(base)) {
        if (!(k in stats)) stats[k] = GROWTH.MAX_STAT || MAX_STAT;
    }
    return stats;
}

function maxPlayer(raw) {
    const stats = maxStats(raw.stats);
    const avg = Object.values(stats).reduce((a, b) => a + b, 0) / Object.keys(stats).length;
    const pool = (GROWTH.SKILL_POOL && GROWTH.SKILL_POOL[raw.role]) || [];
    return {
        ...raw,
        stats,
        rating: Math.round(avg),
        condition: 100,
        growth: 0,
        rarity: 'SSR',
        level: GROWTH.MAX_LEVEL || MAX_LEVEL,
        star: MAX_STAR,
        exp: 0,
        fragments: MAX_FRAGMENTS,
        skills: pool.slice(0, 2),
        _growth: true,
    };
}

function buildCityTravel() {
    const cities = [...new Set(TEAMS.map(t => t.city).filter(Boolean))];
    const visited = {}, conquered = {}, unlocked = {};
    for (const city of cities) { visited[city] = true; conquered[city] = true; unlocked[city] = true; }
    return { visited, conquered, conquestShown: {}, conquestUnlocked: unlocked };
}

function buildExploreData() {
    const explore = {};
    for (const city of Object.keys(CITIES)) {
        explore[city] = {
            visitCounts: {}, lastVisitRound: {}, foodBuffs: [], postcards: [],
            routeProgress: {}, reputation: 1000, npcsMet: [], quizzesAnswered: {},
            foodsTasted: [], nodeEventChoices: {}, scrapbookPages: [],
        };
    }
    return explore;
}

export function buildMaxSave(teamId = DEFAULT_TEAM) {
    const team = TEAMS.find(t => t.id === teamId);
    if (!team) {
        if (TEAMS.length === 0) {
            console.warn('[WARN] 无战队数据，生成空壳存档。请确认 data_root 配置。');
            return { version: SAVE_VERSION, timestamp: Date.now(), data: { teamId, team: { gold: MAX_GOLD } } };
        }
        throw new Error(`未知战队 ID: ${teamId}，可选: ${TEAMS.map(t => t.id).join(', ')}`);
    }

    const players = (team.players || []).map(maxPlayer);
    const starters = players.slice(0, 5).map(p => p.id);

    return {
        version: CURRENT_SAVE_VERSION,
        timestamp: Date.now(),
        data: {
            teamId: team.id,
            season: { phase: 'spring_regular', round: 0, week: 0, freeExplore: true },
            team: {
                morale: 100, synergy: 100, fame: MAX_FAME,
                fans: MAX_FANS, gold: MAX_GOLD, culturePieces: MAX_FRAGMENTS,
            },
            players,
            starters,
            results: [],
            collection: { landmarks: [], foods: [], achievements: ['demo_max_save'] },
            explore: buildExploreData(),
            storyFlags: { demoMaxSave: true },
            trainingExp: MAX_TRAINING_EXP,
            recruit: { goldPity: 0, bluePity: 0, wishList: [], history: [] },
            transfer: { market: [], lastRefreshPhase: '' },
            collectionData: { unlocked: [], totalValue: 0, claimedRewards: [] },
            fragments: { universal: MAX_FRAGMENTS * 10 },
            tickets: { gold: 999, blue: 999 },
            recruitGold: MAX_GOLD,
            quickBattle: { defaultMode: 'detailed' },
            activeBuffs: { player: [], enemy: [] },
            cityTravel: buildCityTravel(),
        },
    };
}

function parseArgs(argv) {
    const args = argv.slice(2);
    let teamId = DEFAULT_TEAM;
    let out = path.resolve(__dirname, DEFAULT_OUTPUT);
    let dryRun = false;
    for (let i = 0; i < args.length; i++) {
        if (args[i] === '--out' && args[i + 1]) out = path.resolve(args[++i]);
        else if (args[i] === '--dry-run') dryRun = true;
        else if (!args[i].startsWith('-')) teamId = args[i];
    }
    return { teamId, out, dryRun };
}

function main() {
    const { teamId, out, dryRun } = parseArgs(process.argv);
    const payload = buildMaxSave(teamId);

    if (dryRun) {
        console.log('[DRY] 将生成存档:');
        console.log(`  战队: ${teamId}`);
        console.log(`  选手: ${payload.data.players?.length || 0} 人`);
        console.log(`  金币: ${payload.data.team?.gold || 0}`);
        console.log(`  输出: ${out}`);
        return;
    }

    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, JSON.stringify(payload, null, 2), 'utf8');
    console.log(`[OK] 满级演示存档已生成`);
    console.log(`  战队: ${teamId}`);
    console.log(`  选手: ${payload.data.players?.length || 0} 人 · Lv${GROWTH.MAX_LEVEL || MAX_LEVEL} · ${MAX_STAR}★`);
    console.log(`  金币: ${payload.data.team?.gold || 0}`);
    console.log(`  输出: ${out}`);
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) main();
