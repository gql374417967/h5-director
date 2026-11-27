const STORAGE_KEY = 'mirror-director-mvp-v7';
const LEGACY_KEYS = ['mirror-director-mvp-v6', 'mirror-director-mvp-v5', 'mirror-director-mvp-v4', 'mirror-director-mvp-v3', 'mirror-director-mvp-v2', 'mirror-director-mvp'];
const IDB_NAME = 'mirror_director_idb_v4';
const IDB_STORE = 'workspace_cache';
const SESSION_SECRET_KEY = 'mirror-director-session-keys';
const PERSIST_SECRET_KEY = 'mirror-director-persisted-keys';
const MAX_ADAPT_CHARS = 150000;

const API_BASE =
  location.protocol === 'file:'
    ? 'http://127.0.0.1:9100'
    : location.port === '9000'
    ? `${location.protocol}//${location.hostname}:9100`
    : '';

const DEFAULT_LOGLINE = '雨夜里，失踪三年的妹妹突然用陌生号码打来电话，警告男主立刻离开旧公寓，门外走廊灯却已逐盏熄灭。';

const VOICE_OPTIONS = [
  ['alloy', '清冷女主（晓晓 / Aria）'],
  ['nova', '灵动少女（晓伊 / Jenny）'],
  ['shimmer', '温柔御姐（晓辰 / Michelle）'],
  ['onyx', '冷峻霸总（云健 / Guy）'],
  ['echo', '沉稳男青（云希 / Eric）'],
  ['fable', '威严长辈 / 旁白（云扬）'],
];
const VOICE_MAP_LABEL = Object.fromEntries(VOICE_OPTIONS);

const CAMERA_OPTIONS = [
  '缓慢推近',
  '快速切入',
  '定格推近',
  '手持微晃',
  '横移揭示',
  '越肩跟随',
  '广角拉开',
  '低角度仰拍',
  '俯拍下摇',
];

const SHOT_SIZE_OPTIONS = ['近景', '中景', '特写', '广角', '过肩镜头', '插入镜头'];

const TRANSITION_OPTIONS = [
  ['cut', '硬切直连'],
  ['fade_black', '黑场叠化'],
  ['flash_white', '闪白回忆'],
  ['fade_in', '柔光淡入'],
];

const LINE_TYPE_OPTIONS = [
  ['dialogue', '开口对白'],
  ['os', '内心独白 (OS)'],
  ['narration', '画外旁白'],
];

// 无前导 Emoji 纯净读屏文案，覆盖古偶宅斗 + 男频悬疑/刑侦/战神共 13 种合成音效
const SFX_OPTIONS = [
  ['none', '无音效'],
  ['boom', '反转重音'],
  ['slap', '清脆耳光'],
  ['shatter', '碎瓷摔碗'],
  ['thunder', '暴雨惊雷'],
  ['sword', '寒刃出鞘'],
  ['heartbeat', '紧张心跳'],
  ['phone', '来电/微信提示'],
  ['door', '推门声响'],
  ['footstep', '急促脚步'],
  ['siren', '警笛拉响'],
  ['gunshot', '惊魂枪响'],
  ['punch', '重拳闷击'],
  ['clue', '快门/系统线索'],
];

const BGM_STYLE_OPTIONS = [
  ['auto', '智能匹配题材曲风'],
  ['ancient', '古风权谋 · 琵琶暗涌'],
  ['suspense', '悬疑压迫 · 心跳低频'],
  ['fantasy', '东方奇幻 · 宿命高燃'],
  ['scifi', '科幻未来 · 脉冲电音'],
  ['romance', '都市甜宠 · 温暖轻柔'],
  ['modern', '现代职场 · 叙事律动'],
  ['comedy', '欢脱喜剧 · 轻快律动'],
];

const STYLE_PRESETS = [
  ['唯美真人影视', '唯美真人影视风·电影级冷暖光影'],
  ['韩漫厚涂', '精致韩漫厚涂风·高颜值唯美漫剧'],
  ['赛博国漫', '高燃赛博国漫风·二次元赛璐璐插画'],
  ['水墨古风', '东方水墨工笔国风·留白写意画卷'],
  ['皮克斯3D', '次世代皮克斯3D动画风·柔和立体光影'],
  ['黑白怪谈', '高反差黑白木刻怪谈风·悬疑冷峻'],
];

const MODEL_PRESETS = {
  text: [
    ['本机免费网关', 'http://127.0.0.1:9110/v1', 'free-writer'],
    ['本机秒出引擎', 'http://127.0.0.1:9110/v1', 'local-writer'],
    ['DeepSeek V3', 'https://api.deepseek.com/v1', 'deepseek-chat'],
    ['DeepSeek R1推理', 'https://api.deepseek.com/v1', 'deepseek-reasoner'],
    ['硅基流动 Qwen', 'https://api.siliconflow.cn/v1', 'Qwen/Qwen2.5-72B-Instruct'],
    ['火山豆包 (/v3)', 'https://ark.cn-beijing.volces.com/api/v3', 'doubao-1-5-pro-32k-250115'],
    ['OpenRouter o3', 'https://openrouter.ai/api/v1', 'openai/o3-mini'],
    ['本机 Ollama', 'http://127.0.0.1:11434/v1', 'qwen2.5:14b'],
  ],
  image: [
    ['本机免费 Flux (防穿帮推荐)', 'http://127.0.0.1:9110/v1', 'flux'],
    ['本机免费 Sana', 'http://127.0.0.1:9110/v1', 'sana'],
    ['火山即梦 Seedream 4.0 (锁脸)', 'https://ark.cn-beijing.volces.com/api/v3', 'doubao-seedream-4-0-250828'],
    ['火山 Seedream 3.0', 'https://ark.cn-beijing.volces.com/api/v3', 'doubao-seedream-3-0-t2i-250415'],
    ['硅基流动 Kolors', 'https://api.siliconflow.cn/v1', 'Kwai-Kolors/Kolors'],
    ['硅基 FLUX.1', 'https://api.siliconflow.cn/v1', 'black-forest-labs/FLUX.1-schnell'],
    ['OpenAI DALL·E 3', 'https://api.openai.com/v1', 'dall-e-3'],
  ],
  tts: [
    ['本机免费多语声线', 'http://127.0.0.1:9110/v1', 'edge-tts'],
    ['硅基 CosyVoice2', 'https://api.siliconflow.cn/v1', 'FunAudioLLM/CosyVoice2-0.5B'],
    ['OpenAI TTS', 'https://api.openai.com/v1', 'tts-1'],
  ],
  video: [
    ['停用 I2V (纯超采样运镜)', '', ''],
    ['本机免Key动态试片', 'http://127.0.0.1:9110/v1', 'free-i2v'],
    ['火山即梦 Seedance 2.0 Fast', 'https://ark.cn-beijing.volces.com/api/v3', 'doubao-seedance-2-0-fast-260115'],
    ['火山 Seedance 1.0 Lite', 'https://ark.cn-beijing.volces.com/api/v3', 'doubao-seedance-1-0-lite-i2v-250428'],
    ['硅基 MiniMax-H3', 'https://api.siliconflow.cn/v1', 'MiniMaxAI/MiniMax-H3'],
    ['硅基 Wan2.1-I2V', 'https://api.siliconflow.cn/v1', 'Wan-AI/Wan2.1-I2V-14B-720P'],
    ['智谱 CogVideoX-3', 'https://open.bigmodel.cn/api/paas/v4', 'cogvideox-3'],
    ['智谱免费 CogVideoX-Flash', 'https://open.bigmodel.cn/api/paas/v4', 'cogvideox-flash'],
  ],
};

function makeDefaultState() {
  return {
    page: 'dashboard',
    uiMode: 'simple',
    storyboardView: 'cards',
    expandedShotIdx: 0,
    mobileToolsOpen: false,
    ideaFilter: 'all',
    sbFilterSpeaker: '',
    sbFilterStatus: '',
    sbSearchQuery: '',
    rememberKeysOnDevice: true,
    simpleEditOpen: false,
    hasEditedDraft: false,
    currentProjectId: '',
    title: '雨夜来电',
    genre: '悬疑·都市',
    duration: 60,
    targetDuration: 60,
    narratorVoice: 'fable',
    episodeCount: 1,
    batchEpisodeCount: 1,
    activeEpisode: 1,
    chapterStart: 1,
    chapterEnd: 1,
    appendEpisodes: false,
    novelChapters: [],
    style: '电影感·都市霓虹',
    negativePrompt: '',
    logline: DEFAULT_LOGLINE,
    novelText: '',
    preserveDialogue: true,
    burnSubtitles: true,
    subtitlePos: 'standard',
    subtitleSpeakerMode: 'group',
    bgmEnabled: true,
    bgmStyle: 'auto',
    bgmVolume: 0.26,
    customBgmUrl: '',
    customBgmName: '',
    speechSpeed: 1.08,
    titleOverlay: true,
    endingCard: true,
    i2vMode: 'auto',
    useRefImages: true,
    modelTimeoutSec: 180,
    safeZoneGuide: false,
    widePlayer: false,
    fullscreenPlayer: false,
    foldSourceForm: false,
    stage: 'idea',
    dirtyShots: false,
    dirtyScript: false,
    dirtySourceText: false,
    projectList: [],
    shots: [
      { id: '001', uid: 'seed_1', duration: 4, scene: '雨夜街道·近景', camera: '缓慢推近', transition: 'fade_in', speaker: '林默', lineType: 'dialogue', sfx: 'thunder', action: '林默撑伞猛地回头望向街角暗影', line: '林默：谁在那里？', status: '待生成' },
      { id: '002', uid: 'seed_2', duration: 5, scene: '旧公寓门口·特写', camera: '快速切入', transition: 'cut', speaker: '苏禾', lineType: 'dialogue', sfx: 'phone', action: '手机屏幕骤然亮起三年前熟悉的尾号', line: '苏禾：哥，千万别进门！', status: '待生成' },
      { id: '003', uid: 'seed_3', duration: 4, scene: '公寓走廊·广角', camera: '广角拉开', transition: 'cut', speaker: '', lineType: 'dialogue', sfx: 'footstep', action: '头顶声控灯逐盏熄灭，黑影一闪而过', line: '', status: '待生成' },
    ],
    novelResult: null,
    autopilot: null,
    lastApiAlert: '',
  };
}

// 单例 IndexedDB 连接池 + 原稿与工程键值分离（彻底消除十万字打字期间双份全量结构化克隆卡顿！）
let _idbConnPromise = null;
function getIdbConnection() {
  if (typeof indexedDB === 'undefined') return Promise.resolve(null);
  if (!_idbConnPromise) {
    _idbConnPromise = new Promise((resolve) => {
      try {
        const req = indexedDB.open(IDB_NAME, 1);
        req.onupgradeneeded = () => {
          const db = req.result;
          if (!db.objectStoreNames.contains(IDB_STORE)) db.createObjectStore(IDB_STORE);
        };
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => {
          _idbConnPromise = null;
          resolve(null);
        };
      } catch (_e) {
        _idbConnPromise = null;
        resolve(null);
      }
    });
  }
  return _idbConnPromise;
}

function idbPutKey(key, value) {
  getIdbConnection().then((db) => {
    if (!db) return;
    try {
      const tx = db.transaction(IDB_STORE, 'readwrite');
      tx.objectStore(IDB_STORE).put(value, key);
    } catch (_e) {}
  });
}

async function idbGetWorkspace() {
  const db = await getIdbConnection();
  if (!db) return null;
  const readKey = (k) =>
    new Promise((res) => {
      try {
        const g = db.transaction(IDB_STORE, 'readonly').objectStore(IDB_STORE).get(k);
        g.onsuccess = () => res(g.result || null);
        g.onerror = () => res(null);
      } catch (_e) {
        res(null);
      }
    });
  const [textRec, projRec, legacyRec] = await Promise.all([readKey('active_text'), readKey('active_project'), readKey('active')]);
  return {
    currentProjectId: projRec?.currentProjectId || legacyRec?.currentProjectId || '',
    novelText: textRec?.novelText ?? legacyRec?.novelText ?? '',
    novelResult: projRec?.novelResult || legacyRec?.novelResult || null,
    shots: projRec?.shots || legacyRec?.shots || [],
  };
}

function loadInitialState() {
  try {
    let raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      for (const k of LEGACY_KEYS) {
        raw = localStorage.getItem(k);
        if (raw) break;
      }
    }
    for (const k of LEGACY_KEYS) {
      try {
        localStorage.removeItem(k);
      } catch (_e) {}
    }
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        const merged = { ...makeDefaultState(), ...parsed };
        if (parsed.novelDraft && !merged.novelText) {
          merged.novelText = parsed.novelDraft.text || '';
          merged.episodeCount = parsed.novelDraft.episode_count || merged.episodeCount || 1;
        }
        if (parsed.novelResult?.projectId && !merged.currentProjectId) {
          merged.currentProjectId = parsed.novelResult.projectId;
        }
        if (!merged.targetDuration) merged.targetDuration = merged.duration || 60;
        delete merged.novelDraft;
        delete merged.autopilotTimer;
        if (typeof merged.logline !== 'string' || !merged.logline.trim()) {
          merged.logline = DEFAULT_LOGLINE;
        }
        return merged;
      }
    }
  } catch (_e) {}
  return makeDefaultState();
}

let state = loadInitialState();

let sessionKeys = { text: '', image: '', video: '', tts: '' };
try {
  const srcStore = state.rememberKeysOnDevice ? localStorage.getItem(PERSIST_SECRET_KEY) : null;
  const savedSec = JSON.parse(sessionStorage.getItem(SESSION_SECRET_KEY) || srcStore || 'null');
  if (savedSec && typeof savedSec === 'object') sessionKeys = { ...sessionKeys, ...savedSec };
} catch (_e) {}

function saveSessionKeys() {
  try {
    sessionStorage.setItem(SESSION_SECRET_KEY, JSON.stringify(sessionKeys));
    if (state.rememberKeysOnDevice) {
      localStorage.setItem(PERSIST_SECRET_KEY, JSON.stringify(sessionKeys));
    } else {
      localStorage.removeItem(PERSIST_SECRET_KEY);
    }
  } catch (_e) {}
}

const FREE_MODELS = {
  text: { url: 'http://127.0.0.1:9110/v1', model: 'free-writer' },
  image: { url: 'http://127.0.0.1:9110/v1', model: 'flux' },
  video: { url: '', model: '' },
  tts: { url: 'http://127.0.0.1:9110/v1', model: 'edge-tts' },
};

state.modelConfigs = Object.fromEntries(
  Object.keys(FREE_MODELS).map((id) => {
    const cur = (state.modelConfigs || {})[id] || {};
    if (id === 'video') {
      const vUrl = (cur.url || '').trim();
      const vMod = (cur.model || '').trim();
      if (vUrl.includes('127.0.0.1:9110') && ['sana', 'flux', 'turbo', 'video'].includes(vMod)) {
        return ['video', { url: '', model: '', hasKey: false }];
      }
      return ['video', { url: vUrl, model: vMod, hasKey: !!(sessionKeys.video || '').trim() }];
    }
    const url = (cur.url || '').trim() || FREE_MODELS[id].url;
    let model = (cur.model || '').trim() || FREE_MODELS[id].model;
    if (id === 'image' && url.includes('127.0.0.1:9110') && (model === 'video' || model === 'sana')) {
      model = 'flux';
    }
    return [id, { url, model, hasKey: !!(sessionKeys[id] || '').trim() }];
  })
);

const uiBusy = {
  adapting: false,
  adaptSec: 0,
  adaptTimer: null,
  adaptAbort: null,
  adaptToken: '',
  generatingShots: false,
  creatingProject: false,
  savingProject: false,
  startingAutopilot: false,
  casting: '',
  castingProgressText: '',
  testingModel: '',
  redrawingShot: '',
  auditioning: '',
  uploadingBgm: false,
  exportingUrl: '',
};

const modelTestStatus = {};
const keyVisible = { text: false, image: false, tts: false, video: false };
const shotUndoStack = [];
const shotRedoStack = [];
const sceneUndoStack = [];
const charUndoStack = [];
const selectedShotUids = new Set();
let lastUndoInputKey = '';

let lightboxState = null;
let projectDrawerOpen = false;
let confirmDialogState = null;
let projectSearchQuery = '';
let pendingAdaptChoice = null; // 非阻塞缺失 Key 选择条，彻底淘汰原生 confirm()
let backendOffline = false;
let batchAutopilot = null;
let activeBatchTimer = null;
let isImeComposing = false;
let imeComposeClearTimer = null;
let lastModalTriggerEl = null;
let pendingFocusSelector = null;
let previewAudio = null;
let previewAudioObjUrl = '';
let playingPreviewKey = '';
let previewReqSeq = 0;

function askConfirmModal({ title = '操作确认', message = '', confirmText = '确认执行', cancelText = '取消', danger = false } = {}) {
  return new Promise((resolve) => {
    const activeEl = document.activeElement;
    if (activeEl && activeEl.id) lastModalTriggerEl = `#${activeEl.id}`;
    confirmDialogState = { title, message, confirmText, cancelText, danger, resolve };
    renderModals();
  });
}

function closeConfirmModal(accepted = false) {
  if (!confirmDialogState) return;
  const resolver = confirmDialogState.resolve;
  confirmDialogState = null;
  renderModals();
  if (typeof resolver === 'function') resolver(!!accepted);
}
let saveDebounceTimer = null;
let autoSyncTimer = null;
let activePollTimer = null;
let viewEpoch = 0;
let editVersion = 0;
let inflightCreatePromise = null;
let pendingResave = null;
let _lastSavedTextRef = null;
let _lastSavedProjStamp = '';
const dirtySceneIds = new Set();

function ico(sym) {
  return `<span aria-hidden="true">${sym}</span>`;
}

function focusVisibleTrigger(selector) {
  if (!selector) return;
  try {
    const candidates = Array.from(document.querySelectorAll(selector));
    const visible = candidates.find((el) => el.offsetParent !== null || el.getClientRects().length > 0);
    (visible || candidates[0])?.focus();
  } catch (_e) {}
}

function save(textOnly = false) {
  state.currentProjectId = state.novelResult?.projectId || state.currentProjectId || '';
  if (state.novelText !== _lastSavedTextRef) {
    _lastSavedTextRef = state.novelText;
    idbPutKey('active_text', { novelText: state.novelText || '', updatedAt: Date.now() });
  }
  if (!textOnly) {
    const pStamp = `${state.currentProjectId}:${editVersion}:${state.novelResult?.updatedAt || 0}`;
    if (pStamp !== _lastSavedProjStamp) {
      _lastSavedProjStamp = pStamp;
      idbPutKey('active_project', {
        currentProjectId: state.currentProjectId,
        novelResult: state.novelResult || null,
        shots: state.shots || [],
        updatedAt: Date.now(),
      });
    }
  }
  try {
    const slim = {
      page: state.page,
      uiMode: state.uiMode,
      storyboardView: state.storyboardView,
      expandedShotIdx: state.expandedShotIdx,
      ideaFilter: state.ideaFilter,
      rememberKeysOnDevice: state.rememberKeysOnDevice,
      hasEditedDraft: state.hasEditedDraft,
      currentProjectId: state.currentProjectId,
      title: state.title,
      genre: state.genre,
      duration: state.duration,
      targetDuration: state.targetDuration,
      narratorVoice: state.narratorVoice,
      episodeCount: state.episodeCount,
      batchEpisodeCount: state.batchEpisodeCount,
      activeEpisode: state.activeEpisode,
      style: state.style,
      negativePrompt: state.negativePrompt,
      logline: (state.logline || '').slice(0, 600),
      novelText: state.currentProjectId ? '' : (state.novelText || '').slice(0, 6000),
      preserveDialogue: state.preserveDialogue,
      burnSubtitles: state.burnSubtitles,
      subtitlePos: state.subtitlePos,
      subtitleSpeakerMode: state.subtitleSpeakerMode,
      bgmEnabled: state.bgmEnabled,
      bgmStyle: state.bgmStyle,
      bgmVolume: state.bgmVolume,
      customBgmUrl: state.customBgmUrl,
      customBgmName: state.customBgmName,
      speechSpeed: state.speechSpeed,
      titleOverlay: state.titleOverlay,
      endingCard: state.endingCard,
      i2vMode: state.i2vMode,
      useRefImages: state.useRefImages,
      modelTimeoutSec: state.modelTimeoutSec,
      safeZoneGuide: state.safeZoneGuide,
      widePlayer: state.widePlayer,
      foldSourceForm: state.foldSourceForm,
      modelConfigs: state.modelConfigs,
      shots: state.currentProjectId ? [] : (state.shots || []).slice(0, 20),
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(slim));
  } catch (_e) {}
}

// 仅做软保存文学原稿与分镜修改，绝不在输入分场剧本 1.5s 后自动触发 remap_scene_id 静默炸毁已渲染分镜！
function scheduleAutoBackendSync() {
  if (!state.novelResult?.projectId || (!state.dirtyShots && !state.dirtyScript && !state.dirtySourceText)) return;
  if (autoSyncTimer) clearTimeout(autoSyncTimer);
  autoSyncTimer = setTimeout(() => {
    autoSyncTimer = null;
    if (state.novelResult?.projectId && (state.dirtyShots || state.dirtyScript || state.dirtySourceText)) {
      syncProjectToBackend(true, {})
        .then(() => patchStoryboardToolbarDOM())
        .catch(() => {});
    }
  }, 1500);
}

function saveDebounced(textOnly = false) {
  editVersion += 1;
  if (saveDebounceTimer) clearTimeout(saveDebounceTimer);
  saveDebounceTimer = setTimeout(() => {
    saveDebounceTimer = null;
    save(textOnly);
  }, 180);
  scheduleAutoBackendSync();
}

function flushSave() {
  if (saveDebounceTimer) {
    clearTimeout(saveDebounceTimer);
    saveDebounceTimer = null;
  }
  save(false);
}

window.addEventListener('beforeunload', flushSave);
window.addEventListener('pagehide', flushSave);
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden') flushSave();
});

// 全局媒体互斥守卫：播放任一 <audio> 或 <video> 时自动暂停其余音视频与试听流，杜绝多轨混响吵闹！
document.addEventListener(
  'play',
  (ev) => {
    const target = ev.target;
    if (!(target instanceof HTMLMediaElement)) return;
    if (previewAudio && target !== previewAudio && !previewAudio.paused) {
      stopPreviewAudio();
    }
    document.querySelectorAll('video, audio').forEach((m) => {
      if (m !== target && !m.paused) {
        try {
          m.pause();
        } catch (_e) {}
      }
    });
  },
  true
);

// 小屏手机软键盘弹出时自动收起底部导航栏，释放编辑空间
document.addEventListener('focusin', (ev) => {
  if (window.innerWidth <= 760 && ev.target && ['INPUT', 'TEXTAREA'].includes(ev.target.tagName) && !['checkbox', 'radio', 'file', 'range'].includes(ev.target.type)) {
    document.body.classList.add('kb-open');
  }
});
document.addEventListener('focusout', () => {
  setTimeout(() => {
    const ac = document.activeElement;
    if (!ac || !['INPUT', 'TEXTAREA'].includes(ac.tagName)) {
      document.body.classList.remove('kb-open');
    }
  }, 120);
});

function syncPreviewButtonsDOM() {
  document.querySelectorAll('[data-preview-key]').forEach((btn) => {
    const k = btn.dataset.previewKey || '';
    const defaultLbl = btn.dataset.previewLabel || '🔊 试听';
    if (uiBusy.auditioning && uiBusy.auditioning === k) {
      btn.textContent = '⏳ 合成中…';
      btn.classList.add('active-preview');
    } else if (playingPreviewKey && playingPreviewKey === k) {
      btn.textContent = '⏹ 停止';
      btn.classList.add('active-preview');
    } else {
      btn.textContent = defaultLbl;
      btn.classList.remove('active-preview');
    }
  });
}

function ensurePreviewAudioUnlocked() {
  if (!previewAudio) {
    previewAudio = new Audio();
    previewAudio.playsInline = true;
    const clearPlayState = () => {
      playingPreviewKey = '';
      if (previewAudioObjUrl) {
        try {
          URL.revokeObjectURL(previewAudioObjUrl);
        } catch (_e) {}
        previewAudioObjUrl = '';
      }
      syncPreviewButtonsDOM();
    };
    previewAudio.addEventListener('ended', clearPlayState);
    previewAudio.addEventListener('pause', () => {
      if (playingPreviewKey) {
        playingPreviewKey = '';
        syncPreviewButtonsDOM();
      }
    });
  }
  return previewAudio;
}

function stopPreviewAudio() {
  previewReqSeq += 1;
  uiBusy.auditioning = '';
  playingPreviewKey = '';
  if (previewAudio) {
    try {
      previewAudio.pause();
    } catch (_e) {}
  }
  if (previewAudioObjUrl) {
    try {
      URL.revokeObjectURL(previewAudioObjUrl);
    } catch (_e) {}
    previewAudioObjUrl = '';
  }
  syncPreviewButtonsDOM();
}

function closeLightboxClean() {
  const modalRoot = document.getElementById('modal-root');
  if (modalRoot) {
    modalRoot.querySelectorAll('video, audio').forEach((m) => {
      try {
        m.pause();
        m.removeAttribute('src');
        m.load();
      } catch (_e) {}
    });
  }
  stopPreviewAudio();
  lightboxState = null;
  renderModals();
  patchAutopilotStaleBadgeDOM();
}

function pushSceneUndo(reason, scenesList) {
  sceneUndoStack.push({
    reason,
    projectId: state.novelResult?.projectId || '',
    episode: state.activeEpisode || 1,
    scenes: JSON.parse(JSON.stringify(scenesList || [])),
    shots: JSON.parse(JSON.stringify(state.shots || [])),
  });
  if (sceneUndoStack.length > 15) sceneUndoStack.shift();
}

function popSceneUndo() {
  const snap = sceneUndoStack.pop();
  if (!snap) {
    toast('没有可撤销的分场修改', 'warn');
    return;
  }
  if (snap.projectId !== (state.novelResult?.projectId || '') || snap.episode !== (state.activeEpisode || 1)) {
    toast('当前已切换剧目或集数，无法跨集撤销分场', 'warn');
    return;
  }
  if (state.novelResult?.script) {
    state.novelResult.script.scenes = snap.scenes;
  }
  const epObj = (state.novelResult?.episodes || []).find((e) => +e.episode === +(state.activeEpisode || 1));
  if (epObj) epObj.scenes = snap.scenes;
  state.shots = snap.shots;
  renumberShots();
  state.dirtyScript = true;
  state.dirtyShots = true;
  saveDebounced();
  syncProjectToBackend(true, {}).catch(() => {});
  toast(`↩ 已恢复分场与关联分镜：${snap.reason}`);
  render();
}

function abortActiveViewPolling() {
  viewEpoch += 1;
  if (activePollTimer) {
    clearTimeout(activePollTimer);
    activePollTimer = null;
  }
  if (activeBatchTimer) {
    clearTimeout(activeBatchTimer);
    activeBatchTimer = null;
  }
  stopPreviewAudio();
}

function pushShotUndo(reason = '分镜调整', clearRedo = true) {
  lastUndoInputKey = '';
  shotUndoStack.push({
    reason,
    projectId: state.novelResult?.projectId || '',
    episode: state.activeEpisode || 1,
    shots: JSON.parse(JSON.stringify(state.shots || [])),
  });
  if (shotUndoStack.length > 25) shotUndoStack.shift();
  if (clearRedo) shotRedoStack.length = 0;
}

function pushTextEditUndoOnce(shotIdx, field) {
  const key = `${state.novelResult?.projectId || 'draft'}:${state.activeEpisode || 1}:${shotIdx}:${field}`;
  if (lastUndoInputKey === key) return;
  pushShotUndo(`编辑 #${String(shotIdx + 1).padStart(3, '0')} ${field === 'line' ? '台词' : field === 'action' ? '动作' : '属性'}`);
  lastUndoInputKey = key;
}

function popShotUndo() {
  const last = shotUndoStack.pop();
  if (!last) {
    toast('没有可撤销的分镜操作', 'warn');
    return;
  }
  if (last.projectId !== (state.novelResult?.projectId || '') || last.episode !== (state.activeEpisode || 1)) {
    toast('当前已切换剧目或集数，无法跨集撤销', 'warn');
    return;
  }
  shotRedoStack.push({
    reason: last.reason,
    projectId: last.projectId,
    episode: last.episode,
    shots: JSON.parse(JSON.stringify(state.shots || [])),
  });
  if (shotRedoStack.length > 25) shotRedoStack.shift();
  state.shots = last.shots;
  renumberShots();
  saveDebounced();
  toast(`↩ 已撤销：${last.reason}`);
  render();
}

function popShotRedo() {
  const nextSnap = shotRedoStack.pop();
  if (!nextSnap) {
    toast('没有可重做的分镜操作', 'warn');
    return;
  }
  if (nextSnap.projectId !== (state.novelResult?.projectId || '') || nextSnap.episode !== (state.activeEpisode || 1)) {
    toast('当前已切换剧目或集数，无法跨集重做', 'warn');
    return;
  }
  pushShotUndo(nextSnap.reason, false);
  state.shots = nextSnap.shots;
  renumberShots();
  saveDebounced();
  toast(`↪ 已重做：${nextSnap.reason}`);
  render();
}

function popCharUndo() {
  const lastC = charUndoStack.pop();
  const chars = state.novelResult?.assets?.characters;
  if (!lastC || !chars || lastC.projectId !== state.novelResult?.projectId) return;
  chars.splice(Math.min(lastC.idx, chars.length), 0, lastC.char);
  if (state.novelResult?.storyBible?.characters) {
    state.novelResult.storyBible.characters.splice(Math.min(lastC.idx, state.novelResult.storyBible.characters.length), 0, {
      id: lastC.char.characterId,
      name: lastC.char.name,
      role: lastC.char.role,
      appearance: lastC.char.appearance,
      voice: lastC.char.voice,
      seed: lastC.char.seed,
    });
  }
  state.dirtyShots = true;
  saveDebounced();
  toast(`↩ 已恢复角色「${lastC.char.name}」`);
  render();
}

const NAV_ITEMS = [
  ['dashboard', '▦', '项目总览', '总览'],
  ['ideas', '✦', '灵感选品', '灵感'],
  ['novel', '✎', '剧本改编', '剧本'],
  ['asset-manager', '♙', '角色与配音', '角色'],
  ['storyboard', '▤', '分镜改词', '分镜'],
  ['assets', '🎬', '合成成片', '成片'],
  ['models', '⚙', '模型设置', '模型'],
];

const MOBILE_TABS = [
  ['dashboard', '▦', '总览'],
  ['novel', '✎', '剧本'],
  ['asset-manager', '♙', '角色'],
  ['storyboard', '▤', '分镜'],
  ['assets', '🎬', '成片'],
];

const PIPELINE_STEPS = [
  ['ideas', '① 挑爆款题材'],
  ['novel', '② 生成剧本'],
  ['asset-manager', '③ 选角配音'],
  ['storyboard', '④ 改词排镜'],
  ['assets', '⑤ 合成抖音成片'],
];

const BUILTIN_IDEAS = [
  ['先婚后爱·契约变真心', '都市情感 / 女频甜宠', '9.9', '冷面继承人一纸契约闪婚普通女主，在家族刁难中暗中护短，从利益捆绑走向双向沦陷。'],
  ['办公室隐婚·公开反击', '都市情感 / 职场爽文', '9.7', '实习生与空降总裁隐婚，遭职场霸凌抢功时当众亮出最高权限工牌与婚戒强势反击。'],
  ['桃花马上·替嫁破局', '古装情感 / 宅斗逆袭', '9.8', '庶女被迫替嫁入危机四伏的侯府，新婚夜掀盖头亮出三年旧账残页，与世子联手肃清内宅。'],
  ['清醒大女主·择局翻盘', '古风权谋 / 女性成长', '9.6', '不恋爱脑的名门弃女执掌商号命脉，步步设局引幕后黑手入瓮，凭智谋登顶掌局。'],
  ['十日倒计时·末日求生', '科幻脑洞 / 男频生存', '9.8', '全城上空浮现十日归零血色倒计时，主角发现时间循环漏洞，在封闭避难所揪出伪装者。'],
  ['斩神少年·城市守夜人', '玄幻漫剧 / 热血高燃', '9.9', '暴雨夜都市上空裂开远古阵纹，平凡少年掌心刀印觉醒，持古刀镇守整座人间城池。'],
  ['一家三口·校园错位', '家庭喜剧 / 身份反差', '9.5', '年轻爸妈意外以特聘助教身份进入叛逆儿子的大学课堂，日常掉马危机笑料百出又温情治愈。'],
  ['八十年代·双向奔赴', '年代情感 / 怀旧致富', '9.6', '八十年代国营厂街巷烟火气，返城青年与技术骨干携手白手起家，打造时代商业传奇。'],
  ['病娇拉扯·双向救赎', '都市悬疑 / 心理博弈', '9.5', '双面心理师与身负旧案秘密的委托人互相试探拆招，在危险边缘成为彼此唯一救赎。'],
  ['失踪归来·全员改写结局', '悬疑反转 / 身份谜局', '9.7', '失踪三年的妹妹雨夜打来神秘警告电话，主角顺着线索揭开全员谎言背后的惊天真相。'],
  ['穿书觉醒·拒走原剧情', '穿书脑洞 / 反套路爽剧', '9.8', '恶毒女配突然觉醒弹幕视角，当场撕掉陷害剧本反向助攻女主，把反派男主整不会了。'],
  ['万妖图录·契约异兽', '东方奇幻 / 漫剧冒险', '9.4', '古籍修复师意外唤醒《万妖图录》，在现代街巷收服失控上古异兽，追查封印破碎之谜。'],
  ['罪妻开荒·边关建城', '古风漫剧 / 基建逆袭', '9.6', '被流放苦寒边关的工科女主带着全家烧砖引水、屯田练兵，把荒凉卫所建成天下第一雄关。'],
  ['废柴鉴宝·捡漏翻身', '都市异能 / 男频逆袭', '9.5', '古玩街学徒意外获得器物记忆回溯能力，一眼看穿赝品局中局，拍卖会上惊艳四座。'],
  ['女相师·一卦改命', '古风悬疑 / 相术破局', '9.4', '精通骨相堪舆的江湖少女受邀入京查悬案，一卦算破权臣百年换命秘术。'],
  ['扫黑行动·卧底归来', '都市刑侦 / 硬核博弈', '9.6', '潜伏五年的王牌卧底在收网前夜遭遇内鬼泄密，极限24小时孤身护送核心账本归案。'],
].map(([title, trend, score, note]) => ({ title, trend, score, note, source: '短剧热播榜题材节拍库' }));

function esc(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function mediaUrl(relPath, bust = '') {
  if (!relPath) return '';
  if (/^https?:\/\//i.test(relPath)) return relPath;
  const suffix = bust ? `${relPath.includes('?') ? '&' : '?'}v=${encodeURIComponent(bust)}` : '';
  return `${API_BASE}${relPath}${suffix}`;
}

function mediaThumbUrl(relPath, bust = '') {
  if (!relPath) return '';
  if (/^https?:\/\//i.test(relPath)) return relPath;
  const thumbRel = relPath.startsWith('/media/') ? `/media-thumb/${relPath.slice(7)}` : relPath;
  const suffix = bust ? `${thumbRel.includes('?') ? '&' : '?'}v=${encodeURIComponent(bust)}` : '';
  return `${API_BASE}${thumbRel}${suffix}`;
}

function styleForGenre(genre) {
  const g = String(genre || '');
  if (/古装|古风|宅斗|权谋|替嫁|边关|相术/.test(g)) return '古风电影感·唯美东方光影';
  if (/科幻|末日|星际|倒计时/.test(g)) return '科幻末世·冷峻电影质感';
  if (/玄幻|奇幻|修仙|漫剧|斩神|万妖/.test(g)) return '高燃赛博国漫风·二次元赛璐璐插画';
  if (/悬疑|刑侦|卧底|扫黑|心理/.test(g)) return '冷峻悬疑电影质感·高反差暗调光影';
  if (/穿书|反套路/.test(g)) return '明快都市·时尚反差质感';
  if (/年代/.test(g)) return '年代胶片·暖调怀旧质感';
  if (/喜剧|家庭/.test(g)) return '明快生活流·温暖轻喜色调';
  if (/纯爱|契约|甜|情感/.test(g)) return '唯美真人影视风·电影级冷暖光影';
  return '电影感·都市霓虹';
}

function ideaBrief(x) {
  const title = x.title || '';
  const trend = x.trend || '';
  const merged = `${title} ${trend}`;
  if (/穿书|弹幕|反套路/.test(merged)) {
    return `第一章 弹幕觉醒\n订婚宴后台休息室，千金女配林小满刚端起道具红酒，眼前突然飘过满屏金色剧透弹幕。\n林小满（内心OS）：什么？！按原书剧情递这杯酒，我三集之内就会破产领盒饭？！\n\n第二章 反向助攻\n林小满当场把问题酒杯扣进垃圾桶，转头拉住女主陈果直接塞给她一份城南地皮合同。\n林小满：别管那个渣男了，姐姐带你合伙搞事业赚他十个亿！\n周叙白：……她今天怎么不按套路出牌？\n\n第三章 反派破防\n原本等着看戏的总裁周叙白看着两人联手买空核心标段，彻底乱了阵脚主动追出门外。\n周叙白：林小姐，你撕掉的剧本里，下一章明明写的是我们联姻。`;
  }
  if (/斩神|万妖|奇幻|玄幻|异兽/.test(merged)) {
    return `第一章 刀印苏醒\n暴雨倾盆的跨江天桥上，夜空骤然裂开百丈赤金阵纹，少年顾斩掌心沉寂十年的古刀印记炽烈燃烧。\n顾斩：封印松动了——今晚半步也不能让异兽越过江岸！\n\n第二章 钟楼交锋\n黑衣执剑人沈夜白踏空截断退路，灵媒少女阿璃展开古卷结界稳住街巷防线。\n沈夜白：凭你刚觉醒的微末灵力，也敢替整座城扛下噬城大阵？\n阿璃：顾斩看左肩！那是他强行催动禁术留下的破绽！\n\n第三章 一刀镇城\n顾斩横刀腾空劈碎阵眼核心，晨光刺破黑雾，古卷末页却浮现出神明猎杀榜第一顺位的名字。\n顾斩（内心OS）：猎杀榜榜首竟然写着我十年前失踪的父亲？！`;
  }
  if (/卧底|扫黑|刑侦/.test(merged)) {
    return `第一章 收网惊变\n雨夜废弃码头集装箱旁，潜伏五年的卧底警员陆峥刚拿到核心加密账本，联络耳机里突然传来内鬼锁死出口的警报。\n陆峥（内心OS）：收网前夜泄密……专案组内部果然藏着保护伞！\n\n第二章 窄巷突围\n集团二把手赵泰带着打手封死巷口步步逼近，刑侦队长沈队驾车撞开铁门火力接应。\n赵泰：把账本交出来，不然今晚谁也别想活着走出港区！\n陆峥：五年黑锅我背够了，这份铁证今天必须摆上审判席！\n\n第三章 内鬼现形\n警笛划破长空合围码头，陆峥翻开账本末页，汇款代号竟直指专案组最高层。\n沈队：先别挂电话——指挥中心刚才发来的撤退令是伪造的！`;
  }
  if (/鉴宝|捡漏|战神|逆袭男|异能/.test(merged)) {
    return `第一章 看出夹层\n江城春拍大厅聚光灯下，豪门恶少赵天豪高价拍下伪造古画嘲笑学徒秦渊，秦渊指尖触碰画轴瞬间回溯百年记忆画面。\n秦渊：这幅表面赝品不值三百块，但画轴夹层里的镇国古印值三个亿。\n赵天豪：一个古玩街打杂的穷小子，也敢在本少面前装鉴宝宗师？\n\n第二章 虎符现世\n秦渊当众轻叩机关取出赤金古印，泰斗楚老快步登台颤声行礼，全场名流哗然起立。\n楚老：失传百年的天工真迹重现人间，小友眼力简直神乎其技！\n\n第三章 暗藏血案\n秦渊摩挲古印底部微雕暗码，赫然认出当年父母失踪前留下的求救印记。\n秦渊（内心OS）：原来当年设局害我全家的幕后买家，今晚就坐在这间拍卖厅里！`;
  }
  if (/失踪|悬疑|心理|病娇|谜局/.test(merged)) {
    return `第一章 午夜来电\n暴雨倾盆的旧公寓走廊声控灯逐盏熄灭，青年林默手机突然震动，屏幕跳出失踪三年的妹妹苏禾的号码。\n苏禾：哥，千万别开防盗门！门外敲门的那个东西不是我！\n林默：小禾？！你到底被困在哪里？\n\n第二章 心理拆招\n双面心理顾问秦峥推门出现在楼道阴影中，林默不动声色藏起刚从暗格翻出的停摆怀表。\n秦峥：三年前的案子早就结了，林先生何必抓着幻觉不放？\n林默（内心OS）：他袖口沾着和门外脚印一模一样的红泥——他刚刚就在门外！\n\n第三章 录音反转\n林默反手播放怀表夹层微型芯片里的原始录音，整栋公寓隐藏广播突然同步响起倒计时。\n林默：原来从搬进这间公寓第一天起，整座楼就是你们布好的楚门实验室！`;
  }
  if (/虐恋|追妻|替身|离婚/.test(merged)) {
    return `第一章 协议两清\n豪门别墅水晶灯下，苏晚平静摘下婚戒放在签好字的离婚协议上，推到总裁傅斯年面前。\n苏晚：三年契约到期，你的白月光回来了，傅太太的位置我让给她。\n傅斯年：欲擒故纵也要有个限度，离开傅家你连三天都撑不下去。\n\n第二章 铁证揭穿\n傅斯年在主卧保险柜翻出三年前真正的骨髓捐献单，助理陈默推门呈上白月光伪造信物的监控录音。\n陈默：傅总查清楚了！当年冒死救您的人一直是太太，林小姐手里的信物是偷来的！\n\n第三章 高攀不起\n国际珠宝大秀聚光灯下，苏晚以首席设计师身份惊艳压轴登场，浑身湿透的傅斯年红着眼眶被保镖拦在红毯外。\n苏晚：傅先生请自重，迟来的深情比草都轻贱。`;
  }
  if (/喜剧|家庭|错位/.test(merged)) {
    return `第一章 意外同框\n大学公开课阶梯教室里，新聘女教授林晚刚转身写完板书，后排男生周小川手里的冰奶茶啪嗒掉在地上。\n周小川（内心OS）：救命！讲台上那位客座教授怎么是我亲妈？！\n林晚：后排压棒球帽那位同学，请你起来回答一下这道案例题。\n周小川：老、老师，我这道题选C，绝对没有开小差！\n\n第二章 食堂约法\n教工食堂角落里，母亲林晚、助教父亲周琛与儿子周小川隔着餐盘压低声音紧急约法三章。\n周琛：咳，在学校一律按师生称呼，谁先说漏嘴回家包一个月家务！\n\n第三章 护短高光\n导员办公室里校外黑中介企图拿霸王合同讹诈学生，林晚与周琛默契亮出国家级首席顾问聘书霸气护短。\n林晚：欺负我的学生之前，建议先查查这份行业标准是谁起草的！`;
  }
  if (/八十年代|年代情感|怀旧致富/.test(merged)) {
    return `第一章 返城立摊\n八十年代国营棉纺厂大门口蝉鸣阵阵，返城女青年沈秀兰当众拆穿二道贩子的瑕疵布骗局，技术骨干陆建军拎着扳手替她撑腰。\n沈秀兰：这批残次布谁敢坑街坊邻里，今天我就跟谁较真到底！\n陆建军：眼光够准啊同志，连三号织机的暗纹瑕疵都让你一眼看穿了。\n\n第二章 灯下赶制\n筒子楼院坝里流言四起，沈秀兰连夜踩着缝纫机赶出首批港风改良风衣，好姐妹赵春花骑着二八大杠送来供销社紧俏批条。\n赵春花：秀兰快看！百货大楼采购科长亲自来咱们摊位订货了！\n\n第三章 携手办厂\n展销会大厅鞭炮齐鸣，沈秀兰与陆建军并肩签下两千件大单挂起第一家民营制衣厂招牌，邮电员忽然送来深圳特区加急电报。\n陆建军：机器图纸和货源我全包了，往后你想闯多大舞台我都陪你去！`;
  }
  if (/先婚后爱|契约|隐婚|纯爱|甜宠|双向奔赴/.test(merged)) {
    return `第一章 闪婚契约\n大雨倾盆的民政局屋檐下，清冷画师新娘苏晚与冷面总裁傅斯年并肩握着刚盖钢印的结婚证。\n苏晚：傅先生，说好了只做一年协议夫妻，到期互不纠缠。\n傅斯年：成交，既签了我的名字，从今天起没人敢让你受半分委屈。\n\n第二章 家宴护妻\n豪门家宴长桌上势利亲戚故意刁难，总裁傅斯年当众将家族最高副卡与股权书推到妻子苏晚面前，闺蜜林小雨在旁捂嘴惊叹。\n苏晚：不必拿家规压我，这份独立画展合约我自己签得起。\n傅斯年：我的太太，什么时候轮得到外人指手画脚？\n林小雨：天哪，傅总看苏晚姐的眼神哪里像协议逢场作戏！\n\n第三章 十年暗恋\n苏晚在顶层书房偶然翻开傅斯年锁在书房的旧速写本，发现整本画满十年前穿白裙的自己，傅斯年推门缓步走近。\n苏晚（内心OS）：这些速写上的日期……难道他十年前就已经认识我了？\n傅斯年（内心OS）：你以为是一纸契约临时起意，其实为了站在你身边，我等了整整十年。`;
  }
  if (/古装|古风|宅斗|权谋|替嫁|边关|相术/.test(merged)) {
    return `第一章 红妆破局\n侯府喜堂红烛摇曳，被迫替嫁的嫡女沈知微当众掀开红盖头，指尖夹着半页染血旧婚书。\n沈知微：这桩李代桃僵的婚事，诸位还要演到几时？\n萧执：有趣，敢在本世子喜堂上亮底牌的，你是头一个。\n\n第二章 暗阁查账\n沈知微与世子萧执由试探转为联手，在书房暗阁翻出三年前库银亏空的私印旧账。\n沈知微（内心OS）：袖口这道暗纹，果然与前世害我满门之人脱不了干系！\n\n第三章 当堂反转\n贴身侍女青禾冒雪闯入正厅呈上经手管事亲笔供状，当堂撕开伪善长辈的假面。\n青禾：慢着！当年经手管事留了血书供状在此！`;
  }
  if (/科幻|末日|倒计时/.test(merged)) {
    return `第一章 倒计时降临\n午夜零点整座避难所主控室响起刺耳警报，青年林澈手腕浮现上一轮时间循环残留的金色坐标。\n林澈（内心OS）：第十次循环开始了，还剩最后六十秒，绝不能让气闸门提前锁死！\n\n第二章 气闸对峙\n防卫长官韩牧野带队封锁走廊，女研究员苏零撞开侧门高举原始实验黑匣芯片。\n韩牧野：交出最高密钥，否则谁也别想离开底层隔离区！\n苏零：别信他的广播，地表辐射读数（00:15）根本是伪造的！\n\n第三章 天穹镜像\n林澈将芯片插入主控台当众揭穿清洗计划，气闸巨门轰然开启，云层之上竟倒悬着另一座一模一样的城池。\n林澈：等等……天上那座倒悬的城市究竟是什么？！`;
  }
  return `第一章 宴会亮剑\n庆功宴大厅聚光灯下，干练女主苏晚直接把诬陷她的替罪协议重重摔在董事会长桌上。\n苏晚：这份背锅协议，我一个字都不会签！\n陈修远：走出这道门，整个行业没人敢录用你！\n\n第二章 设局引蛇\n集团顶层走廊里，苏晚指尖轻按手机录音键冷静设局，副总陈修远连夜潜入档案室企图销毁转账凭据。\n苏晚（内心OS）：他越急着掩盖痕迹，留下的铁证就越致命。\n\n第三章 当众反转\n女助理林小雨推开会议室大门将加盖公章的原件投上巨幕，全场风向彻底逆转。\n林小雨：原始合同和全程录音都在这里，真正掏空项目资金的人是陈副总！`;
}

function toast(text, level = 'info', ms = 3400, actionLabel = '', onAction = null) {
  let stack = document.querySelector('.toast-stack');
  if (!stack) {
    stack = document.createElement('div');
    stack.className = 'toast-stack';
    stack.setAttribute('role', 'status');
    stack.setAttribute('aria-live', 'polite');
    document.body.append(stack);
  }
  while (stack.children.length >= 3) {
    stack.firstElementChild.remove();
  }
  const item = document.createElement('div');
  item.className = `toast ${level === 'warn' || level === 'error' ? level : ''}`.trim();
  const span = document.createElement('span');
  span.textContent = text;
  item.append(span);
  if (actionLabel && typeof onAction === 'function') {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'toast-act';
    btn.textContent = actionLabel;
    btn.onclick = () => {
      item.remove();
      onAction();
    };
    item.append(btn);
  }
  stack.append(item);

  let timer = setTimeout(() => item.remove(), actionLabel ? Math.max(ms, 5500) : ms);
  const pause = () => {
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
  };
  const resume = () => {
    pause();
    timer = setTimeout(() => item.remove(), 2600);
  };
  item.addEventListener('mouseenter', pause);
  item.addEventListener('mouseleave', resume);
  item.addEventListener('focusin', pause);
  item.addEventListener('focusout', resume);
}

function setOfflineBannerState(isOffline) {
  if (backendOffline === isOffline) return;
  backendOffline = isOffline;
  const bar = document.getElementById('offline-status-banner');
  if (bar) bar.style.display = isOffline ? 'flex' : 'none';
}

function humanizeClientError(err) {
  const msg = String(err?.message || err || '');
  if (err?.name === 'AbortError' || /aborted|timeout|超时/i.test(msg)) {
    return '请求响应超时：本地或上游模型处理时间较长，请稍候重试';
  }
  if (/Failed to fetch|NetworkError|Load failed|ERR_CONNECTION/i.test(msg)) {
    setOfflineBannerState(true);
    return '无法连接后端服务（127.0.0.1:9100）：请检查本地服务是否运行或网络是否闪断，已为您本地缓存草稿';
  }
  return msg;
}

async function apiFetch(url, options = {}, timeoutMs = 45000) {
  const extSignal = options.signal;
  const ctrl = new AbortController();
  const tid = timeoutMs > 0 ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
  if (extSignal) {
    if (extSignal.aborted) ctrl.abort();
    else extSignal.addEventListener('abort', () => ctrl.abort(), { once: true });
  }
  try {
    const resp = await fetch(url, { ...options, signal: ctrl.signal });
    setOfflineBannerState(false);
    return resp;
  } catch (err) {
    if (extSignal?.aborted) throw err;
    throw new Error(humanizeClientError(err));
  } finally {
    if (tid) clearTimeout(tid);
  }
}

async function readJsonSafe(resp) {
  const raw = await resp.text();
  let data = null;
  try {
    data = raw ? JSON.parse(raw) : {};
  } catch (_e) {
    data = { detail: raw.slice(0, 180) || `服务返回异常 (${resp.status})` };
  }
  if (!resp.ok) {
    let msg =
      resp.status === 502 || resp.status === 503 || resp.status === 504
        ? `上游模型网关繁忙或不可达 (${resp.status})`
        : resp.status === 413
        ? '上传内容体积超出安全限制 (413)'
        : `请求未成功 (${resp.status})`;
    if (Array.isArray(data?.detail)) {
      msg = data.detail.map((d) => `${(d.loc || []).slice(1).join('.') || '参数'}：${d.msg || '格式有误'}`).join('；');
    } else if (typeof data?.detail === 'string' && data.detail.trim()) {
      msg = data.detail.trim();
    } else if (data?.detail && typeof data.detail === 'object') {
      msg = JSON.stringify(data.detail);
    }
    throw new Error(msg);
  }
  return data;
}

function isKeylessBase(url) {
  try {
    const clean = String(url || '').trim().replace(/#$/, '');
    const h = new URL(clean).hostname.toLowerCase();
    if (['127.0.0.1', 'localhost', '::1', '[::1]', '0.0.0.0', 'host.docker.internal'].includes(h) || h.endsWith('.local')) {
      return true;
    }
    if (/^(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)/.test(h)) return true;
    return false;
  } catch (_e) {
    return false;
  }
}

function modelStateStatus(id) {
  const c = (state.modelConfigs || {})[id] || {};
  if (!(c.url && c.model)) return { code: 'empty', label: '○ 未配置' };
  if (isKeylessBase(c.url)) return { code: 'free', label: c.url.includes(':9110') ? '✓ 内置免费网关' : '✓ 内网免 Key 服务' };
  if ((sessionKeys[id] || '').trim()) return { code: 'ready', label: '✓ 自有密钥已就绪' };
  return { code: 'missing_key', label: '⚠️ 待填 API Key' };
}

function attachLLM(body, tc) {
  if (!(tc && tc.url && tc.model)) return 'unconfigured';
  const key = (sessionKeys.text || '').trim().replace(/^Bearer\s+/i, '');
  if (!key && !isKeylessBase(tc.url)) return 'missing_key';
  body.llm = {
    base_url: tc.url,
    model: tc.model,
    api_key: key,
    timeout: Math.max(30, Math.min(600, parseInt(state.modelTimeoutSec, 10) || 180)),
  };
  return 'ok';
}

function mediaCfg(id) {
  const c = (state.modelConfigs || {})[id] || {};
  if (!(c.url && c.model)) return null;
  const key = (sessionKeys[id] || '').trim().replace(/^Bearer\s+/i, '');
  if (!key && !isKeylessBase(c.url)) return null;
  return {
    base_url: c.url,
    model: c.model,
    api_key: key,
    timeout: Math.max(30, Math.min(600, parseInt(state.modelTimeoutSec, 10) || 180)),
  };
}

function getMissingMediaKeyLabels(capIds) {
  const capNames = { image: '画图模型', tts: '配音模型', video: '图生视频模型' };
  const missing = [];
  for (const id of capIds) {
    const c = (state.modelConfigs || {})[id] || {};
    if (c.url && c.model && !isKeylessBase(c.url) && !(sessionKeys[id] || '').trim()) {
      missing.push(`${capNames[id] || id}（${c.model}）`);
    }
  }
  return missing;
}

async function guardMissingMediaKeysOrProceed(capIds) {
  const missing = getMissingMediaKeyLabels(capIds);
  if (!missing.length) return true;
  const goModels = await askConfirmModal({
    title: '检测到远程商业模型尚未填写 API Key',
    message: `您配置的 ${missing.join('、')} 尚未填写 API Key。建议前往「模型设置」填写密钥（或一键切回本机内置免费网关），否则该项将降级为分镜排练卡/静音。现在去填写吗？`,
    confirmText: '去模型页配置',
    cancelText: '暂不填写，继续执行',
    danger: false,
  });
  if (goModels) {
    state.page = 'models';
    save();
    render();
    return false;
  }
  return true;
}

function humanizeLog(line) {
  return String(line || '')
    .replace(/\(local\)|（local）/g, '（动态分镜卡）')
    .replace(/\(model\)|（model）/g, '（AI 真图）')
    .replace(/\(cache\)|（cache）/g, '（复用缓存）');
}

function parseLineSpeakerClient(rawLine) {
  const s = String(rawLine || '').trim();
  const sysM = s.match(/^【\s*(系统(?:提示|警告|播报)?|AI主脑|热搜(?:爆|榜)?)\s*[：:]?\s*(.+?)】$/);
  if (sysM) return { speaker: '系统提示', lineType: 'narration', body: sysM[2].trim(), isNarr: true };
  const carM = s.match(/^【\s*(微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示)\s*】\s*(?:([\u4e00-\u9fa5A-Za-z\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7f ]{1,24}?)\s*[：:])?\s*(.+)$/);
  if (carM) return { speaker: (carM[2] || '').trim() || '系统提示', lineType: carM[2] ? 'os' : 'narration', body: carM[3].trim(), hasExplicitOs: !!carM[2] };
  const m = s.match(/^([^\n：:]{1,24}?)(?:\s*[（(]([^）)\n]{1,24})[）)])?(?:\s*[（(]([^）)\n]{1,24})[）)])?\s*([：:])\s*(.+)$/);
  if (!m) return { speaker: '', lineType: '', body: s };
  const spk = m[1].trim();
  const paren = `${m[2] || ''} ${m[3] || ''}`.trim();
  const colon = m[4];
  if (/^(?:P\.?S\.?|注|附注|备注|作者(?:有话说)?)$/i.test(spk)) return { speaker: '', lineType: '', body: '' };
  if ((colon === ':' && /\d$/.test(spk)) || /[，。！？!?；;]/.test(spk)) return { speaker: '', lineType: '', body: s };
  const isNarr = /^(?:旁白|画外音|解说|解说员|讲述人|说书人|系统|系统提示|系统警告|系统播报|AI主脑|微信消息|短信|来电显示|新闻播报|弹幕|Narrator|System|Voiceover|VO)$/i.test(spk);
  const hasExplicitOs = /OS|内心|心声|独白|回忆|闪回|电话那头|心の声|속마음|เสียงในใจ|aside|thought/i.test(paren);
  const ltype = hasExplicitOs ? 'os' : isNarr ? 'narration' : 'dialogue';
  return { speaker: isNarr ? (/系统|AI|System|微信|短信|来电|弹幕/i.test(spk) ? '系统提示' : '旁白') : spk, lineType: ltype, body: m[5].trim(), isNarr, hasExplicitOs };
}

function isKnownShotSpeakerCandidate(candSpk, parsedInfo) {
  if (!candSpk) return false;
  if (parsedInfo?.isNarr || parsedInfo?.hasExplicitOs) return true;
  if (/^(?:众人|全场|所有人|群演|宾客|Crowd)$/i.test(candSpk)) return true;
  const chars = state.novelResult?.assets?.characters || state.novelResult?.storyBible?.characters || [];
  if (chars.some((c) => String(c.name || '').trim() === candSpk)) return true;
  if (/规则|警告|注意|提示|真相|反转|曝光|第[零一二三四五六七八九十百0-9]+[条章项则]|倒计时|\d|[，。！？!?；;、]/.test(candSpk)) return false;
  if (!chars.length) return candSpk.length <= 6;
  const matchedExisting = chars.some((c) => {
    const nm = String(c.name || '').trim();
    return nm && (nm === candSpk || (nm.length === 3 && nm.slice(1) === candSpk) || (candSpk.length <= 4 && nm[0] === candSpk[0] && /[总董少爷哥姐夫人小姐太太王爷世子侯爷娘娘妃队父母氏老]$/.test(candSpk)));
  });
  if (matchedExisting) return true;
  if (/^[\u4e00-\u9fa5]{2,4}$/.test(candSpk)) {
    return !/^[我你他她它在从向把被将让给对这那又也却便只正]|[上下里内外前后地得着了过吗呢吧啊]$/.test(candSpk);
  }
  if (/^[A-Z][a-z]{1,13}(?:\s+[A-Z][a-z]{1,13})?$/.test(candSpk)) {
    return !/^(?:The|This|That|What|When|Where|Why|How|Who|She|Her|His|Him|You|They|But|And|For|With|From|Into|Stay|Stop|Wait|Look|Sign|Open|Never|Rule|Warning|Note|Time|Step)$/i.test(candSpk.split(/\s+/)[0]);
  }
  return /^(?:[\u3040-\u30ff]{2,8}|[\uac00-\ud7af]{2,5}|[\u0e00-\u0e7f]{2,16})$/.test(candSpk);
}

const STAGE_HINT_CLIENT_RE = /^(?:(?:(?:内心)?(?:OS|独白|心声)|旁白|画外音|闪回|回忆|电话那头|冷笑|苦笑|轻笑|嗤笑|嘲讽|哽咽|哭腔|抽泣|流泪|怒(?:吼|道|喝)?|愤怒|暴怒|咆哮|厉喝|厉声|低声|压低(?:声音)?|沉声|冷声|哑声|阴冷|温柔|轻声|柔声|沙哑|颤抖|颤声|咬牙|挑眉|抬眸|转身|停顿|叹气|喘息|耳语|威严|伪善|急切|慌张|惊恐|尖叫|心の声|モノローグ|怒り|震え声|泣き声|속마음|독백|분노|떨리는\s*목소리|เสียงในใจ|เสียงสั่น|冷笑して|怒って|泣きながら|小声で|ささやき|화내며|울먹이며|속삭이며|โกรธ|ร้องไห้|กระซิบ|สะอื้น)(?:[\u4e00-\u9fa5，,。！!？?\s]{0,6})|(?:os|v\.?o\.?)(?:[\s:：]+[\u4e00-\u9fa5A-Za-z ]{1,6})?|(?:voice[-\s]?over|off[-\s]?screen|flashback|aside|thought|coldly|softly|whisper(?:ing|s)?|angrily|furious(?:ly)?|trembling|quivering|panting|gasping|sarcastic(?:ally)?|shouting|screaming|sigh(?:s|ing)?|laugh(?:s|ing)?|sob(?:s|bing)?|pause|beat)(?![A-Za-z0-9\-_])(?:\s+[A-Za-z]{1,12})?)$/i;

function estimateSpokenSec(lineText, speedOverride = null) {
  const parsed = parseLineSpeakerClient(lineText);
  const body = parsed.body.replace(/[（(]([^）)]*)[）)]/g, (full, inner) => (STAGE_HINT_CLIENT_RE.test(String(inner || '').trim()) ? '，' : full));
  const commaCount = (body.match(/[，、；｡､,;]/g) || []).length;
  const stopCount = (body.match(/[。！？｡!?…]/g) || []).length;
  const cjkChars = (body.match(/[\u4e00-\u9fff]/g) || []).length;
  const kanaChars = (body.match(/[\u3040-\u30ff\u31f0-\u31ff]/g) || []).length;
  const koChars = (body.match(/[\uac00-\ud7af\u3130-\u318f]/g) || []).length;
  const bodyNoThaiTone = body.replace(/[\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]/g, '');
  const thChars = (bodyNoThaiTone.match(/[\u0e00-\u0e7f]/g) || []).length;
  const nonAsian = body.replace(/[\u4e00-\u9fff\u3040-\u30ff\u31f0-\u31ff\uac00-\ud7af\u3130-\u318f\u0e00-\u0e7f]/g, ' ');
  const latinWords = (nonAsian.match(/[A-Za-z0-9\u00c0-\u024f\u1e00-\u1eff]+(?:'[A-Za-z0-9]+)?/g) || []).length;
  const asianTotal = cjkChars + kanaChars + koChars + thChars;
  const dispUnits = asianTotal + latinWords;
  if (!dispUnits) return { chars: 0, sec: 0, label: '' };
  const speed = +(speedOverride || state.speechSpeed) || 1.08;
  const pauseSec = commaCount * 0.22 + stopCount * 0.30;
  const rawSpeak =
    cjkChars / (4.2 * speed) +
    kanaChars / (6.2 * speed) +
    koChars / (4.8 * speed) +
    thChars / (7.5 * speed) +
    latinWords / (2.6 * speed);
  const sec = Math.max(0.8, Math.round((rawSpeak + pauseSec + 0.32) * 10) / 10);
  const label =
    latinWords > 0 && asianTotal === 0
      ? `${latinWords} 词`
      : latinWords > 0
      ? `${asianTotal}字+${latinWords}词`
      : `${asianTotal} 字`;
  return { chars: dispUnits, sec, label };
}

function clampShotDuration(val) {
  return Math.min(60, Math.max(0.5, Math.round((parseFloat(val) || 4) * 2) / 2));
}

function totalPlannedSeconds() {
  return Math.round((state.shots || []).reduce((acc, s) => acc + (+s.duration || 4), 0) * 10) / 10;
}

function splitSceneLocAndSize(sceneStr) {
  const raw = String(sceneStr || '').trim();
  const lastDot = raw.lastIndexOf('·');
  if (lastDot < 0) return { loc: raw || '现场', size: '中景' };
  const locPart = raw.slice(0, lastDot).trim();
  const sz = raw.slice(lastDot + 1).trim();
  return { loc: locPart || '现场', size: sz || '中景' };
}

function currentEpisodeRender() {
  const epNum = state.activeEpisode || 1;
  const epObj = (state.novelResult?.episodes || []).find((e) => +e.episode === +epNum);
  const jobMatch =
    state.autopilot &&
    state.autopilot.projectId === state.novelResult?.projectId &&
    (+state.autopilot.episode || 1) === +epNum
      ? state.autopilot
      : null;
  const rec = epObj?.render || (epNum === +(state.novelResult?.activeEpisode || 1) ? state.novelResult?.render : null);
  return { job: jobMatch, render: rec };
}

function completionPercent() {
  const shots = state.shots || [];
  if (!shots.length) return 0;
  const { job, render } = currentEpisodeRender();
  if ((job && job.status === 'success') || (render?.output && !render?.stale)) return 100;
  if (job && job.status === 'running') return Math.round(job.percent || 0);
  const done = shots.filter((x) => x.status === '已完成').length;
  return done > 0 ? Math.round((done / shots.length) * 100) : 0;
}

function realStepIndex() {
  const { job, render } = currentEpisodeRender();
  if (job?.status === 'success' || render?.output) return 4;
  if (job?.status === 'running') return 4;
  if (state.novelResult?.projectId || Array.isArray(state.novelResult?.assets?.characters)) {
    const hasAnyAsset = !!(
      state.novelResult?.assets?.castingApproved ||
      (state.novelResult?.assets?.characters || []).some((c) => c.image) ||
      (state.shots || []).some((s) => s.image || s.audio || s.clip)
    );
    if (state.page === 'storyboard') return 3;
    if (state.page === 'assets') return 4;
    if (state.page === 'asset-manager' || !hasAnyAsset) return 2;
    return 3;
  }
  if ((state.novelText || '').length >= 15) return 1;
  return 0;
}

function formatRelTime(ms) {
  if (!ms) return '';
  const diff = Math.max(0, Math.floor((Date.now() - ms) / 1000));
  if (diff < 60) return '刚刚';
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟前`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}小时前`;
  return `${Math.floor(diff / 86400)}天前`;
}

// ---------------------------------------------------------------- 多项目安全切换、复制、导入与脏数据保护

async function syncBeforeLeave() {
  flushSave();
  if (state.novelResult?.projectId && (state.dirtyShots || state.dirtyScript || state.dirtySourceText)) {
    try {
      await syncProjectToBackend(true, {});
    } catch (_e) {}
  }
}

async function refreshProjectList() {
  try {
    const resp = await apiFetch(`${API_BASE}/api/projects`, { headers: { Accept: 'application/json' } }, 15000);
    if (resp.ok) {
      state.projectList = await resp.json();
      saveDebounced();
      patchProjectSelectDOM();
    }
  } catch (_e) {}
}

function buildProjectOptionsHtml() {
  const pid = state.novelResult?.projectId || '';
  const draftOpt = !pid ? `<option value="" selected>未保存草稿：${esc(state.title || '新短剧')}</option>` : '';
  return (
    draftOpt +
    (state.projectList || [])
      .map((p) => {
        const epTotal = Number(p.episodeCount) || 1;
        const doneEps = Number(p.doneEpisodes) || 0;
        const tag = p.running ? '合成中' : doneEps > 0 ? (epTotal > 1 ? `${doneEps}/${epTotal}集已出片` : '已出片') : p.output ? '已出片' : `${Number(p.shotCount) || 0}镜`;
        return `<option value="${esc(p.projectId)}" ${p.projectId === pid ? 'selected' : ''}>${esc(p.title)} #${esc(p.shortId || p.projectId.slice(-4))}（${epTotal}集·${tag}）</option>`;
      })
      .join('')
  );
}

function patchProjectSelectDOM() {
  const html = buildProjectOptionsHtml();
  document.querySelectorAll('[data-role="project-select"]').forEach((sel) => {
    if (document.activeElement !== sel) sel.innerHTML = html;
  });
}

async function loadProjectById(pid) {
  if (!pid || pid === state.novelResult?.projectId) return;
  await syncBeforeLeave();
  abortActiveViewPolling();
  try {
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`, { headers: { Accept: 'application/json' } });
    const proj = await readJsonSafe(resp);
    applyProjectToState(proj);
    if (proj.activeJob && proj.activeJob.status === 'running') {
      state.autopilot = proj.activeJob;
    }
    if (proj.batchState && ['running', 'partial', 'failed'].includes(proj.batchState.status)) {
      batchAutopilot = proj.batchState;
      if (proj.batchState.status === 'running') pollBatchAutopilot(proj.projectId);
    } else {
      batchAutopilot = null;
    }
    projectDrawerOpen = false;
    toast(`📂 已切换至《${proj.title}》`);
    render();
    if (proj.activeJob && proj.activeJob.status === 'running') {
      pollJob(proj.activeJob.jobId, proj.projectId, proj.activeJob.episode || proj.activeEpisode || 1);
    }
  } catch (err) {
    toast('加载剧目失败：' + humanizeClientError(err), 'error');
  }
}

function applyProjectToState(proj) {
  const prevPid = state.currentProjectId || state.novelResult?.projectId || '';
  const sameProj = !!(proj.projectId && proj.projectId === prevPid);
  state.novelResult = proj;
  state.currentProjectId = proj.projectId || '';
  state.hasEditedDraft = false;
  selectedShotUids.clear();
  state.title = proj.title || state.title;
  state.genre = proj.genre || proj.storyBible?.genre || state.genre;
  state.style = proj.style || proj.storyBible?.style || state.style;
  state.negativePrompt = proj.negativePrompt || proj.storyBible?.negativePrompt || '';
  state.duration = proj.duration || state.duration;
  state.targetDuration = proj.targetDuration || proj.duration || state.targetDuration || 60;
  state.narratorVoice = proj.narratorVoice || state.narratorVoice || 'fable';
  if (proj.burnSubtitles !== undefined) state.burnSubtitles = !!proj.burnSubtitles;
  if (proj.bgmEnabled !== undefined) state.bgmEnabled = !!proj.bgmEnabled;
  if (proj.bgmStyle) state.bgmStyle = proj.bgmStyle;
  if (proj.bgmVolume !== undefined) state.bgmVolume = +proj.bgmVolume;
  if (proj.speechSpeed !== undefined) state.speechSpeed = +proj.speechSpeed;
  if (proj.subtitlePos) state.subtitlePos = proj.subtitlePos;
  if (proj.subtitleSpeakerMode) state.subtitleSpeakerMode = proj.subtitleSpeakerMode;
  if (proj.titleOverlay !== undefined) state.titleOverlay = !!proj.titleOverlay;
  if (proj.endingCard !== undefined) state.endingCard = !!proj.endingCard;
  if (proj.i2vMode) state.i2vMode = proj.i2vMode;
  if (proj.useRefImages !== undefined) state.useRefImages = !!proj.useRefImages;
  state.customBgmUrl = proj.customBgmUrl || '';
  state.customBgmName = proj.customBgmName || '';

  state.episodeCount = proj.episodeCount || (proj.episodes || []).length || 1;
  if (!sameProj) {
    state.batchEpisodeCount = Math.min(24, Math.max(1, state.episodeCount <= 4 ? state.episodeCount : 1));
  }
  state.activeEpisode = proj.activeEpisode || 1;
  state.logline = proj.storyBible?.logline || state.logline;
  const incomingChaps = Array.isArray(proj.storyBible?.chapters) ? proj.storyBible.chapters : [];
  if (incomingChaps.length) {
    if (!(sameProj && (state.novelChapters || []).length > incomingChaps.length)) {
      state.novelChapters = incomingChaps.map((c, idx) => ({
        index: Math.max(1, parseInt(c.index, 10) || idx + 1),
        id: String(c.id || `ch_${idx + 1}`),
        title: String(c.title || `第${idx + 1}章`),
        chars: Math.max(0, parseInt(c.chars, 10) || 0),
      }));
      state.chapterStart = Math.min(state.chapterStart || 1, state.novelChapters.length);
      state.chapterEnd = Math.min(state.chapterEnd || state.novelChapters.length, state.novelChapters.length);
    }
  } else if (!sameProj) {
    state.novelChapters = [];
  }

  if (proj.sourceText !== undefined && (proj.sourceText || !(state.novelText || '').trim())) {
    if (!(sameProj && (state.novelText || '').length > (proj.sourceText || '').length + 1000)) {
      state.novelText = proj.sourceText;
    }
  }
  // E08 优化：将百万字原稿与 active_project 对象树彻底剥离，消除 IndexedDB 二次结构化克隆开销！
  delete proj.sourceText;
  state.shots = (proj.shots || []).map((s, idx) => ({
    ...s,
    pauseAfter: s.pauseAfter ?? s.padAfter ?? 0,
    padAfter: s.pauseAfter ?? s.padAfter ?? 0,
    uid: s.uid || `legacy_${String(s.id || idx + 1).padStart(3, '0')}`,
  }));
  state.expandedShotIdx = 0;
  state.dirtyShots = false;
  state.dirtyScript = false;
  state.dirtySourceText = false;
  dirtySceneIds.clear();

  const epObj = (proj.episodes || []).find((e) => +e.episode === +(proj.activeEpisode || 1));
  const rInfo = epObj?.render || proj.render;
  state.autopilot = rInfo?.output
    ? {
        projectId: proj.projectId,
        episode: proj.activeEpisode || 1,
        status: rInfo.status || 'success',
        stage: 'done',
        stageLabel: '本集成片已就绪',
        percent: 100,
        done: 1,
        total: 1,
        output: rInfo.output,
        cleanOutput: rInfo.cleanOutput,
        cover: rInfo.cover,
        subtitleVtt: rInfo.subtitleVtt,
        subtitleSrt: rInfo.subtitleSrt,
        durationSec: rInfo.durationSec,
        finishedAt: rInfo.finishedAt || proj.updatedAt || Date.now(),
        stale: !!rInfo.stale,
        logs: [],
      }
    : null;
  save();
}

async function createNewBlankProject() {
  if (uiBusy.creatingProject) return;
  uiBusy.creatingProject = true;
  try {
    await syncBeforeLeave();
    abortActiveViewPolling();
    const resp = await apiFetch(`${API_BASE}/api/projects`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        title: '新创短剧项目',
        genre: '都市悬疑',
        style: '电影感·都市霓虹',
        duration: 60,
        episode_count: 1,
        logline: '围绕一场突发危机展开的高反转短剧故事。',
      }),
    });
    const proj = await readJsonSafe(resp);
    state.novelText = '';
    state.novelChapters = [];
    state.foldSourceForm = false;
    state.lastApiAlert = '';
    applyProjectToState(proj);
    projectDrawerOpen = false;
    await refreshProjectList();
    state.page = 'novel';
    save();
    toast('✨ 已新建空白剧目，原剧目已自动存档在剧目库中');
    render();
  } catch (err) {
    toast('新建项目失败：' + humanizeClientError(err), 'error');
  } finally {
    uiBusy.creatingProject = false;
  }
}

async function duplicateCurrentProject(targetPid = '') {
  const pid = targetPid || state.novelResult?.projectId;
  if (!pid) {
    toast('请先生成或保存当前剧目后再复制', 'warn');
    return;
  }
  await syncBeforeLeave();
  try {
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/duplicate`, { method: 'POST' });
    const cloned = await readJsonSafe(resp);
    applyProjectToState(cloned);
    projectDrawerOpen = false;
    await refreshProjectList();
    toast(`📋 已复制剧目《${cloned.title}》（角色定妆已完整继承）`);
    render();
  } catch (err) {
    toast('复制剧目失败：' + humanizeClientError(err), 'error');
  }
}

async function handleImportProjectFile(file) {
  if (!file) return;
  if (file.size > 900 * 1024 * 1024) {
    toast('工程文件体积超过 900MB 安全上限，无法导入', 'error');
    return;
  }
  try {
    toast('📥 正在流式校验并导入恢复工程包…', 'info', 3500);
    const fd = new FormData();
    fd.append('file', file);
    const resp = await apiFetch(`${API_BASE}/api/projects/import-file`, { method: 'POST', body: fd }, 180000);
    const imported = await readJsonSafe(resp);
    applyProjectToState(imported);
    projectDrawerOpen = false;
    await refreshProjectList();
    toast(`✅ 已成功导入恢复《${imported.title}》！`);
    render();
  } catch (err) {
    toast('导入工程失败：' + humanizeClientError(err), 'error', 4000);
  }
}

async function handleLocalNovelFile(file) {
  if (!file) return;
  if (file.size > 15 * 1024 * 1024) {
    toast('单次导入书稿文件请控制在 15MB 以内（可分卷导入）', 'error');
    return;
  }
  try {
    const buf = await file.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let decoded = '';
    if (bytes.length >= 2 && bytes[0] === 0xff && bytes[1] === 0xfe) {
      decoded = new TextDecoder('utf-16le').decode(buf);
    } else if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
      decoded = new TextDecoder('utf-16be').decode(buf);
    } else {
      try {
        decoded = new TextDecoder('utf-8', { fatal: true }).decode(buf);
      } catch (_utf8Err) {
        // 完美兼容国产网文常见的 GBK / GB18030 编码 .txt 书稿！
        decoded = new TextDecoder('gb18030').decode(buf);
      }
    }
    const cleanTxt = decoded.replace(/^\uFEFF/, '').trim();
    if (cleanTxt.length < 10) {
      toast('导入文件内容过短，请检查文本内容', 'warn');
      return;
    }
    const baseName = file.name.replace(/\.(txt|md|markdown)$/i, '').replace(/^[《【]+|[》】]+$/g, '').trim();
    if (baseName && (!state.novelResult?.projectId || state.title === '雨夜来电' || state.title === '新创短剧项目')) {
      state.title = baseName.slice(0, 60);
    }
    state.novelText = cleanTxt.slice(0, 2000000);
    state.dirtySourceText = true;
    state.hasEditedDraft = true;
    state.foldSourceForm = false;

    // 实时扫描全书章节目录，支持超 15 万字长篇自动圈定首批章节范围！
    try {
      const chResp = await apiFetch(
        `${API_BASE}/api/novels/chapters`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ text: state.novelText }),
        },
        20000
      );
      const chData = await readJsonSafe(chResp);
      state.novelChapters = chData.chapters || [];
      state.chapterStart = 1;
      let accChars = 0;
      let safeEnd = state.novelChapters.length || 1;
      for (let i = 0; i < state.novelChapters.length; i += 1) {
        accChars += state.novelChapters[i].chars || 0;
        if (accChars > 135000 && i >= 1) {
          safeEnd = i;
          break;
        }
      }
      state.chapterEnd = safeEnd;
    } catch (_e) {
      state.novelChapters = [];
    }

    saveDebounced(true);
    const chHint = state.novelChapters.length > 1 ? `，已识别 ${state.novelChapters.length} 章（可按章节范围分批连载改编）` : '';
    toast(`📖 已导入《${baseName || file.name}》共 ${state.novelText.length.toLocaleString()} 字${chHint}`);
    render();
  } catch (err) {
    toast('读取小说文件失败：' + humanizeClientError(err), 'error');
  }
}

async function deleteProjectById(targetPid = '') {
  const pid = targetPid || state.novelResult?.projectId;
  if (!pid) {
    const okDraft = await askConfirmModal({
      title: '清空当前草稿',
      message: '确定要清空当前未保存的草稿内容吗？',
      confirmText: '确认清空',
      danger: true,
    });
    if (!okDraft) return;
    abortActiveViewPolling();
    state = { ...makeDefaultState(), uiMode: state.uiMode, modelConfigs: state.modelConfigs, projectList: state.projectList };
    save();
    toast('已重置当前草稿');
    render();
    return;
  }
  const targetTitle = (state.projectList || []).find((p) => p.projectId === pid)?.title || state.title;
  const okDel = await askConfirmModal({
    title: '永久删除剧目',
    message: `确定要永久删除剧目《${targetTitle}》及其全部画面配音素材吗？此操作不可撤销。`,
    confirmText: '永久删除',
    danger: true,
  });
  if (!okDel) return;
  try {
    if (pid === state.novelResult?.projectId) abortActiveViewPolling();
    await readJsonSafe(await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`, { method: 'DELETE' }));
    await refreshProjectList();
    if (pid === state.novelResult?.projectId) {
      if (state.projectList.length > 0) {
        const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(state.projectList[0].projectId)}`);
        applyProjectToState(await readJsonSafe(resp));
      } else {
        state = { ...makeDefaultState(), uiMode: state.uiMode, modelConfigs: state.modelConfigs, projectList: [] };
        save();
      }
    }
    toast('🗑 剧目已删除');
    render();
  } catch (err) {
    toast('删除失败：' + humanizeClientError(err), 'error');
  }
}

async function deleteCurrentEpisode(epNum = null) {
  const pid = state.novelResult?.projectId;
  const episodes = state.novelResult?.episodes || [];
  const targetEp = +(epNum || state.activeEpisode || 1);
  if (!pid || episodes.length <= 1) {
    toast('至少需要保留 1 集，无法删除最后一集', 'warn');
    return;
  }
  const ok = await askConfirmModal({
    title: `删除第 ${targetEp} 集`,
    message: `确定要删除《${state.title}》第 ${targetEp} 集及其本集音画素材吗？其余剧集与全剧角色立绘将完整保留并自动重新顺延集号。`,
    confirmText: `删除第 ${targetEp} 集`,
    danger: true,
  });
  if (!ok) return;
  try {
    abortActiveViewPolling();
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/episodes/${targetEp}`, { method: 'DELETE' });
    const updated = await readJsonSafe(resp);
    applyProjectToState(updated);
    await refreshProjectList();
    toast(`🗑 已删除原第 ${targetEp} 集，当前共 ${updated.episodeCount || 1} 集`);
    render();
  } catch (err) {
    toast('删除剧集失败：' + humanizeClientError(err), 'error');
  }
}

async function ensureEditableBlankProject() {
  if (state.novelResult && typeof state.novelResult === 'object') return state.novelResult;
  const epNum = Math.max(1, parseInt(state.activeEpisode, 10) || 1);
  const defaultScId = `ep${epNum}_scene_001`;
  const isUneditedSeed = !state.hasEditedDraft && Array.isArray(state.shots) && state.shots.every((s) => String(s.uid || '').startsWith('seed_'));
  const cleanShots = (!isUneditedSeed && state.shots && state.shots.length ? state.shots : [{
    id: '001',
    uid: `u_${Date.now()}`,
    sceneId: defaultScId,
    duration: 4,
    scene: '主场景·中景',
    camera: '缓慢推近',
    transition: 'cut',
    speaker: '',
    lineType: 'dialogue',
    sfx: 'none',
    action: '人物登场做出关键反应',
    line: '',
    status: '待生成',
  }]).map((s, i) => ({ ...s, id: String(i + 1).padStart(3, '0'), sceneId: s.sceneId || defaultScId }));
  state.shots = cleanShots;
  const baseScene = {
    id: defaultScId,
    beat: '开场钩子',
    location: '主场景',
    duration: Math.max(4, totalPlannedSeconds() || 10),
    action: cleanShots[0]?.action || '人物登场做出关键反应',
    dialogue: cleanShots[0]?.line || '',
  };
  state.novelResult = {
    projectId: '',
    title: state.title || '未命名短剧',
    genre: state.genre || '都市悬疑',
    style: state.style || styleForGenre(state.genre),
    duration: totalPlannedSeconds() || 60,
    episodeCount: 1,
    activeEpisode: 1,
    assets: { characters: [], castingApproved: false, locationAnchors: {} },
    storyBible: { title: state.title || '未命名短剧', genre: state.genre || '都市悬疑', style: state.style || '', logline: state.logline || '', characters: [] },
    script: { title: `${state.title || '未命名短剧'}·第1集`, scenes: [baseScene], hook: '', endingCliffhanger: '' },
    episodes: [{ episode: 1, title: `${state.title || '未命名短剧'}·第1集`, duration: totalPlannedSeconds() || 60, scenes: [baseScene], shots: cleanShots, render: null }],
    shots: cleanShots,
  };
  state.hasEditedDraft = true;
  return state.novelResult;
}

async function ensureBackendProjectSynced() {
  let pid = state.novelResult?.projectId;
  if (!pid) {
    const preChars = Array.isArray(state.novelResult?.assets?.characters) ? JSON.parse(JSON.stringify(state.novelResult.assets.characters)) : null;
    const preShots = Array.isArray(state.shots) && state.shots.length ? JSON.parse(JSON.stringify(state.shots)) : null;
    if (!inflightCreatePromise) {
      inflightCreatePromise = (async () => {
        const resp = await apiFetch(`${API_BASE}/api/projects`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({
            title: state.title || '未命名短剧',
            genre: state.genre || '都市悬疑',
            style: state.style || styleForGenre(state.genre),
            duration: Math.min(300, Math.max(15, Math.round(+state.targetDuration || 60))),
            episode_count: state.episodeCount || 1,
            logline: state.logline || DEFAULT_LOGLINE,
          }),
        });
        const created = await readJsonSafe(resp);
        if (preChars !== null) {
          created.assets = created.assets || {};
          created.assets.characters = preChars;
          if (created.storyBible) created.storyBible.characters = preChars.map((c) => ({ id: c.characterId, name: c.name, role: c.role, appearance: c.appearance, voice: c.voice, seed: c.seed }));
        }
        if (preShots !== null) {
          state.shots = preShots;
          created.shots = preShots;
          if (created.episodes?.[0]) created.episodes[0].shots = preShots;
        }
        state.novelResult = created;
        state.currentProjectId = created.projectId || '';
        state.dirtyShots = true;
        return created.projectId;
      })().finally(() => {
        inflightCreatePromise = null;
      });
    }
    pid = await inflightCreatePromise;
  }
  if (state.dirtyShots || state.dirtyScript || state.dirtySourceText) {
    await syncProjectToBackend(true, {});
  }
  return state.novelResult?.projectId;
}

async function syncProjectToBackend(silent = false, extraPayload = {}) {
  try {
    let pid = state.novelResult?.projectId;
    if (!pid) {
      await ensureBackendProjectSynced();
      if (!silent) toast('💾 已创建项目并同步保存');
      await refreshProjectList();
      if (!silent) renderSafeIfIdle();
      return;
    }
    if (uiBusy.savingProject) {
      pendingResave = {
        silent: pendingResave ? pendingResave.silent && silent : silent,
        extraPayload: { ...(pendingResave?.extraPayload || {}), ...extraPayload },
      };
      return;
    }
    uiBusy.savingProject = true;
    if (!silent) renderSafeIfIdle();
    const verAtSend = editVersion;
    const remappedIdsAtSend = extraPayload.remap_scene_id ? new Set(String(extraPayload.remap_scene_id).split(',')) : null;

    // 若用户正在角色姓名框内直接按 Ctrl+S 保存而未失焦，先提交当前角色改名以触发全局联动！
    const activeCharNameIn = document.activeElement;
    if (activeCharNameIn?.matches?.('[data-char-idx][data-char-k="name"]')) {
      const cIdxFlush = +activeCharNameIn.dataset.charIdx;
      const charsFlush = state.novelResult?.assets?.characters;
      const trimmedFlush = activeCharNameIn.value.trim();
      if (charsFlush?.[cIdxFlush] && trimmedFlush) {
        charsFlush[cIdxFlush].name = trimmedFlush;
        if (state.novelResult?.storyBible?.characters?.[cIdxFlush]) {
          state.novelResult.storyBible.characters[cIdxFlush].name = trimmedFlush;
        }
      }
    }

    const chars = state.novelResult?.assets?.characters || [];
    const bible = state.novelResult?.storyBible || {};
    const script = state.novelResult?.script || {};
    const payload = {
      title: state.title,
      genre: state.genre,
      style: state.style,
      negativePrompt: state.negativePrompt,
      targetDuration: Math.min(600, Math.max(15, Math.round(+state.targetDuration || 60))),
      narratorVoice: state.narratorVoice || 'fable',
      burnSubtitles: !!state.burnSubtitles,
      bgmEnabled: !!state.bgmEnabled,
      bgmStyle: state.bgmStyle || 'auto',
      bgmVolume: +state.bgmVolume || 0.26,
      speechSpeed: +state.speechSpeed || 1.08,
      subtitlePos: state.subtitlePos || 'standard',
      subtitleSpeakerMode: state.subtitleSpeakerMode || 'group',
      titleOverlay: !!state.titleOverlay,
      endingCard: !!state.endingCard,
      sourceText: state.dirtySourceText || !silent ? (state.novelText || '').slice(0, 2000000) : undefined,
      episodeTitle: state.dirtyScript ? script.title || undefined : undefined,
      logline: state.dirtyScript ? state.logline : undefined,
      mainConflict: state.dirtyScript ? bible.mainConflict : undefined,
      hook: state.dirtyScript ? script.hook : undefined,
      endingCliffhanger: state.dirtyScript ? script.endingCliffhanger : undefined,
      target_episode: extraPayload.target_episode || +(state.activeEpisode || 1),
      characters: chars.length ? chars : undefined,
      scenes:
        (state.dirtyScript || extraPayload.remap_scene_id || extraPayload.prune_deleted_scenes || extraPayload.reorder_by_scenes) && Array.isArray(script.scenes)
          ? script.scenes
          : undefined,
      shots: extraPayload.remap_scene_id ? undefined : state.shots,
      i2vMode: state.i2vMode || 'auto',
      useRefImages: state.useRefImages !== false,
      ...extraPayload,
    };
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const updated = await readJsonSafe(resp);
    delete updated.sourceText;
    if (remappedIdsAtSend) {
      if (remappedIdsAtSend.has('all')) dirtySceneIds.clear();
      else remappedIdsAtSend.forEach((id) => dirtySceneIds.delete(id));
    }
    if (
      editVersion === verAtSend ||
      extraPayload.remap_scene_id ||
      extraPayload.reorder_by_scenes ||
      extraPayload.prune_deleted_scenes ||
      extraPayload.active_episode !== undefined
    ) {
      state.novelResult = updated;
      state.logline = updated.storyBible?.logline || state.logline;
      state.negativePrompt = updated.negativePrompt || state.negativePrompt;
      state.shots = (updated.shots || state.shots).map((s, idx) => ({
        ...s,
        pauseAfter: s.pauseAfter ?? s.padAfter ?? 0,
        padAfter: s.pauseAfter ?? s.padAfter ?? 0,
        uid: s.uid || `legacy_${String(s.id || idx + 1).padStart(3, '0')}`,
      }));
      state.duration = updated.duration || state.duration;
      if (updated.targetDuration) state.targetDuration = updated.targetDuration;
      if (updated.narratorVoice) state.narratorVoice = updated.narratorVoice;
      state.activeEpisode = updated.activeEpisode || state.activeEpisode;
      state.dirtyShots = false;
      state.dirtyScript = false;
      state.dirtySourceText = false;
    } else if (state.novelResult) {
      state.novelResult.updatedAt = updated.updatedAt;
      if (updated.assetsUpdatedAt) state.novelResult.assetsUpdatedAt = updated.assetsUpdatedAt;
    }
    if (state.autopilot && updated.render?.stale) {
      state.autopilot.stale = true;
    }
    patchAutopilotStaleBadgeDOM();
    save();
    await refreshProjectList();
    if (!silent) toast('💾 修改已同步保存');
  } catch (err) {
    if (!silent) toast('保存失败：' + humanizeClientError(err), 'error', 3600);
    throw err;
  } finally {
    uiBusy.savingProject = false;
    patchStoryboardToolbarDOM();
    if (!silent) renderSafeIfIdle();
    if (pendingResave) {
      const nextReq = pendingResave;
      pendingResave = null;
      syncProjectToBackend(nextReq.silent, nextReq.extraPayload).catch(() => {});
    }
  }
}

async function triggerExportDownload(relUrl, triggerBtn = null) {
  if (uiBusy.exportingUrl) return;
  const origHtml = triggerBtn ? triggerBtn.innerHTML : '';
  try {
    uiBusy.exportingUrl = relUrl;
    if (triggerBtn) {
      triggerBtn.disabled = true;
      triggerBtn.textContent = relUrl.includes('export-pack') ? '⏳ 正在流式打包工程 (.zip)…' : '⏳ 正在准备下载…';
    }
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    const finalUrl = `${API_BASE}/api/projects/${encodeURIComponent(pid)}${relUrl}`;
    if (relUrl.includes('export-pack')) {
      // 大体积工程包直接走浏览器原生流式落盘通道，避免 fetch().blob() 占用上百 MB 渲染进程内存！
      const aStream = document.createElement('a');
      aStream.href = finalUrl;
      aStream.download = `《${(state.title || '短剧').slice(0, 24)}》全剧后期与剪映工程包.zip`;
      aStream.style.display = 'none';
      document.body.append(aStream);
      aStream.click();
      setTimeout(() => aStream.remove(), 2500);
      toast(`📦 已启动流式下载：《${state.title || '短剧'}》后期与剪映工程包`);
      return;
    }
    const resp = await apiFetch(finalUrl, { method: 'GET' }, 180000);
    if (!resp.ok) {
      await readJsonSafe(resp);
      return;
    }
    const blob = await resp.blob();
    const cd = resp.headers.get('Content-Disposition') || '';
    let fname = 'mirror_export';
    const utf8M = cd.match(/filename\*=UTF-8''([^;]+)/i);
    const plainM = cd.match(/filename="([^"]+)"/i);
    if (utf8M && utf8M[1]) {
      try {
        fname = decodeURIComponent(utf8M[1]);
      } catch (_e) {
        fname = utf8M[1];
      }
    } else if (plainM && plainM[1]) {
      fname = plainM[1];
    }
    const objUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = objUrl;
    a.download = fname;
    a.style.display = 'none';
    document.body.append(a);
    a.click();
    setTimeout(() => {
      a.remove();
      try {
        URL.revokeObjectURL(objUrl);
      } catch (_e) {}
    }, 2500);
    toast(`✅ 已开始下载：${fname}`);
  } catch (err) {
    toast('导出失败：' + humanizeClientError(err), 'error');
  } finally {
    uiBusy.exportingUrl = '';
    if (triggerBtn && triggerBtn.isConnected) {
      triggerBtn.disabled = false;
      if (origHtml) triggerBtn.innerHTML = origHtml;
    }
  }
}

// ---------------------------------------------------------------- 核心业务动作（支持选章连载续写、非阻塞确认与批量队列）

function updateIdeas() {
  const btn = document.querySelector('[data-action=refresh-ideas]');
  if (btn) {
    btn.disabled = true;
    btn.textContent = '换一批中…';
  }
  apiFetch(API_BASE + '/api/trends', { headers: { Accept: 'application/json' } }, 10000)
    .then(readJsonSafe)
    .then((items) => {
      state.hotIdeas = items;
      state.ideaUpdatedAt = new Date().toLocaleString('zh-CN', { hour12: false });
      save();
      toast('🔄 已换一批热播短剧题材');
      render();
    })
    .catch(() => {
      const list = (state.hotIdeas || BUILTIN_IDEAS).slice();
      state.hotIdeas = list.slice(4).concat(list.slice(0, 4));
      save();
      render();
    });
}

function isBareUrlInput(raw) {
  const s = String(raw || '').trim();
  if (!s) return false;
  if (/^https?:\/\/\S+$/i.test(s)) return true;
  if (s.length < 280) {
    const lines = s.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    if (lines.length > 0 && lines.some((l) => /^https?:\/\/\S+$/i.test(l)) && lines.every((l) => /^https?:\/\/\S+$/i.test(l) || l.length <= 24)) {
      return true;
    }
  }
  return false;
}

async function submitNovel({ forceFastTemplate = false, asNewProject = false } = {}) {
  if (uiBusy.adapting && !forceFastTemplate) return;
  pendingAdaptChoice = null;
  if (forceFastTemplate && uiBusy.adaptAbort) {
    const prevTok = uiBusy.adaptToken;
    if (prevTok) {
      apiFetch(
        `${API_BASE}/api/novels/cancel`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ client_token: prevTok }),
        },
        5000
      ).catch(() => {});
    }
    try {
      uiBusy.adaptAbort.abort();
    } catch (_e) {}
  }

  let textVal = (state.novelText || '').trim();
  if (isBareUrlInput(textVal)) {
    toast('检测到您粘贴的是网页链接而非小说正文，请复制章节文字内容粘贴，或点击「导入本地小说 (.txt/.md)」', 'warn', 4800);
    document.querySelector('#novel-text')?.focus();
    return;
  }
  if (textVal.length < 10) {
    toast('请先填写至少 10 个字的故事点子，或点击「导入小说 / 自动扩写大纲」', 'warn');
    document.querySelector('#novel-text')?.focus();
    return;
  }

  const tc = (state.modelConfigs || {}).text || {};
  if (!forceFastTemplate) {
    const probeBody = {};
    const llmState = attachLLM(probeBody, tc);
    if (llmState === 'missing_key') {
      pendingAdaptChoice = { asNewProject };
      render();
      document.getElementById('adapt-key-choice-go')?.focus();
      return;
    }
  }

  // 支持最高 200 万字长篇小说全本传参并按选定章节区间精准切片（无分章单段长文仍保护在 15 万字内）
  let useChapRange = state.novelChapters && state.novelChapters.length > 1;
  let sendText = textVal;
  if (sendText.length > 2000000) {
    sendText = sendText.slice(0, 2000000);
    toast('书稿超过 200 万字单卷上限，本次已自动截取前 200 万字章节范围进行改编', 'warn', 4200);
  } else if (sendText.length > MAX_ADAPT_CHARS && !useChapRange) {
    sendText = sendText.slice(0, MAX_ADAPT_CHARS);
    toast('当前无分章大段文本超过 15 万字，已自动截取前 15 万字改编', 'warn', 4000);
  }

  const epochAtStart = viewEpoch;
  const clientToken = `adp_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  const targetSec = Math.min(300, Math.max(15, Math.round(+state.targetDuration || +state.duration || 60)));
  const payload = {
    title: (state.title || '').trim() || '未命名短剧',
    genre: (state.genre || '').trim() || '都市悬疑',
    duration: targetSec,
    style: (state.style || '').trim() || styleForGenre(state.genre),
    episode_count: Math.min(24, Math.max(1, Math.round(+state.batchEpisodeCount || 1))),
    chapter_start: useChapRange ? Math.max(1, parseInt(state.chapterStart, 10) || 1) : null,
    chapter_end: useChapRange ? Math.max(1, parseInt(state.chapterEnd, 10) || state.novelChapters.length) : null,
    append_episodes: !asNewProject && !!state.novelResult?.projectId && !!state.appendEpisodes,
    preserve_dialogue: !!state.preserveDialogue,
    fast_template: !!forceFastTemplate,
    project_id: asNewProject ? null : state.novelResult?.projectId || null,
    client_token: clientToken,
    text: sendText,
  };
  if (!forceFastTemplate) attachLLM(payload, tc);

  const ctrl = new AbortController();
  uiBusy.adaptAbort = ctrl;
  uiBusy.adaptToken = clientToken;
  uiBusy.adapting = true;
  uiBusy.adaptSec = 0;
  state.lastApiAlert = '';
  render();

  if (uiBusy.adaptTimer) clearInterval(uiBusy.adaptTimer);
  uiBusy.adaptTimer = setInterval(() => {
    uiBusy.adaptSec += 1;
    const el = document.querySelector('#adapt-timer-text');
    const escWrap = document.querySelector('#adapt-escape-wrap');
    if (el) {
      el.textContent = `已用时 ${uiBusy.adaptSec}s · 正在拆解全剧角色、分集卡点与景别镜头…`;
    }
    if (escWrap && uiBusy.adaptSec >= 6) {
      escWrap.style.display = 'flex';
    }
  }, 1000);

  try {
    const adaptTimeout = Math.max(90000, ((parseInt(state.modelTimeoutSec, 10) || 180) + 20) * 1000);
    const resp = await apiFetch(
      API_BASE + '/api/novels/adapt',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(payload),
        signal: ctrl.signal,
      },
      adaptTimeout
    );
    const data = await readJsonSafe(resp);
    if (epochAtStart !== viewEpoch) return;

    state.foldSourceForm = true;
    const wasAppending = !!payload.append_episodes;
    state.appendEpisodes = false;
    if (wasAppending) state.batchEpisodeCount = 1;
    applyProjectToState(data);
    await refreshProjectList();

    const nonBuiltinText = tc.url && !tc.url.includes(':9110');
    if (data.llmError && nonBuiltinText) {
      state.lastApiAlert = `大模型服务返回异常（已自动为您兜底生成初稿）：${data.llmError}`;
      toast('模型调用异常，已自动生成初稿，请检查模型设置', 'warn', 4200);
    } else if (data.llmError) {
      toast(`✨ 剧本已秒速就绪（${data.llmError}）`, 'info', 3800);
    } else {
      toast(`✨ 剧本就绪！共 ${data.episodeCount || 1} 集，当前第 ${data.activeEpisode || 1} 集已排好 ${(data.shots || []).length} 个镜头`, 'info', 3400);
    }
  } catch (err) {
    if (err.name === 'AbortError') return;
    toast('生成剧本失败：' + humanizeClientError(err), 'error', 3800);
  } finally {
    if (uiBusy.adaptAbort === ctrl) {
      uiBusy.adapting = false;
      uiBusy.adaptAbort = null;
      if (uiBusy.adaptTimer) clearInterval(uiBusy.adaptTimer);
      uiBusy.adaptTimer = null;
      renderSafeIfIdle();
    }
  }
}

async function adoptIdeaInstant(ideaIdx, autoGenerate = true) {
  await syncBeforeLeave();
  abortActiveViewPolling();
  const x = (state.hotIdeas || BUILTIN_IDEAS)[ideaIdx];
  if (!x) return;
  const nextGenre = x.trend.split(' / ')[0] || '都市悬疑';
  const nextStyle = styleForGenre(nextGenre);
  const outline = ideaBrief(x);

  state.novelResult = null;
  state.autopilot = null;
  state.novelChapters = [];
  state.appendEpisodes = false;
  state.lastApiAlert = '';
  state.dirtyShots = false;
  state.dirtyScript = false;
  state.dirtySourceText = false;
  state.title = x.title;
  state.genre = nextGenre;
  state.style = nextStyle;
  state.episodeCount = 1;
  state.batchEpisodeCount = 1;
  state.activeEpisode = 1;
  state.logline = x.highlight || x.note || outline.slice(0, 80);
  state.novelText = outline;
  state.shots = [];
  state.page = 'novel';
  save();

  if (autoGenerate) {
    await submitNovel({ forceFastTemplate: true, asNewProject: true });
  } else {
    state.foldSourceForm = false;
    toast(`已填入《${x.title}》三幕原稿，可补充细节后点击生成`);
    render();
  }
  window.scrollTo({ top: 0, behavior: 'instant' });
}

async function switchEpisode(epNum) {
  if (!state.novelResult?.projectId || +epNum === +state.activeEpisode) return;
  try {
    await syncBeforeLeave();
    abortActiveViewPolling();
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(state.novelResult.projectId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ active_episode: +epNum }),
    });
    const updated = await readJsonSafe(resp);
    applyProjectToState(updated);
    toast(`📺 已切换至第 ${epNum} 集`);
    render();
    const fullResp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(updated.projectId)}`);
    if (fullResp.ok) {
      const fullData = await fullResp.json();
      if (fullData.activeJob && fullData.activeJob.status === 'running') {
        state.autopilot = fullData.activeJob;
        renderSafeIfIdle();
        pollJob(fullData.activeJob.jobId, updated.projectId, +epNum);
      }
      if (fullData.batchState && ['running', 'partial', 'failed'].includes(fullData.batchState.status)) {
        batchAutopilot = fullData.batchState;
        if (fullData.batchState.status === 'running') pollBatchAutopilot(updated.projectId);
      }
    }
  } catch (err) {
    toast('切换集数失败：' + humanizeClientError(err), 'error');
  }
}

async function regenerateShotsWithConfirm() {
  if (uiBusy.generatingShots) return;
  const sourceText = (state.novelText || state.novelResult?.sourceText || state.logline || '').trim();
  if (sourceText.length < 10) {
    toast('请先在“剧本改编”填写至少 10 字的故事内容', 'warn');
    return;
  }
  if (state.novelResult?.projectId) {
    const okRegen = await askConfirmModal({
      title: '按原稿重新编排分镜',
      message: '将按当前原稿重新编排分镜（当前项目已生成的角色形象照会自动保留）。确定继续吗？',
      confirmText: '重新编排',
      danger: false,
    });
    if (!okRegen) return;
  }
  uiBusy.generatingShots = true;
  render();
  try {
    await submitNovel({ forceFastTemplate: false, asNewProject: false });
    state.page = pendingAdaptChoice ? 'novel' : 'storyboard';
  } finally {
    uiBusy.generatingShots = false;
    render();
    if (pendingAdaptChoice) {
      document.getElementById('adapt-key-choice-go')?.focus();
    }
  }
}

// ---------------------------------------------------------------- 自动出片（排练/前3镜AI试片/全量AI + MCN全集队列 + 10步弱网自愈轮询）

async function startAutopilot(mode = 'full') {
  // mode: 'fast' (极速分镜卡样片) | 'trial' (前3镜AI试片) | 'full' (全量AI成片)
  if (uiBusy.startingAutopilot || (state.autopilot?.status === 'running' && state.autopilot.projectId === state.novelResult?.projectId)) {
    return;
  }
  const checkCaps = mode === 'fast' ? ['tts'] : ['image', 'tts', ...(state.i2vMode === 'off' ? [] : ['video'])];
  if (!(await guardMissingMediaKeysOrProceed(checkCaps))) return;
  uiBusy.startingAutopilot = true;
  try {
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    const epNum = state.activeEpisode || 1;
    const forcePreviewCard = mode === 'fast';
    const aiLimit = mode === 'trial' ? 3 : 0;
    const curI2vMode = forcePreviewCard ? 'off' : state.i2vMode || 'auto';
    const resolvedVideoCfg =
      forcePreviewCard || curI2vMode === 'off'
        ? null
        : mediaCfg('video') ||
          (['hybrid', 'full'].includes(curI2vMode)
            ? { base_url: 'http://127.0.0.1:9110/v1', model: 'free-i2v', api_key: '', timeout: 180 }
            : null);
    const body = {
      image: forcePreviewCard ? null : mediaCfg('image'),
      tts: mediaCfg('tts'),
      video: resolvedVideoCfg,
      episode: epNum,
      require_casting: false,
      burn_subtitles: !!state.burnSubtitles,
      bgm_enabled: !!state.bgmEnabled,
      bgm_style: state.bgmStyle || 'auto',
      bgm_volume: +state.bgmVolume || 0.26,
      speech_speed: +state.speechSpeed || 1.08,
      narrator_voice: state.narratorVoice || 'fable',
      title_overlay: !!state.titleOverlay,
      ending_card: !!state.endingCard,
      ai_shot_limit: aiLimit,
      subtitle_pos: state.subtitlePos || 'standard',
      subtitle_speaker_mode: state.subtitleSpeakerMode || 'group',
      i2v_mode: curI2vMode,
      use_ref_images: state.useRefImages !== false,
    };
    state.autopilot = {
      projectId: pid,
      episode: epNum,
      status: 'running',
      stage: 'queued',
      stageLabel: mode === 'trial' ? '正在启动前 3 镜 AI 试片合成…' : '正在提交合成任务…',
      percent: 0,
      done: 0,
      total: (state.shots || []).length * 3 + 1,
      logs: [],
    };
    save();
    render();

    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/autopilot`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
    });
    const job = await readJsonSafe(resp);
    if (state.novelResult?.projectId !== pid || +(state.activeEpisode || 1) !== +epNum) return;
    state.autopilot = job;
    save();
    patchAutopilotDOM(job);
    if (job.status === 'running') pollJob(job.jobId, pid, epNum);
    else finishAutopilot(job, pid, epNum);
  } catch (err) {
    state.autopilot = { status: 'failed', stage: 'failed', stageLabel: '启动失败', error: humanizeClientError(err), logs: [] };
    save();
    toast('启动出片失败：' + humanizeClientError(err), 'error');
    renderSafeIfIdle();
  } finally {
    uiBusy.startingAutopilot = false;
  }
}

async function startBatchAutopilot(fastMode = false, episodesSubset = null) {
  const checkCaps = fastMode ? ['tts'] : ['image', 'tts', ...(state.i2vMode === 'off' ? [] : ['video'])];
  if (!(await guardMissingMediaKeysOrProceed(checkCaps))) return;
  const pid = await ensureBackendProjectSynced();
  if (!pid) return;
  try {
    const batchI2vMode = fastMode ? 'off' : state.i2vMode || 'auto';
    const batchVideoCfg =
      fastMode || batchI2vMode === 'off'
        ? null
        : mediaCfg('video') ||
          (['hybrid', 'full'].includes(batchI2vMode)
            ? { base_url: 'http://127.0.0.1:9110/v1', model: 'free-i2v', api_key: '', timeout: 180 }
            : null);
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/autopilot-batch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        image: fastMode ? null : mediaCfg('image'),
        tts: mediaCfg('tts'),
        video: batchVideoCfg,
        episodes: Array.isArray(episodesSubset) && episodesSubset.length ? episodesSubset : null,
        burn_subtitles: !!state.burnSubtitles,
        bgm_enabled: !!state.bgmEnabled,
        bgm_style: state.bgmStyle || 'auto',
        bgm_volume: +state.bgmVolume || 0.26,
        speech_speed: +state.speechSpeed || 1.08,
        narrator_voice: state.narratorVoice || 'fable',
        subtitle_pos: state.subtitlePos || 'standard',
        subtitle_speaker_mode: state.subtitleSpeakerMode || 'group',
        title_overlay: !!state.titleOverlay,
        ending_card: !!state.endingCard,
        i2v_mode: batchI2vMode,
        use_ref_images: state.useRefImages !== false,
      }),
    });
    batchAutopilot = await readJsonSafe(resp);
    toast(`🚀 已启动 ${(batchAutopilot.episodes || []).length} 集顺序排队合成！`);
    render();
    pollBatchAutopilot(pid);
  } catch (err) {
    toast('批量合成启动失败：' + humanizeClientError(err), 'error');
  }
}

function pollBatchAutopilot(expectedPid) {
  if (activeBatchTimer) clearTimeout(activeBatchTimer);
  const bEpoch = viewEpoch;
  let prevDoneCount = (batchAutopilot?.doneEpisodes || []).length;
  const step = async () => {
    if (bEpoch !== viewEpoch || state.novelResult?.projectId !== expectedPid) return;
    try {
      const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(expectedPid)}/autopilot-batch`, {}, 15000);
      const bSnap = await readJsonSafe(resp);
      batchAutopilot = bSnap;
      const curDoneCount = (bSnap.doneEpisodes || []).length;
      if (bSnap.currentJob && +bSnap.currentEpisode === +(state.activeEpisode || 1)) {
        state.autopilot = bSnap.currentJob;
        patchAutopilotDOM(bSnap.currentJob);
      }
      if (curDoneCount > prevDoneCount && bSnap.status === 'running') {
        prevDoneCount = curDoneCount;
        const prMid = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(expectedPid)}`);
        if (prMid.ok) {
          const midProj = await prMid.json();
          state.novelResult = midProj;
          const activeEpNum = +(state.activeEpisode || 1);
          if (+bSnap.currentEpisode !== activeEpNum && (bSnap.doneEpisodes || []).includes(activeEpNum)) {
            const doneEpObj = (midProj.episodes || []).find((e) => +e.episode === activeEpNum);
            if (doneEpObj?.render?.output) {
              state.autopilot = {
                projectId: expectedPid,
                episode: activeEpNum,
                status: 'success',
                stage: 'done',
                stageLabel: '本集成片已就绪',
                percent: 100,
                done: 1,
                total: 1,
                ...doneEpObj.render,
                logs: state.autopilot?.logs || [],
              };
            }
          }
          await refreshProjectList();
          renderSafeIfIdle();
        }
      }
      const badgeEl = document.getElementById('batch-queue-status');
      const failList = bSnap.failedEpisodes || [];
      if (badgeEl) {
        badgeEl.textContent =
          bSnap.status === 'running'
            ? `队列进行中：已完成 ${curDoneCount}/${(bSnap.episodes || []).length} 集 · 当前正在合成第 ${bSnap.currentEpisode} 集`
            : bSnap.status === 'success'
            ? `✅ 全剧 ${curDoneCount} 集已全部排队合成完毕！`
            : bSnap.status === 'partial'
            ? `⚠️ 部分完成：成功 ${curDoneCount} 集，失败 ${failList.length} 集（第 ${failList.join('、')} 集可一键重跑）`
            : bSnap.status === 'failed'
            ? `❌ 批量队列未成功（失败集：第 ${failList.join('、') || '?'} 集）`
            : '批量队列已停止';
      }
      if (bSnap.status === 'running') {
        activeBatchTimer = setTimeout(step, 2000);
      } else {
        const pr = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(expectedPid)}`);
        if (pr.ok) applyProjectToState(await pr.json());
        await refreshProjectList();
        if (bSnap.status === 'success') toast('🎉 全剧多集批量排队合成已全部完成！', 'info', 4500);
        else if (bSnap.status === 'partial') toast(`⚠️ 已完成 ${curDoneCount} 集，其中第 ${failList.join('、')} 集失败，可点击“仅重跑失败集”`, 'warn', 5000);
        else if (bSnap.status === 'failed') toast(`❌ 批量队列未成功（失败集：第 ${failList.join('、') || '?'} 集），请检查模型连接后点击“仅重跑失败集”`, 'error', 5500);
        renderSafeIfIdle();
      }
    } catch (_e) {
      activeBatchTimer = setTimeout(step, 3500);
    }
  };
  activeBatchTimer = setTimeout(step, 1500);
}

async function cancelBatchAutopilot() {
  const pid = state.novelResult?.projectId;
  if (!pid) return;
  try {
    await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/autopilot-batch/cancel`, { method: 'POST' });
    if (activeBatchTimer) clearTimeout(activeBatchTimer);
    if (batchAutopilot) batchAutopilot.status = 'cancelled';
    toast('⏹ 已停止全剧批量合成队列（已完成剧集与分镜素材均已保存）', 'warn');
    const pr = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`);
    if (pr.ok) applyProjectToState(await pr.json());
    renderSafeIfIdle();
  } catch (err) {
    toast('取消队列失败：' + humanizeClientError(err), 'error');
  }
}

async function cancelAutopilot() {
  const jid = state.autopilot?.jobId;
  const pid = state.novelResult?.projectId;
  if (!jid) return;
  try {
    const resp = await apiFetch(`${API_BASE}/api/jobs/${encodeURIComponent(jid)}/cancel`, { method: 'POST' });
    const snap = await readJsonSafe(resp);
    if (activePollTimer) {
      clearTimeout(activePollTimer);
      activePollTimer = null;
    }
    state.autopilot = snap;
    if (pid) {
      const pr = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`);
      if (pr.ok) {
        const latestProj = await pr.json();
        state.novelResult = latestProj;
        if (!state.dirtyShots) state.shots = latestProj.shots || state.shots;
      }
    }
    save();
    toast('⏹ 已停止合成，前序已生成的画面与配音已为您保留', 'warn');
    renderSafeIfIdle();
  } catch (err) {
    toast('停止任务失败：' + humanizeClientError(err), 'error');
  }
}

function patchAutopilotDOM(job) {
  if (!job || job.projectId !== state.novelResult?.projectId || (+job.episode || 1) !== +(state.activeEpisode || 1)) return;
  const pct = Math.round(job.percent || 0);
  document.querySelectorAll('[data-autopilot-bar]').forEach((el) => {
    el.style.width = `${pct}%`;
    el.parentElement?.setAttribute('aria-valuenow', String(pct));
  });
  const detailPart = job.detailLabel ? ` · ${job.detailLabel}` : '';
  const etaPart = job.etaSec && job.etaSec > 0 && job.status === 'running' ? ` · 预计剩余约 ${job.etaSec}s` : '';
  document.querySelectorAll('[data-autopilot-text]').forEach((el) => {
    el.textContent = `${job.stageLabel || job.stage || ''}${detailPart} · ${job.done || 0}/${job.total || 0}（${job.percent || 0}%）· 已用时 ${job.elapsed || 0}s${etaPart}`;
  });
  document.querySelectorAll('[data-autopilot-logs]').forEach((el) => {
    el.textContent = (job.logs || []).slice(-12).map(humanizeLog).join('\n');
    el.scrollTop = el.scrollHeight;
  });
  const stage = job.stage || '';
  const stepDone = {
    images: ['audio', 'clips', 'render', 'done'].includes(stage) || job.status === 'success',
    audio: ['clips', 'render', 'done'].includes(stage) || job.status === 'success',
    clips: ['render', 'done'].includes(stage) || job.status === 'success',
    render: job.status === 'success',
  };
  ['images', 'audio', 'clips', 'render'].forEach((k) => {
    const card = document.querySelector(`[data-pipe-step="${k}"]`);
    if (card) {
      card.classList.toggle('done', !!stepDone[k]);
      card.classList.toggle('current', stage === k && job.status === 'running');
    }
  });
}

function pollJob(jobId, expectedPid, expectedEp) {
  if (activePollTimer) clearTimeout(activePollTimer);
  const pollEpoch = viewEpoch;
  let misses = 0;

  const tick = () => {
    if (pollEpoch !== viewEpoch) return;
    apiFetch(`${API_BASE}/api/jobs/${encodeURIComponent(jobId)}`, { headers: { Accept: 'application/json' } }, 15000)
      .then(readJsonSafe)
      .then((job) => {
        if (pollEpoch !== viewEpoch) return;
        if (state.novelResult?.projectId !== expectedPid || +(state.activeEpisode || 1) !== +expectedEp) {
          return;
        }
        misses = 0;
        state.autopilot = job;
        saveDebounced();
        if (job.status === 'running') {
          patchAutopilotDOM(job);
          activePollTimer = setTimeout(tick, 1400);
        } else {
          finishAutopilot(job, expectedPid, expectedEp);
        }
      })
      .catch((err) => {
        if (pollEpoch !== viewEpoch) return;
        misses += 1;
        // 10 次指数退避重连（最长容忍约 45s 网络闪断），且绝不把后台仍在跑的任务伪造覆写为 failed！
        if (misses <= 10) {
          const delay = Math.min(8000, Math.round(1200 * Math.pow(1.45, misses)));
          document.querySelectorAll('[data-autopilot-text]').forEach((el) => {
            el.textContent = `网络短暂波动，正在自动重连同步进度（第 ${misses}/10 次）…后台合成仍在继续`;
          });
          activePollTimer = setTimeout(tick, delay);
          return;
        }
        toast('网络持续不可达，已暂停自动刷新；恢复连接后重新进入本页即可同步最新成片：' + humanizeClientError(err), 'warn', 5000);
      });
  };
  activePollTimer = setTimeout(tick, 1100);
}

function renderSafeIfIdle() {
  const active = document.activeElement;
  const isTyping = active && ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName);
  if (!isTyping) {
    render();
  }
}

async function finishAutopilot(job, expectedPid, expectedEp) {
  if (state.novelResult?.projectId !== expectedPid || +(state.activeEpisode || 1) !== +expectedEp) {
    await refreshProjectList();
    return;
  }
  if (job.status === 'success') {
    try {
      const pr = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(expectedPid)}`);
      if (pr.ok) {
        const proj = await pr.json();
        delete proj.sourceText;
        if (!state.dirtyShots) {
          state.novelResult = proj;
          state.shots = (proj.shots || state.shots).map((s, idx) => ({
            ...s,
            pauseAfter: s.pauseAfter ?? s.padAfter ?? 0,
            padAfter: s.pauseAfter ?? s.padAfter ?? 0,
            uid: s.uid || `legacy_${String(s.id || idx + 1).padStart(3, '0')}`,
          }));
        } else if (state.novelResult) {
          state.novelResult.render = proj.render;
          state.novelResult.episodes = proj.episodes;
          const srvByUid = Object.fromEntries((proj.shots || []).filter((x) => x.uid).map((x) => [x.uid, x]));
          state.shots = (state.shots || []).map((locS) => {
            const srvS = srvByUid[locS.uid];
            if (!srvS) return locS;
            return {
              ...locS,
              image: locS.image || srvS.image,
              imageSource: locS.imageSource || srvS.imageSource,
              audio: locS.audio || srvS.audio,
              clip: locS.clip || srvS.clip,
              cleanClip: locS.cleanClip || srvS.cleanClip,
              videoSource: srvS.videoSource || locS.videoSource,
              videoBackend: srvS.videoBackend || locS.videoBackend,
            };
          });
        }
      }
    } catch (_e) {}
    state.stage = 'render';
    save();
    await refreshProjectList();
    const fallbackNote = job.degraded?.audio_fallback ? '（离线原生多语声线兜底）' : '';
    toast(`🎬 第 ${expectedEp} 集成片与竖版封面合成完毕！实测时长 ${job.durationSec || '?'}s${fallbackNote}`, 'info', 3800);
  } else if (job.status === 'cancelled') {
    toast('⏹ 已停止成片合成', 'warn');
  } else {
    toast('出片未完成：' + (job.error || '未知原因'), 'error', 3800);
  }
  renderSafeIfIdle();
}

// ---------------------------------------------------------------- 角色逐张实时定妆、BGM 试听上传、单镜重绘与连通性测试

async function generateAllCastingSequential() {
  const chars = state.novelResult?.assets?.characters || [];
  if (uiBusy.casting || !chars.length) return;
  if (!(await guardMissingMediaKeysOrProceed(['image']))) return;
  const epochAtStart = viewEpoch;
  try {
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    await syncProjectToBackend(true);
    let okCount = 0;
    for (let i = 0; i < chars.length; i += 1) {
      if (epochAtStart !== viewEpoch || state.novelResult?.projectId !== pid) break;
      const c = (state.novelResult?.assets?.characters || [])[i] || chars[i];
      const cid = c.characterId || `char_00${i + 1}`;
      uiBusy.casting = `images:${cid}`;
      uiBusy.castingProgressText = `(${i + 1}/${chars.length}) ${c.name}`;
      renderSafeIfIdle();
      toast(`🎨 正在生成角色形象照 (${i + 1}/${chars.length})：${c.name}…`, 'info', 2800);
      const resp = await apiFetch(
        `${API_BASE}/api/projects/${encodeURIComponent(pid)}/casting/images`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ image: mediaCfg('image'), character_id: cid }),
        },
        240000
      );
      await readJsonSafe(resp);
      const pr = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`);
      if (pr.ok && state.novelResult?.projectId === pid) {
        state.novelResult = await pr.json();
        state.shots = state.novelResult.shots || state.shots;
        save();
        renderSafeIfIdle();
      }
      okCount += 1;
    }
    if (okCount > 0) toast(`✅ 全员 ${okCount} 名角色形象照已逐张生成完毕！`);
  } catch (err) {
    toast('生成角色形象中断：' + humanizeClientError(err), 'error', 3800);
  } finally {
    uiBusy.casting = '';
    uiBusy.castingProgressText = '';
    renderSafeIfIdle();
  }
}

async function castingAction(action, characterId = '', historyIdx = null) {
  if (uiBusy.casting) return;
  if (action === 'images' && !characterId && historyIdx === null) {
    return generateAllCastingSequential();
  }
  if ((action === 'images' && historyIdx === null) || action === 'views') {
    if (!(await guardMissingMediaKeysOrProceed(['image']))) return;
  }
  const epochAtStart = viewEpoch;
  try {
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    await syncProjectToBackend(true);

    uiBusy.casting = `${action}:${characterId || 'all'}`;
    render();
    if (action === 'images' && historyIdx === null) {
      toast('🎲 正在生成该角色形象照…', 'info', 3600);
    } else if (action === 'views') {
      toast('📐 正在同画布生成 1536×1024 等比全身三视图…', 'info', 3800);
    }

    const body = {};
    if (action === 'images' || action === 'views') body.image = mediaCfg('image');
    if (characterId) body.character_id = characterId;
    if (historyIdx !== null) body.use_history_index = historyIdx;

    const resp = await apiFetch(
      `${API_BASE}/api/projects/${encodeURIComponent(pid)}/casting/${action}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(body),
      },
      250000
    );
    const resData = await readJsonSafe(resp);
    if (epochAtStart !== viewEpoch || state.novelResult?.projectId !== pid) return;

    const pr = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}`);
    state.novelResult = await readJsonSafe(pr);
    state.shots = state.novelResult.shots || state.shots;
    save();

    if (action === 'images') {
      if (historyIdx !== null) toast('↩ 已切换至所选历史定妆图');
      else if (resData.errors?.length) toast('已生成角色卡（免费画图冷却中，稍后可点单角色重抽）', 'warn', 4000);
      else toast(resData.source === 'model' ? '✅ AI 角色立绘已生成！' : '已生成角色设定卡');
    } else if (action === 'views') {
      toast('✅ 正/侧/背等比全身三视图已生成完毕！');
    } else {
      toast('✅ 全员定妆形象已锁定！');
    }
  } catch (err) {
    toast(humanizeClientError(err), 'error', 3800);
  } finally {
    uiBusy.casting = '';
    renderSafeIfIdle();
  }
}

async function uploadCharacterPortrait(characterId, file) {
  if (!file) return;
  try {
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    const dataUrl = await new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result || ''));
      r.onerror = () => reject(new Error('读取图片失败'));
      r.readAsDataURL(file);
    });
    toast('📤 正在上传并裁剪适配 9:16 角色立绘…');
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/casting/upload`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ character_id: characterId, data_url: dataUrl }),
    });
    const res = await readJsonSafe(resp);
    if (res.project && state.novelResult?.projectId === pid) {
      delete res.project.sourceText;
      state.novelResult = res.project;
      state.shots = res.project.shots || state.shots;
      save();
      toast('✅ 本地参考角色立绘上传成功！');
      render();
    }
  } catch (err) {
    toast('上传定妆图失败：' + humanizeClientError(err), 'error');
  }
}

async function auditionBgmTrack() {
  if (playingPreviewKey === 'bgm_preview' && previewAudio && !previewAudio.paused) {
    stopPreviewAudio();
    return;
  }
  const audioEl = ensurePreviewAudioUnlocked();
  stopPreviewAudio();
  try {
    const url = state.customBgmUrl
      ? mediaUrl(state.customBgmUrl, state.novelResult?.assetsUpdatedAt || 1)
      : `${API_BASE}/api/bgm/preview?style=${encodeURIComponent(state.bgmStyle || 'auto')}&genre=${encodeURIComponent(state.genre || '都市悬疑')}`;
    audioEl.src = url;
    // 对齐 -18 LUFS 循环配乐在成片 -14 LUFS 母带中的真实听感比例
    audioEl.volume = Math.min(1, Math.max(0.10, (+state.bgmVolume || 0.26) * 1.45));
    playingPreviewKey = 'bgm_preview';
    syncPreviewButtonsDOM();
    await audioEl.play();
    toast('🎵 正在试听背景配乐（再次点击或按 Esc 停止）');
  } catch (err) {
    playingPreviewKey = '';
    syncPreviewButtonsDOM();
    toast('试听配乐失败：' + humanizeClientError(err), 'error');
  }
}

async function auditionSfxTrack(sfxKey, keyTag = 'sfx_preview') {
  const k = String(sfxKey || 'none').trim();
  if (!k || k === 'none') {
    toast('请先为该镜头选择一种卡点音效再试听', 'warn');
    return;
  }
  if (playingPreviewKey === keyTag && previewAudio && !previewAudio.paused) {
    stopPreviewAudio();
    return;
  }
  const audioEl = ensurePreviewAudioUnlocked();
  stopPreviewAudio();
  try {
    audioEl.src = `${API_BASE}/api/sfx/preview?sfx=${encodeURIComponent(k)}`;
    audioEl.volume = 0.92;
    playingPreviewKey = keyTag;
    syncPreviewButtonsDOM();
    await audioEl.play();
  } catch (err) {
    playingPreviewKey = '';
    syncPreviewButtonsDOM();
    toast('试听音效失败：' + humanizeClientError(err), 'error');
  }
}

async function uploadCustomBgmFile(file) {
  if (!file || uiBusy.uploadingBgm) return;
  uiBusy.uploadingBgm = true;
  renderSafeIfIdle();
  try {
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    const fd = new FormData();
    fd.append('file', file);
    toast('📤 正在上传并标准化配乐响度…');
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/bgm/upload`, { method: 'POST', body: fd }, 60000);
    const data = await readJsonSafe(resp);
    state.customBgmUrl = data.customBgmUrl || '';
    state.customBgmName = data.customBgmName || file.name;
    state.bgmEnabled = true;
    if (data.project) state.novelResult = data.project;
    if (state.autopilot) state.autopilot.stale = true;
    save();
    toast(`✅ 已启用自定义配乐「${state.customBgmName}」，重新合成成片即可生效`);
    render();
  } catch (err) {
    toast('上传配乐失败：' + humanizeClientError(err), 'error');
  } finally {
    uiBusy.uploadingBgm = false;
    renderSafeIfIdle();
  }
}

async function clearCustomBgmFile() {
  const pid = state.novelResult?.projectId;
  if (!pid) {
    state.customBgmUrl = '';
    state.customBgmName = '';
    save();
    render();
    return;
  }
  try {
    const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(pid)}/bgm`, { method: 'DELETE' });
    const data = await readJsonSafe(resp);
    state.customBgmUrl = '';
    state.customBgmName = '';
    if (data.project) state.novelResult = data.project;
    if (state.autopilot) state.autopilot.stale = true;
    save();
    toast('已切回内置无版权循环配乐');
    render();
  } catch (err) {
    toast('移除配乐失败：' + humanizeClientError(err), 'error');
  }
}

function sampleAuditionTextForChar(c) {
  // 优先取该角色在本集真实台词，其次按角色姓名语种自动生成母语试听样句（杜绝英/日/韩/泰角色强读中文！）
  const realShot = (state.shots || []).find((s) => s.speaker === c.name && (s.line || '').trim());
  if (realShot?.line) return realShot.line;
  const nm = String(c.name || '').trim();
  const vc = String(c.voice || '').toLowerCase();
  if (/[\u0e00-\u0e7f]/.test(nm) || vc.startsWith('th-')) return `${nm}: เกมนี้เพิ่งเริ่มต้น ความจริงทุกอย่างกำลังจะถูกเปิดเผย`;
  if (/[\uac00-\ud7af]/.test(nm) || vc.startsWith('ko-')) return `${nm}: 이 판의 진짜 주인이 누구인지 지금부터 똑똑히 보여드리죠.`;
  if (/[\u3040-\u30ff]/.test(nm) || vc.startsWith('ja-')) return `${nm}：この勝負、最初から私のシナリオ通りよ。`;
  if (/^[A-Za-z][A-Za-z .'-]*$/.test(nm) || vc.startsWith('en-')) return `${nm}: The contract ends tonight, and every secret comes to light.`;
  return `${nm}：这一场好戏，现在正式开拍。`;
}

async function playTTSPreview(text, voice, keyTag, explicitSpeaker = '', explicitLineType = '', lockVoice = false, speedOverride = null) {
  if (playingPreviewKey === keyTag && previewAudio && !previewAudio.paused) {
    stopPreviewAudio();
    return;
  }
  const tts = mediaCfg('tts');
  if (!tts) {
    toast('请先在“模型设置”配置语音合成服务', 'warn');
    return;
  }
  const sample = (text || '').trim() || '这一局我筹谋了整整三年，今日该摊开了。';
  if (uiBusy.auditioning) return;
  const audioEl = ensurePreviewAudioUnlocked();
  stopPreviewAudio();
  uiBusy.auditioning = keyTag;
  syncPreviewButtonsDOM();
  audioEl.volume = 1.0;
  const myReqSeq = ++previewReqSeq;
  uiBusy.auditioning = keyTag;
  syncPreviewButtonsDOM();
  try {
    audioEl.load();
  } catch (_e) {}

  try {
    const resp = await apiFetch(`${API_BASE}/api/tts/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tts,
        text: sample,
        voice: voice || 'alloy',
        speed: +(speedOverride || state.speechSpeed) || 1.08,
        project_id: state.novelResult?.projectId || null,
        speaker: explicitSpeaker || '',
        line_type: explicitLineType || '',
        lock_voice: !!lockVoice,
        narrator_voice: state.narratorVoice || 'fable',
      }),
    });
    if (myReqSeq !== previewReqSeq) return;
    if (!resp.ok) {
      const errData = await readJsonSafe(resp);
      throw new Error(errData.detail || '试听失败');
    }
    const blob = await resp.blob();
    if (myReqSeq !== previewReqSeq) return;
    uiBusy.auditioning = '';
    previewAudioObjUrl = URL.createObjectURL(blob);
    audioEl.src = previewAudioObjUrl;
    playingPreviewKey = keyTag;
    syncPreviewButtonsDOM();
    await audioEl.play();
    toast(`🔊 正在试听配音（${VOICE_MAP_LABEL[voice] || voice} · 再次点击或按 Esc 停播）`);
  } catch (err) {
    if (myReqSeq !== previewReqSeq) return;
    playingPreviewKey = '';
    toast('试听失败：' + humanizeClientError(err), 'error');
  } finally {
    if (myReqSeq === previewReqSeq) {
      uiBusy.auditioning = '';
      syncPreviewButtonsDOM();
    }
  }
}

async function redrawSingleShot(shotId) {
  if (uiBusy.redrawingShot) return;
  if (!(await guardMissingMediaKeysOrProceed(['image', 'tts']))) return;
  const epochAtStart = viewEpoch;
  try {
    const pid = await ensureBackendProjectSynced();
    if (!pid) return;
    const epNum = state.activeEpisode || 1;
    const target = (state.shots || []).find((s) => s.id === shotId);
    const targetUid = target?.uid || '';
    const curI2vMode = state.i2vMode || 'auto';
    const resolvedVideoCfg =
      curI2vMode === 'off'
        ? null
        : mediaCfg('video') ||
          (['hybrid', 'full'].includes(curI2vMode)
            ? { base_url: 'http://127.0.0.1:9110/v1', model: 'free-i2v', api_key: '', timeout: 180 }
            : null);
    uiBusy.redrawingShot = shotId;
    renderSafeIfIdle();
    toast(`🎲 正在重绘第 ${shotId} 镜画面并自动同步配音、花字与动态运镜…`, 'info', 3600);

    const resp = await apiFetch(
      `${API_BASE}/api/projects/${encodeURIComponent(pid)}/shots/${encodeURIComponent(shotId)}/redraw`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          image: mediaCfg('image'),
          tts: mediaCfg('tts'),
          video: resolvedVideoCfg,
          i2v_mode: curI2vMode,
          episode: epNum,
          prompt: target?.customPrompt ? target.imagePrompt : null,
          burn_subtitles: !!state.burnSubtitles,
          speech_speed: +state.speechSpeed || 1.08,
          narrator_voice: state.narratorVoice || 'fable',
          subtitle_pos: state.subtitlePos || 'standard',
          subtitle_speaker_mode: state.subtitleSpeakerMode || 'group',
          title_overlay: !!state.titleOverlay,
          ending_card: !!state.endingCard,
        }),
      },
      240000
    );
    const res = await readJsonSafe(resp);
    if (epochAtStart !== viewEpoch || state.novelResult?.projectId !== pid || +(state.activeEpisode || 1) !== +epNum) return;

    const bustTs = res.updatedAt || Date.now();
    state.shots = (state.shots || []).map((s) =>
      (targetUid && s.uid === targetUid) || (!targetUid && s.id === shotId)
        ? { ...s, ...res.shot, id: s.id, _bust: bustTs }
        : s
    );
    if (state.novelResult) {
      state.novelResult.shots = state.shots;
      state.novelResult.updatedAt = bustTs;
    }
    if (state.autopilot) state.autopilot.stale = true;
    save();
    toast(`✅ 第 ${shotId} 镜已更新！点击“合成视频”即可秒级重拼整集成片`);
  } catch (err) {
    toast('单镜重绘失败：' + humanizeClientError(err), 'error', 3600);
  } finally {
    uiBusy.redrawingShot = '';
    renderSafeIfIdle();
  }
}

async function testModelCard(cap) {
  if (uiBusy.testingModel) return;
  const cfg = (state.modelConfigs || {})[cap] || {};
  const url = (cfg.url || '').trim();
  const model = (cfg.model || '').trim();
  const apiKey = (sessionKeys[cap] || '').trim();
  if (!url || !model) {
    toast('请先填写接口 URL 和模型名称再测试连接', 'warn');
    return;
  }
  uiBusy.testingModel = cap;
  const btn = document.querySelector(`[data-action="test-model"][data-cap="${cap}"]`);
  if (btn) {
    btn.disabled = true;
    btn.textContent = '探测中…';
  }
  const sampleVoice =
    cap === 'tts'
      ? (state.novelResult?.assets?.characters?.[0]?.voice || state.narratorVoice || 'alloy')
      : '';
  try {
    const probeTimeoutSec = Math.max(15, Math.min(300, parseInt(state.modelTimeoutSec, 10) || 60));
    const resp = await apiFetch(
      `${API_BASE}/api/models/test`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          capability: cap,
          base_url: url,
          model,
          api_key: apiKey,
          voice: sampleVoice,
          timeout: probeTimeoutSec,
        }),
      },
      (probeTimeoutSec + 10) * 1000
    );
    const data = await readJsonSafe(resp);
    modelTestStatus[cap] = { ok: true, text: `✓ ${data.latencyMs}ms 连通正常` };
    toast(`✅ ${data.detail}（${data.latencyMs}ms）`, 'info', 3400);
  } catch (err) {
    const cleanMsg = humanizeClientError(err);
    modelTestStatus[cap] = { ok: false, text: `✕ ${cleanMsg.slice(0, 42)}` };
    toast(`❌ ${cleanMsg}`, 'error', 4200);
  } finally {
    uiBusy.testingModel = '';
    renderSafeIfIdle();
  }
}

// ---------------------------------------------------------------- 页面局部辅助与模板渲染

function head(kicker, title, desc, button = '', action = '', disabled = false, compactMobile = false) {
  return `<header class="top ${compactMobile ? 'compact-mobile-top' : ''}">
    <div>
      <div class="eyebrow">${esc(kicker)}</div>
      <h2 class="title">${esc(title)}</h2>
      <div class="muted">${esc(desc)}</div>
    </div>
    ${button ? `<button type="button" class="primary" data-action="${esc(action)}" ${disabled ? 'disabled' : ''}>${esc(button)}</button>` : ''}
  </header>`;
}

function episodeTabsHtml() {
  const episodes = state.novelResult?.episodes || [];
  if (episodes.length <= 1) return '';
  const activeEpSafe = Math.max(1, parseInt(state.activeEpisode, 10) || 1);
  return `<div class="ep-tabs scroll-fade-x" role="tablist" aria-label="剧集切换">
    ${episodes
      .map((ep) => {
        const epNumSafe = Math.max(1, Math.min(99, parseInt(ep.episode, 10) || 1));
        const hasEpVideo = !!ep.render?.output;
        const isCurrent = epNumSafe === activeEpSafe;
        const epShotsLen = Array.isArray(ep.shots) ? ep.shots.length : 0;
        return `<button type="button" role="tab" aria-selected="${isCurrent}" class="ep-tab ${isCurrent ? 'active' : ''}" data-action="switch-ep" data-ep="${epNumSafe}">
          第 ${epNumSafe} 集（${epShotsLen}镜${hasEpVideo ? ' · ✓已成片' : ''}）
        </button>`;
      })
      .join('')}
    <button type="button" class="ghost small-btn" style="margin-left:auto;flex-shrink:0" data-action="del-current-ep" title="删除当前集并顺延集号">🗑 删第${activeEpSafe}集</button>
  </div>`;
}

function downloadButtonsHtml() {
  const pid = state.novelResult?.projectId;
  if (!pid) return '';
  const { job, render: rec } = currentEpisodeRender();
  const hasVideo = !!(job?.output || rec?.output);
  const cleanTitle = (state.title || '短剧').replace(/^[《]+|[》]+$/g, '');
  const ep = Math.max(1, parseInt(state.activeEpisode, 10) || 1);
  const isPro = state.uiMode === 'pro';

  return `<div class="btn-row" style="margin-top:0.625rem">
    ${hasVideo ? `<button type="button" class="primary" data-action="dl-export" data-url="/download/video?episode=${ep}">${ico('⬇')} 下载《${esc(cleanTitle)}》第${ep}集竖屏视频 (.mp4)</button>` : ''}
    ${hasVideo ? `<button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/video?episode=${ep}&clean=true">${ico('🎞')} 下载无字幕纯净片 (.mp4)</button>` : ''}
    <button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/cover?episode=${ep}">${ico('🖼')} 下载竖版封面海报 (.png)</button>
    ${hasVideo ? `<button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/srt?episode=${ep}">${ico('📝')} 下载短句字幕 (.srt)</button>` : ''}
    ${hasVideo ? `<button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/srt?episode=${ep}&clean=true">${ico('🌐')} 下载纯净译配字幕 (.srt)</button>` : ''}
    <button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/script?fmt=promo">${ico('📈')} 下载投流标题文案 (.txt)</button>
    <button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/script?fmt=md">${ico('📄')} 导出全剧剧本 (.md)</button>
    <button type="button" class="ghost small-btn" data-action="dl-export" data-url="/download/script?fmt=csv">${ico('📊')} 导出全剧分镜表 (.csv)</button>
    <button type="button" class="ghost small-btn" data-action="dl-export" data-url="/export-pack">${ico('📦')} 下载全剧工程与剪映草稿包 (.zip)</button>
  </div>`;
}

function trimPromoCopyPhrase(str, maxLen) {
  const s = String(str || '').replace(/\s+/g, ' ').trim();
  if (s.length <= maxLen) return s.replace(/[，,、；;：:—]+$/, '');
  let cut = s.slice(0, maxLen);
  if (/[A-Za-z]{2}$/.test(cut) && /[A-Za-z]/.test(s[maxLen] || '')) {
    const sp = cut.lastIndexOf(' ');
    if (sp >= Math.floor(maxLen / 2)) cut = cut.slice(0, sp);
  }
  return cut.replace(/[，,、；;：:—…\s]+$/, '') + '…';
}

function buildPromoCopyText() {
  const cleanTitle = (state.title || '未命名短剧').replace(/^[《]+|[》]+$/g, '').trim();
  const hashTitle = cleanTitle.replace(/[\s\[\]【】《》()（）·/\\:：,，.。!！?？"'“”‘’\-]+/g, '').slice(0, 18) || '高能短剧';
  const genreTag = (String(state.genre || '热门短剧').split(/[·/\s]+/)[0] || '爽剧').replace(/[^\u4e00-\u9fa5A-Za-z0-9]/g, '');
  const ep = Math.max(1, parseInt(state.activeEpisode, 10) || 1);
  const hook = (state.novelResult?.script?.hook || state.logline || '开局高能反转，结局意想不到！').trim();
  const cliff = (state.novelResult?.script?.endingCliffhanger || '下一集真相浮出水面！').trim();
  return `《${cleanTitle}》第${ep}集｜${trimPromoCopyPhrase(hook, 42)} ${trimPromoCopyPhrase(cliff, 26)} #${hashTitle} #${genreTag || '热门短剧'} #短剧推荐 #好剧追不停 #AI短剧`;
}

function douyinPromoPanelHtml() {
  const promoText = buildPromoCopyText();
  return `<div class="promo-copy-box" style="margin-top:0.75rem">
    <div class="section-head" style="margin-bottom:0.375rem">
      <strong style="font-size:0.85rem">${ico('🔥')} 抖音 / 快手 / 红果投流推荐文案</strong>
      <button type="button" class="ghost small-btn" data-action="copy-promo-text">${ico('📋')} 一键复制标题与话题</button>
    </div>
    <div class="muted" id="promo-copy-preview" style="font-size:0.8rem;user-select:all">${esc(promoText)}</div>
  </div>`;
}

function episodeBatchMatrixHtml() {
  const episodes = state.novelResult?.episodes || [];
  if (episodes.length <= 1) return '';
  const doneCount = episodes.filter((e) => !!e.render?.output).length;
  const batchRunning = batchAutopilot && batchAutopilot.projectId === state.novelResult?.projectId && batchAutopilot.status === 'running';

  return `<section class="section card">
    <div class="section-head">
      <div>
        <h3>${ico('🗂')} 连载剧集批量矩阵（已成片 ${doneCount}/${episodes.length} 集）</h3>
        <span class="muted" id="batch-queue-status">${
          batchRunning
            ? `队列进行中：已完成 ${(batchAutopilot.doneEpisodes || []).length}/${(batchAutopilot.episodes || []).length} 集 · 当前第 ${batchAutopilot.currentEpisode || 1} 集`
            : batchAutopilot && batchAutopilot.projectId === state.novelResult?.projectId && batchAutopilot.status === 'partial'
            ? `⚠️ 部分完成：成功 ${(batchAutopilot.doneEpisodes || []).length} 集，失败 ${(batchAutopilot.failedEpisodes || []).length} 集（第 ${(batchAutopilot.failedEpisodes || []).join('、')} 集可一键重跑）`
            : batchAutopilot && batchAutopilot.projectId === state.novelResult?.projectId && batchAutopilot.status === 'failed'
            ? `❌ 批量队列未成功（失败集：第 ${(batchAutopilot.failedEpisodes || []).join('、') || '?'} 集，可点击右侧重跑）`
            : '支持一键顺序排队合成全剧成片，单集失败不中断后续剧集'
        }</span>
      </div>
      <div class="btn-row">
        ${batchAutopilot && batchAutopilot.projectId === state.novelResult?.projectId && (batchAutopilot.failedEpisodes || []).length > 0 && !batchRunning
          ? `<button type="button" class="primary small-btn" data-action="batch-retry-failed">${ico('🔄')} 仅重跑失败集 (${batchAutopilot.failedEpisodes.length}集)</button>`
          : ''}
        <button type="button" class="soft-primary small-btn" data-action="batch-autopilot-fast" ${batchRunning ? 'disabled' : ''}>${ico('⚡')} 全剧极速排练样片</button>
        <button type="button" class="primary small-btn" data-action="batch-autopilot" ${batchRunning ? 'disabled' : ''}>${ico('🚀')} 一键排队合成全剧 AI 成片</button>
        ${batchRunning ? `<button type="button" class="danger-btn small-btn" data-action="cancel-batch">${ico('⏹')} 停止批量队列</button>` : ''}
      </div>
    </div>
    <div class="ep-matrix-grid">
      ${episodes
        .map((ep) => {
          const epN = Math.max(1, parseInt(ep.episode, 10) || 1);
          const hasOut = !!ep.render?.output;
          const isCur = epN === +(state.activeEpisode || 1);
          const dur = ep.render?.durationSec || ep.duration || 60;
          return `<button type="button" class="ep-matrix-cell ${isCur ? 'active' : ''} ${hasOut ? 'done' : ''}" data-action="switch-ep" data-ep="${epN}" aria-label="切换至第 ${epN} 集（${hasOut ? '已合成' : '待合成'}）">
            <div style="display:flex;justify-content:space-between;gap:0.35rem;width:100%">
              <strong>第 ${epN} 集</strong>
              <span class="badge ${hasOut ? 'ok' : ''}">${hasOut ? '✓ 已出片' : '○ 待合成'}</span>
            </div>
            <div class="muted" style="font-size:0.75rem">${(ep.shots || []).length} 镜 · ${esc(dur)}s</div>
          </button>`;
        })
        .join('')}
    </div>
  </section>`;
}

function renderPaceHintInner(shot, idx) {
  const pace = estimateSpokenSec(shot.line, shot.speed);
  const overPace = pace.sec > (+shot.duration || 4) + 0.35;
  const fitSec = Math.max(1.0, Math.round(pace.sec * 2) / 2);
  const sidLabel = shot.id || String(idx + 1).padStart(3, '0');
  return {
    overPace,
    html: `
      <span>${pace.chars ? `台词 ${pace.label || pace.chars + ' 字'} · 预计 ${pace.sec}s` : '纯环境/动作镜头'} ${overPace ? '⚠️ 语速偏紧' : ''}</span>
      <span class="btn-row" style="gap:0.375rem">
        ${overPace ? `<button type="button" class="ghost small-btn" data-action="fit-shot-dur" data-idx="${idx}" data-sec="${fitSec}" aria-label="将镜头 #${esc(sidLabel)} 时长设为 ${fitSec} 秒">${ico('⚡')} 设为 ${fitSec}s</button>` : ''}
        ${pace.chars ? `<button type="button" class="ghost small-btn" data-action="audition-shot" data-idx="${idx}" data-preview-key="shot_${idx}" data-preview-label="🔊 试听" aria-label="试听镜头 #${esc(sidLabel)} 配音">${playingPreviewKey === `shot_${idx}` ? '⏹ 停止' : uiBusy.auditioning === `shot_${idx}` ? '⏳ 合成中…' : '🔊 试听'}</button>` : ''}
      </span>
    `,
  };
}

function patchStoryboardToolbarDOM() {
  const planned = totalPlannedSeconds();
  const target = +state.targetDuration || 60;
  const diff = Math.round((planned - target) * 10) / 10;
  const totalEl = document.querySelector('#sb-total-stat');
  const syncEl = document.querySelector('#sb-sync-badge');
  const diffEl = document.querySelector('#sb-diff-badge');
  if (totalEl) totalEl.textContent = `共 ${(state.shots || []).length} 镜 · 累计 ${planned}s`;
  if (diffEl) {
    diffEl.className = `badge ${Math.abs(diff) > 12 ? 'warn' : 'ok'}`;
    diffEl.textContent = `目标 ${target}s（${diff === 0 ? '✓ 刚好对齐' : diff > 0 ? `⚠️ 超 ${diff}s` : `● 少 ${Math.abs(diff)}s`}）`;
  }
  if (syncEl) {
    syncEl.className = `badge ${state.dirtyShots ? 'warn' : 'ok'}`;
    syncEl.textContent = state.dirtyShots ? '● 正在自动同步…' : '✓ 已自动同步';
  }
}

function patchAutopilotStaleBadgeDOM() {
  const badge = document.getElementById('autopilot-stale-badge');
  if (!badge) return;
  const { job, render: rec } = currentEpisodeRender();
  const running = !!(job && job.status === 'running');
  const videoOut = job?.output || rec?.output;
  const isStale = !running && !!(job?.stale || rec?.stale || state.dirtyShots);
  badge.style.display = isStale && videoOut ? 'inline-flex' : 'none';
}

function safeZoneOverlayHtml(visible = true) {
  return `<div class="safe-zone-overlay" aria-hidden="true" style="display:${visible ? 'block' : 'none'}">
    <div class="safe-zone-top"><span class="safe-zone-pill">顶部状态/搜索禁区 (10% · Y=192px)</span></div>
    <div class="safe-zone-right"><span class="safe-zone-pill">右侧互动禁区 (15%)</span></div>
    <div class="safe-zone-bottom"><span class="safe-zone-pill">底部文案/选集栏禁区 — 字幕已锁定安全区</span></div>
  </div>`;
}

function autopilotLivePanelHtml() {
  const { job, render: rec } = currentEpisodeRender();
  const running = job && job.status === 'running';
  const videoOut = job?.output || rec?.output;
  const coverOut = job?.cover || rec?.cover;
  const vttOut = job?.subtitleVtt || rec?.subtitleVtt;
  const actualDur = job?.durationSec || rec?.durationSec;
  const pid = state.novelResult?.projectId || '';
  const epSafe = Math.max(1, parseInt(state.activeEpisode, 10) || 1);
  const videoBust = job?.finishedAt || rec?.finishedAt || state.novelResult?.updatedAt || 1;
  const posterUrl = coverOut
    ? mediaUrl(coverOut, videoBust)
    : pid
    ? `${API_BASE}/api/projects/${encodeURIComponent(pid)}/download/cover?episode=${epSafe}&v=${encodeURIComponent(videoBust)}`
    : '';
  const isStale = !running && !!(job?.stale || rec?.stale || state.dirtyShots);
  const isPro = state.uiMode === 'pro';
  const detailPart = job?.detailLabel ? ` · ${job.detailLabel}` : '';
  const etaPart = job?.etaSec && job.etaSec > 0 && running ? ` · 预计剩余约 ${job.etaSec}s` : '';

  return `<section class="section card">
    <div class="section-head">
      <div>
        <h3>${ico('🎬')} 第 ${epSafe} 集竖屏成片合成</h3>
        <span class="muted">30fps 动态运镜 · 自动防遮挡短句花字 · 背景音乐说话自动闪避 · -14 LUFS 手机外放增强</span>
      </div>
      <span id="autopilot-stale-badge" class="badge warn" style="display:${isStale && videoOut ? 'inline-flex' : 'none'}">⚠️ 分镜或声画参数已更新，建议重新合成刷新成片</span>
    </div>

    <div class="btn-row" style="margin-bottom:0.65rem">
      <label class="check-inline"><input type="checkbox" data-opt="burnSubtitles" ${state.burnSubtitles ? 'checked' : ''}> 烧录抖音防遮挡字幕</label>
      <label class="check-inline"><input type="checkbox" data-opt="bgmEnabled" ${state.bgmEnabled ? 'checked' : ''}> 自动配背景音乐（对白闪避）</label>
      <label class="check-inline">配音语速
        <select data-opt="speechSpeed" aria-label="全局配音语速" style="width:auto;min-height:2.25rem;padding:0.25rem 0.5rem">
          ${[
            [0.9, '0.90x 沉稳慢叙'],
            [1.0, '1.00x 标准自然'],
            [1.08, '1.08x 短剧推荐'],
            [1.18, '1.18x 紧凑爽感'],
            [1.28, '1.28x 倍速高燃'],
          ]
            .map(([v, lbl]) => `<option value="${v}" ${Math.abs((+state.speechSpeed || 1.08) - v) < 0.03 ? 'selected' : ''}>${lbl}</option>`)
            .join('')}
        </select>
      </label>
      ${isPro
        ? `<label class="check-inline">字幕位置
            <select data-opt="subtitlePos" aria-label="成片字幕高度位置" style="width:auto;min-height:2.25rem;padding:0.25rem 0.5rem">
              <option value="standard" ${(state.subtitlePos || 'standard') === 'standard' ? 'selected' : ''}>标准防遮挡区 (居中X=540 · 底部留白23%)</option>
              <option value="high" ${['high', 'raised'].includes(state.subtitlePos) ? 'selected' : ''}>上移避让选集栏 (底部留白32%)</option>
            </select>
          </label>
          <label class="check-inline">动态视频(I2V)
            <select data-opt="i2vMode" aria-label="图生视频动态表演混排策略" style="width:auto;min-height:2.25rem;padding:0.25rem 0.5rem">
              <option value="auto" ${(state.i2vMode || 'auto') === 'auto' ? 'selected' : ''}>智能（配视频模型时前3镜+尾镜I2V）</option>
              <option value="hybrid" ${state.i2vMode === 'hybrid' ? 'selected' : ''}>黄金前3镜+高潮尾镜真I2V混排</option>
              <option value="full" ${state.i2vMode === 'full' ? 'selected' : ''}>全量镜头真I2V动态视频</option>
              <option value="off" ${state.i2vMode === 'off' ? 'selected' : ''}>关闭I2V（纯2×超采样运镜）</option>
            </select>
          </label>
          <label class="check-inline"><input type="checkbox" data-opt="useRefImages" ${state.useRefImages !== false ? 'checked' : ''}> 角色立绘/三视图垫图锁脸</label>`
        : ''}
    </div>

    ${isPro
      ? `<div class="form-grid" style="margin-bottom:0.75rem;padding:0.65rem 0.75rem;background:#0b1222;border-radius:0.625rem;border:1px solid #1f2d4d">
          <div>
            <label>背景音乐曲风${state.customBgmName ? `（当前自定义：${esc(state.customBgmName)}）` : ''}
              <select data-opt="bgmStyle" aria-label="背景音乐曲风" ${state.customBgmUrl ? 'disabled' : ''}>
                ${BGM_STYLE_OPTIONS.map(([k, lbl]) => `<option value="${k}" ${(state.bgmStyle || 'auto') === k ? 'selected' : ''}>${lbl}</option>`).join('')}
              </select>
            </label>
            <div class="btn-row" style="margin-top:0.375rem;gap:0.375rem">
              <button type="button" class="ghost small-btn" data-action="audition-bgm" data-preview-key="bgm_preview" data-preview-label="🔊 试听配乐">${playingPreviewKey === 'bgm_preview' ? '⏹ 停止' : '🔊 试听配乐'}</button>
              <label class="ghost small-btn file-btn-label" style="cursor:pointer;margin:0">
                ${ico('📤')} ${uiBusy.uploadingBgm ? '上传中…' : '上传本地 BGM'}
                <input type="file" accept=".mp3,.wav,.m4a,.ogg,audio/*" class="sr-only" id="upload-bgm-input">
              </label>
              ${state.customBgmUrl ? `<button type="button" class="ghost small-btn" data-action="clear-bgm">✕ 恢复内置配乐</button>` : ''}
            </div>
          </div>
          <div>
            <label>BGM 铺底音量（<span id="bgm-vol-val">${Math.round((+state.bgmVolume || 0.26) * 100)}%</span>）
              <input type="range" min="0.06" max="0.55" step="0.02" data-opt="bgmVolume" aria-label="背景音乐铺底音量" value="${+state.bgmVolume || 0.26}">
            </label>
            <label style="margin-top:0.375rem">字幕说话人标签
              <select data-opt="subtitleSpeakerMode" aria-label="字幕说话人前缀模式">
                <option value="off" ${(state.subtitleSpeakerMode || 'off') === 'off' ? 'selected' : ''}>不显示角色名标签（清爽沉浸）</option>
                <option value="group" ${['group', 'auto'].includes(state.subtitleSpeakerMode) ? 'selected' : ''}>多人同框自动标角色彩色胶囊</option>
                <option value="all" ${state.subtitleSpeakerMode === 'all' ? 'selected' : ''}>全片对白显示角色彩色胶囊</option>
              </select>
            </label>
          </div>
          <label class="check-inline"><input type="checkbox" data-opt="titleOverlay" ${state.titleOverlay ? 'checked' : ''}> 片头叠加《剧名·第X集》角标</label>
          <label class="check-inline"><input type="checkbox" data-opt="endingCard" ${state.endingCard ? 'checked' : ''}> 片尾叠加悬念留钩卡</label>
        </div>`
      : `<div class="btn-row" style="margin-bottom:0.5rem;gap:0.5rem">
          <button type="button" class="ghost small-btn" data-action="audition-bgm" data-preview-key="bgm_preview" data-preview-label="🎵 试听当前背景配乐">${playingPreviewKey === 'bgm_preview' ? '⏹ 停止' : '🎵 试听当前背景配乐'}</button>
          <label class="ghost small-btn file-btn-label" style="cursor:pointer;margin:0">
            ${ico('📤')} 上传自定义配乐 (.mp3/.wav)
            <input type="file" accept=".mp3,.wav,.m4a,.ogg,audio/*" class="sr-only" id="upload-bgm-input">
          </label>
          ${state.customBgmUrl ? `<span class="badge ok">✓ 已用：${esc(state.customBgmName)}</span><button type="button" class="ghost small-btn" data-action="clear-bgm">恢复内置</button>` : ''}
        </div>
        <details class="tech-fold" style="margin-bottom:0.75rem">
          <summary>高级画面与防遮挡设置（字幕高度 / 动态画面表演 / 角色锁脸）</summary>
          <div class="btn-row" style="margin-top:0.5rem">
            <label class="check-inline">字幕位置
              <select data-opt="subtitlePos" aria-label="成片字幕高度位置" style="width:auto;min-height:2.1rem;padding:0.2rem 0.5rem">
                <option value="standard" ${(state.subtitlePos || 'standard') === 'standard' ? 'selected' : ''}>标准防遮挡区 (居中X=540 · 底部留白23%)</option>
                <option value="high" ${['high', 'raised'].includes(state.subtitlePos) ? 'selected' : ''}>上移避让选集栏 (底部留白32%)</option>
              </select>
            </label>
            <label class="check-inline">角色胶囊
              <select data-opt="subtitleSpeakerMode" aria-label="字幕角色彩色胶囊模式" style="width:auto;min-height:2.1rem;padding:0.2rem 0.5rem">
                <option value="group" ${['group', 'auto'].includes(state.subtitleSpeakerMode || 'group') ? 'selected' : ''}>多人场景自动标胶囊</option>
                <option value="all" ${state.subtitleSpeakerMode === 'all' ? 'selected' : ''}>全片对白显示胶囊</option>
                <option value="off" ${state.subtitleSpeakerMode === 'off' ? 'selected' : ''}>隐藏角色名胶囊</option>
              </select>
            </label>
            <label class="check-inline">动态视频(I2V)
              <select data-opt="i2vMode" aria-label="图生视频动态表演混排策略" style="width:auto;min-height:2.1rem;padding:0.2rem 0.5rem">
                <option value="auto" ${(state.i2vMode || 'auto') === 'auto' ? 'selected' : ''}>智能（按视频模型自动启用）</option>
                <option value="hybrid" ${state.i2vMode === 'hybrid' ? 'selected' : ''}>前3镜+高潮尾镜真I2V混排</option>
                <option value="full" ${state.i2vMode === 'full' ? 'selected' : ''}>全量镜头真I2V动态视频</option>
                <option value="off" ${state.i2vMode === 'off' ? 'selected' : ''}>关闭I2V（纯2×超采样运镜）</option>
              </select>
            </label>
            <label class="check-inline"><input type="checkbox" data-opt="useRefImages" ${state.useRefImages !== false ? 'checked' : ''}> 角色立绘垫图锁脸</label>
          </div>
        </details>`}

    <div class="btn-row">
      <button type="button" class="primary" data-action="autopilot-trial" aria-busy="${running ? 'true' : 'false'}" ${running ? 'disabled' : ''}>${ico('✨')} 前3镜 AI 试片（推荐 · 约20秒验真实画风声线）</button>
      <button type="button" class="soft-primary" data-action="autopilot" aria-busy="${running ? 'true' : 'false'}" ${running ? 'disabled' : ''}>${running ? '正在合成中…' : '🎬 生成正式全量 AI 短剧成片'}</button>
      <button type="button" class="ghost" data-action="autopilot-fast" aria-busy="${running ? 'true' : 'false'}" ${running ? 'disabled' : ''}>${ico('📐')} 15秒蓝底分镜排练卡（仅对词听音·不画AI图）</button>
      ${running ? `<button type="button" class="danger-btn" data-action="cancel-job">${ico('⏹')} 停止合成</button>` : ''}
    </div>

    ${job && job.total
      ? `<div class="progress" role="progressbar" aria-label="成片合成进度" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(job.percent || 0)}"><div class="progress-bar" data-autopilot-bar style="width:${job.percent || 0}%"></div></div>
         <div class="muted" aria-live="polite" data-autopilot-text>${esc(job.stageLabel || job.stage || '')}${esc(detailPart)} · ${job.done || 0}/${job.total || 0}（${job.percent || 0}%）· 已用时 ${job.elapsed || 0}s${esc(etaPart)}</div>`
      : ''}
    ${(job?.degraded?.image_fallback || rec?.degraded?.image_fallback) && !running
      ? `<div class="alert-banner" style="margin-top:0.625rem;background:#272110;border-color:#6b531b;color:#ffe29c;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.5rem"><span>ℹ️ 本集部分镜头生图服务异常或额度不足，已自动使用高清导演分镜卡保底成片；修复模型配置后可单独重绘或一键补齐。</span><button type="button" class="ghost small-btn" data-page="models">⚙ 前往模型设置检查</button></div>`
      : ''}
    ${(job?.degraded?.audio_fallback || rec?.degraded?.audio_fallback) && !running
      ? `<div class="alert-banner" style="margin-top:0.625rem;background:#272110;border-color:#6b531b;color:#ffe29c">ℹ️ 本集部分配音因外网连接波动已由本机离线多语声线自动兜底；网络恢复后再次点击合成即可无感升级为微软神经声线。</div>`
      : ''}
    ${job && job.error ? `<div class="alert-banner" role="alert" style="margin-top:0.625rem">⚠️ ${esc(job.error)}</div>` : ''}

    ${videoOut
      ? `<div class="player-stage">
          <div>
            <div class="player-wrap ${state.widePlayer ? 'wide' : ''} ${state.fullscreenPlayer ? 'fullscreen-stage' : ''}" id="live-player-wrap">
              <video class="player" id="live-main-video" src="${esc(mediaUrl(videoOut, videoBust))}" ${posterUrl ? `poster="${esc(posterUrl)}"` : ''} controls playsinline preload="metadata">
                ${vttOut && !state.burnSubtitles ? `<track kind="subtitles" srclang="zh" label="短剧字幕" src="${esc(mediaUrl(vttOut, videoBust))}" default>` : ''}
              </video>
              ${safeZoneOverlayHtml(!!(state.safeZoneGuide || state.fullscreenPlayer))}
              <button type="button" id="fs-exit-btn" class="primary small-btn fs-exit-floating" style="display:${state.fullscreenPlayer ? 'inline-flex' : 'none'}" data-action="toggle-fs-player">✕ 退出全屏审片 (Esc)</button>
            </div>
            <div class="btn-row" style="margin-top:0.5rem">
              <button type="button" class="ghost small-btn" id="safezone-toggle-btn" aria-pressed="${!!state.safeZoneGuide}" data-action="toggle-safezone">${state.safeZoneGuide ? '隐藏抖音安全框' : '📱 显示抖音/红果防遮挡线'}</button>
              <button type="button" class="ghost small-btn" data-fs-trigger="1" data-action="toggle-fs-player">${ico('🔍')} 全屏沉浸审片（不断播）</button>
              ${actualDur ? `<span class="badge ok">✓ 实测时长 ${esc(actualDur)}s</span>` : ''}
            </div>
          </div>
          <div style="flex:1;min-width:15rem">
            <h3 style="margin:0 0 0.5rem;font-size:1rem">一键下载成片 / 封面海报 / 剪映草稿</h3>
            <p class="muted" style="margin:0 0 0.625rem">成片已烧录防遮挡花字与 -14 LUFS 响度配乐，附带 1080×1920 竖版封面与剪映草稿包（含循环 BGM 轨 + 独立音效轨）。</p>
            ${downloadButtonsHtml()}
            ${douyinPromoPanelHtml()}
          </div>
        </div>`
      : state.novelResult?.projectId
      ? `<div style="margin-top:0.75rem;padding-top:0.75rem;border-top:1px solid var(--line)">
          <div class="muted" style="font-size:0.75rem">本集尚未合成视频，您仍可随时导出竖版封面海报、投流标题文案、剧本或工程包：</div>
          ${downloadButtonsHtml()}
        </div>`
      : ''}

    ${job && (running || (job.logs && job.logs.length))
      ? `<details class="tech-fold" ${running ? 'open' : ''}>
          <summary>查看实时合成进度日志${job.logs?.length ? `（${job.logs.length} 条）` : ''}</summary>
          <pre class="result-box" data-autopilot-logs style="margin-top:0.5rem">${esc((job.logs?.length ? job.logs : ['正在初始化合成流水线…']).slice(-12).map(humanizeLog).join('\n'))}</pre>
        </details>`
      : ''}
  </section>`;
}

function dashboard() {
  const hasProj = !!state.novelResult?.projectId;
  const pct = completionPercent();
  const curStep = realStepIndex();
  const { job, render: rec } = currentEpisodeRender();
  const actualSec = job?.durationSec || rec?.durationSec;
  const dispDur = actualSec ? `${actualSec}s` : `${totalPlannedSeconds() || state.duration || 60}s`;
  const baseGenres = ['悬疑·都市', '古装情感', '古风权谋', '都市情感', '都市虐恋', '都市刑侦', '科幻脑洞', '玄幻漫剧', '年代情感', '家庭喜剧'];
  if (state.genre && !baseGenres.includes(state.genre)) baseGenres.unshift(state.genre);

  if (!hasProj) {
    const recentProjs = (state.projectList || []).slice(0, 6);
    return `
      <section class="hero-onboard">
        <div>
          <span class="badge">${ico('✨')} 零基础 3 分钟出片 · 免配 Key 开箱即用</span>
          <h2 class="title" style="margin-top:0.5rem">欢迎来到镜界 · AI 竖屏短剧工作台</h2>
          <p class="muted" style="margin:0.25rem 0 0">挑一个热门爽剧题材，或直接导入/粘贴小说书稿，自动生成分集剧本、多语种多角色配音、防遮挡花字与竖版封面海报。</p>
        </div>
        <div class="onboard-grid">
          <div class="onboard-step">
            <b>① 挑爆款爽剧点子（1秒出剧本）</b>
            <span class="muted">内置 16 套抖音/红果高完播题材模板，点击即可秒出完整角色与分镜。</span>
            <button type="button" class="primary small-btn" style="margin-top:auto" data-page="ideas">${ico('🔥')} 去挑热门灵感 →</button>
          </div>
          <div class="onboard-step">
            <b>② 我有小说 / 本地 .txt 书稿</b>
            <span class="muted">支持直接拖入 GBK/UTF-8 小说按章节连载拆集，自动识别第一人称主角与内心独白。</span>
            <button type="button" class="ghost small-btn" style="margin-top:auto" data-page="novel">${ico('✎')} 去导入/粘贴小说 →</button>
          </div>
          <div class="onboard-step">
            <b>③ 打开历史剧目 / 商业锁脸配置</b>
            <span class="muted">内置免 Key Flux 生图 + 多语配音开箱即用；商业团队可 30 秒配 DeepSeek + 即梦 Seedream 4.0 实现 100% 跨镜锁脸。</span>
            <div class="btn-row" style="margin-top:auto">
              <button type="button" class="ghost small-btn" data-drawer-trigger="onboard" data-action="open-proj-drawer">${ico('📂')} 剧目库 (${(state.projectList || []).length})</button>
              <button type="button" class="ghost small-btn" data-page="models">${ico('⚙')} 模型与锁脸配置</button>
            </div>
          </div>
        </div>
      </section>
      ${recentProjs.length
        ? `<section class="section">
            <div class="section-head">
              <h2>${ico('📂')} 最近创作的短剧（共 ${(state.projectList || []).length} 部 · 点击直达）</h2>
              <button type="button" class="ghost small-btn" data-drawer-trigger="recent" data-action="open-proj-drawer">查看全部剧目 / 导入备份 →</button>
            </div>
            <div class="grid">
              ${recentProjs
                .map((p) => {
                  const epCnt = Number(p.episodeCount || 1);
                  const doneCnt = Number(p.doneEpisodes || (p.output ? 1 : 0));
                  const statusBadge = p.running
                    ? '<span class="badge">● 合成中</span>'
                    : doneCnt > 0
                    ? `<span class="badge ok">✓ ${epCnt > 1 ? `${doneCnt}/${epCnt}集已出片` : '已出成片'}</span>`
                    : `<span class="badge">${Number(p.shotCount || 0)} 镜</span>`;
                  return `<article class="card recent-proj-card" tabindex="0" role="button" aria-label="打开剧目 ${esc(p.title)}" data-action="pick-proj" data-pid="${esc(p.projectId)}">
                    <div class="section-head" style="margin:0">
                      <span class="eyebrow" style="display:inline">${esc(p.genre || '短剧')}</span>
                      ${statusBadge}
                    </div>
                    <strong style="font-size:1rem">${esc(p.title)} <span class="muted">#${esc(p.shortId || p.projectId.slice(-4))}</span></strong>
                    <div class="muted" style="font-size:0.75rem">${epCnt} 集 · 计划 ${esc(p.duration || 60)}s · 更新于 ${esc(formatRelTime(p.updatedAt))}</div>
                  </article>`;
                })
                .join('')}
            </div>
          </section>`
        : ''}
    `;
  }

  return (
    head(
      `PROJECT · 第 ${state.activeEpisode || 1}/${state.episodeCount || 1} 集`,
      state.title || '未命名短剧',
      `竖屏 9:16 · ${state.genre || '短剧'} · ${state.style || '标准画风'}`,
      pct === 100 ? '🎬 查看与下载成片' : curStep === 2 ? '🎙 继续选角与配音 →' : '▤ 继续改词与排镜 →',
      pct === 100 ? 'goto-assets' : curStep === 2 ? 'goto-casting' : 'goto-storyboard'
    ) +
    episodeTabsHtml() +
    `<section class="section metrics-grid">
      <div class="card"><div class="muted">${actualSec ? '本集成片时长' : '本集计划时长'}</div><div class="metric">${esc(dispDur)}</div></div>
      <div class="card"><div class="muted">连载规模</div><div class="metric">${Number(state.episodeCount) || 1}集 · ${(state.shots || []).length}镜</div></div>
      <div class="card"><div class="muted">当前环节</div><div class="metric">${esc(PIPELINE_STEPS[curStep]?.[1]?.slice(2) || '改词排镜')}</div></div>
      <div class="card"><div class="muted">本集进度</div><div class="metric">${pct}%</div></div>
    </section>

    <section class="section">
      <div class="section-head"><h2>五步创作流（点击直达）</h2></div>
      <div class="pipeline">
        ${PIPELINE_STEPS.map(([targetPage, label], i) => {
          const isDone = i < curStep || pct === 100;
          const isCur = i === curStep && pct < 100;
          const statusPrefix = isDone ? '✓ ' : isCur ? '● ' : '';
          return `<button type="button" class="stage ${isDone ? 'done' : ''} ${isCur ? 'current' : ''}" ${isCur ? 'aria-current="step"' : ''} data-nav-only="${targetPage}">${esc(statusPrefix + label)}</button>`;
        }).join('')}
      </div>
    </section>

    ${episodeBatchMatrixHtml()}
    ${job?.output || rec?.output ? autopilotLivePanelHtml() : ''}

    <section class="section card form">
      <div class="section-head">
        <h2>剧目基础信息</h2>
        <div class="btn-row">
          <button type="button" class="ghost small-btn" data-action="dup-project">${ico('📋')} 复制剧目副本</button>
          <button type="button" class="ghost small-btn" data-drawer-trigger="dash-manage" data-action="open-proj-drawer">${ico('📂')} 管理全部剧目</button>
        </div>
      </div>
      <div class="form-grid">
        <label>剧目名称<input id="dash-title" data-bind="title" value="${esc(state.title || '')}"></label>
        <label>题材类型<select id="dash-genre" data-bind="genre">${baseGenres.map((g) => `<option value="${esc(g)}" ${g === state.genre ? 'selected' : ''}>${esc(g)}</option>`).join('')}</select></label>
      </div>
      <label>一句话讲清故事卖点<textarea id="dash-logline" data-bind="logline" rows="2">${esc(state.logline || '')}</textarea></label>
      <div class="btn-row">
        <button type="button" class="primary" data-action="save-project" ${uiBusy.savingProject ? 'disabled' : ''}>${ico('💾')} 保存修改</button>
        <button type="button" class="ghost" data-page="novel">查看剧本大纲 →</button>
      </div>
    </section>`
  );
}

function ideas() {
  const rawList = state.hotIdeas || BUILTIN_IDEAS;
  const f = state.ideaFilter || 'all';
  const list = rawList.filter((x) => {
    if (f === 'all') return true;
    const t = `${x.title} ${x.trend}`;
    if (f === 'female') return /女频|甜宠|替嫁|大女主|先婚后爱|隐婚|穿书/.test(t);
    if (f === 'male') return /男频|斩神|末日|鉴宝|卧底|边关|异兽/.test(t);
    if (f === 'ancient') return /古装|古风|宅斗|权谋|替嫁|相术/.test(t);
    if (f === 'suspense') return /悬疑|末日|失踪|心理|刑侦/.test(t);
    return true;
  });

  return (
    head('HOT TRENDS', '热门爆款短剧选品库', '点击“⚡ 一键秒出剧本”约 1 秒即可生成全套角色与分镜，新手无需自己憋大纲。', '🔄 换一批热榜', 'refresh-ideas') +
    `<section class="section">
      <div class="section-head">
        <div class="filter-pills" style="margin:0" role="group" aria-label="题材分类筛选">
          ${[
            ['all', '全部热榜'],
            ['female', '女频甜虐/逆袭'],
            ['male', '男频高燃/求生'],
            ['ancient', '古风权谋/宅斗'],
            ['suspense', '悬疑刑侦反转'],
          ]
            .map(([k, lbl]) => `<button type="button" class="pill-btn ${f === k ? 'active' : ''}" aria-pressed="${f === k}" data-action="filter-idea" data-filter="${k}">${esc(lbl)}</button>`)
            .join('')}
        </div>
        <button type="button" class="ghost small-btn" data-action="new-project">＋ 自己写原创故事</button>
      </div>
      <div class="grid" style="margin-top:0.875rem">
        ${list
          .map((x, idx) => {
            const origIdx = rawList.indexOf(x);
            const btnCls = idx < 2 ? 'primary' : 'soft-primary';
            return `<article class="card idea-card">
              <div class="section-head" style="margin:0">
                <span class="eyebrow" style="display:inline">${esc(x.trend)}</span>
                <span class="badge ok">${idx < 2 ? '★ 榜首精选 · ' : '● 热度 '}${esc(x.score || '9.7')}</span>
              </div>
              <h3>${esc(x.title)}</h3>
              <p>${esc(x.highlight || x.note)}</p>
              <div class="idea-actions">
                <button type="button" class="${btnCls}" data-action="use-idea-instant" data-idea="${origIdx}">${ico('⚡')} 一键秒出剧本与分镜</button>
                ${state.uiMode === 'pro' ? `<button type="button" class="ghost small-btn" data-action="use-idea-edit" data-idea="${origIdx}">仅带入大纲</button>` : ''}
              </div>
            </article>`;
          })
          .join('')}
      </div>
    </section>`
  );
}

function readableAdaptationResultHtml(res) {
  const bible = res.storyBible || {};
  const script = res.script || {};
  const chars = res.assets?.characters || bible.characters || [];
  const scenes = script.scenes || [];
  const epGen = script.generator || res.generator;
  const genBadge = epGen === 'llm' ? '✓ AI 大模型深度创作' : '⚡ 原著精萃极速引擎';
  const isPro = state.uiMode === 'pro';
  const canEditScenes = isPro || !!state.simpleEditOpen;
  const epCountSafe = Math.max(1, parseInt(res.episodeCount, 10) || 1);
  const curEpSafe = Math.max(1, parseInt(script.episode || state.activeEpisode, 10) || 1);

  return `<section class="section card">
    <div class="section-head">
      <div>
        <h3>${ico('📖')} 剧本大纲与分场剧情</h3>
        <span class="muted">${esc(genBadge)} · 共 ${epCountSafe} 集，当前第 ${curEpSafe} 集${state.dirtyScript ? ' · ⚠️ 有未保存剧本修改' : ''}</span>
      </div>
      <div class="btn-row">
        ${!isPro ? `<button type="button" class="ghost small-btn" data-action="toggle-simple-edit">${state.simpleEditOpen ? '✓ 收起分场编辑' : '✎ 原地改分场与增删场次'}</button>` : ''}
        ${state.dirtyScript ? `<button type="button" class="primary small-btn" data-action="save-project">${ico('💾')} 保存剧本修改</button>` : ''}
        <button type="button" class="primary small-btn" data-page="asset-manager">${ico('🎙')} 下一步：选角与配音 (${chars.length}人) →</button>
        <button type="button" class="ghost small-btn" data-page="storyboard">直接改分镜 →</button>
      </div>
    </div>

    ${episodeTabsHtml()}

    ${canEditScenes
      ? `<div style="margin-bottom:0.65rem">
          <label style="font-size:0.8rem">第 ${curEpSafe} 集分集标题（用于片头角标与剧本归档）
            <input aria-label="第 ${curEpSafe} 集分集标题" data-script-k="title" value="${esc(script.title || `${state.title}·第${curEpSafe}集`)}">
          </label>
        </div>`
      : ''}

    <div class="bible-summary">
      <div class="info-tile">
        <div class="k">一句话故事卖点</div>
        ${canEditScenes ? `<textarea aria-label="一句话故事卖点" data-bible-k="logline" rows="2">${esc(state.logline || bible.logline || '')}</textarea>` : `<div class="v">${esc(state.logline || bible.logline || '—')}</div>`}
      </div>
      <div class="info-tile">
        <div class="k">核心人物关系与冲突</div>
        ${canEditScenes ? `<textarea aria-label="核心人物关系与冲突" data-bible-k="mainConflict" rows="2">${esc(bible.mainConflict || '')}</textarea>` : `<div class="v">${esc(bible.mainConflict || '—')}</div>`}
      </div>
      <div class="info-tile">
        <div class="k">开场黄金 3 秒强钩子</div>
        ${canEditScenes ? `<textarea aria-label="开场黄金3秒强钩子" data-script-k="hook" rows="2">${esc(script.hook || '')}</textarea>` : `<div class="v">${esc(script.hook || '—')}</div>`}
      </div>
      <div class="info-tile">
        <div class="k">本集结尾留钩（吸引看下集）</div>
        ${canEditScenes ? `<textarea aria-label="本集结尾留钩悬念" data-script-k="endingCliffhanger" rows="2">${esc(script.endingCliffhanger || '')}</textarea>` : `<div class="v">${esc(script.endingCliffhanger || '—')}</div>`}
      </div>
    </div>

    <div style="margin-bottom:0.875rem">
      <div class="muted" style="margin-bottom:0.5rem;font-weight:600">出场角色与配音声线（点击可去角色页试听或换声音）</div>
      <div class="btn-row">
        ${chars
          .map(
            (c) =>
              `<button type="button" class="badge" style="cursor:pointer;border:1px solid #254b52" data-page="asset-manager" aria-label="前往角色页调整 ${esc(c.name)}">${esc(c.name)} · ${esc(c.role || '角色')} · ${esc(VOICE_MAP_LABEL[c.voice] || c.voice || '默认')}</button>`
          )
          .join('')}
      </div>
    </div>

    <div class="section-head" style="margin-bottom:0.5rem">
      <span class="muted" style="font-weight:600">第 ${curEpSafe} 集分场剧本（共 ${scenes.length} 场 · 已拆为 ${(state.shots || []).length} 个镜头）</span>
      <div class="btn-row">
        ${sceneUndoStack.length ? `<button type="button" class="ghost small-btn" data-action="undo-scene" title="Ctrl+Z">↩ 撤销删场 (${sceneUndoStack.length})</button>` : ''}
        ${canEditScenes ? `<button type="button" class="ghost small-btn" data-action="scene-add-end">＋ 新增一场</button>` : ''}
        ${canEditScenes ? `<button type="button" class="ghost small-btn" data-action="remap-scene" data-scid="all">${ico('🔄')} 按分场剧本全量重拆本集分镜</button>` : ''}
      </div>
    </div>

    <div class="scene-cards">
      ${scenes
        .map(
          (sc, idx) => `<div class="scene-item">
            <div class="scene-item-head">
              <div class="btn-row" style="gap:0.375rem;align-items:center">
                <strong>第 ${idx + 1} 场</strong>
                ${
                  canEditScenes
                    ? `<input style="width:7.5rem;min-height:2rem;padding:0.2rem 0.5rem" aria-label="第 ${idx + 1} 场戏剧节拍" data-scene-i="${idx}" data-scene-k="beat" value="${esc(sc.beat || '剧情推进')}" placeholder="戏剧节拍">
                       <input style="width:8.5rem;min-height:2rem;padding:0.2rem 0.5rem" aria-label="第 ${idx + 1} 场场景地点" data-scene-i="${idx}" data-scene-k="location" value="${esc(sc.location || '')}" placeholder="场景地点">
                       <input type="number" min="2" max="120" style="width:4.5rem;min-height:2rem;padding:0.2rem 0.4rem" aria-label="第 ${idx + 1} 场时长秒数" data-scene-i="${idx}" data-scene-k="duration" value="${esc(sc.duration || 8)}"><span class="muted">s</span>`
                    : `<span>｜ ${esc(sc.beat || '剧情推进')} · 📍 ${esc(sc.location || '现场')}</span><span class="badge">${esc(sc.duration || 8)}s</span>`
                }
              </div>
              ${
                canEditScenes
                  ? `<div class="btn-row" style="gap:0.3rem">
                      <button type="button" class="ghost small-btn" data-action="scene-insert-above" data-idx="${idx}" aria-label="在第 ${idx + 1} 场上方插入新场">＋上插</button>
                      <button type="button" class="ghost small-btn" data-action="scene-insert-below" data-idx="${idx}" aria-label="在第 ${idx + 1} 场下方插入新场">＋下插</button>
                      <button type="button" class="ghost small-btn" data-action="scene-up" data-idx="${idx}" ${idx === 0 ? 'disabled' : ''} aria-label="上移第 ${idx + 1} 场">↑</button>
                      <button type="button" class="ghost small-btn" data-action="scene-down" data-idx="${idx}" ${idx === scenes.length - 1 ? 'disabled' : ''} aria-label="下移第 ${idx + 1} 场">↓</button>
                      <button type="button" class="ghost small-btn" data-action="remap-scene" data-scid="${esc(sc.id)}" aria-label="将第 ${idx + 1} 场修改同步至分镜">${ico('🔄')} 更新至分镜</button>
                      ${scenes.length > 1 ? `<button type="button" class="danger-btn small-btn" data-action="scene-del" data-idx="${idx}" aria-label="删除第 ${idx + 1} 场">删场</button>` : ''}
                    </div>`
                  : ''
              }
            </div>
            ${canEditScenes
              ? `<label style="font-weight:400">△ 画面动作与场面调度：<textarea rows="2" aria-label="第 ${idx + 1} 场画面动作" data-scene-i="${idx}" data-scene-k="action" placeholder="描写人物动作、眼神交锋或【闪回】细节">${esc(sc.action || '')}</textarea></label>
                 <label style="font-weight:400">💬 台词交锋（支持【微信消息】角色：内容 或 角色名（内心OS）：独白）：<textarea rows="2" aria-label="第 ${idx + 1} 场台词" data-scene-i="${idx}" data-scene-k="dialogue" placeholder="角色名：台词（支持换行写多人交锋对话）">${esc(sc.dialogue || '')}</textarea></label>`
              : `<div class="muted">△ 画面动作：${esc(sc.action || '')}</div>
                 ${sc.dialogue ? `<div class="scene-dialogue">💬 ${esc(sc.dialogue)}</div>` : ''}`}
          </div>`
        )
        .join('')}
    </div>

    <div class="btn-row" style="margin-top:1rem;padding-top:0.875rem;border-top:1px solid var(--line)">
      <button type="button" class="primary" data-page="asset-manager">${ico('🎙')} 下一步：选角与配音 (${chars.length}人) →</button>
      <button type="button" class="soft-primary" data-page="storyboard">▤ 跳过选角，微调分镜与台词 →</button>
      <button type="button" class="ghost" data-page="assets">${ico('⚡')} 直接去合成视频 →</button>
    </div>

    ${isPro
      ? `<details class="tech-fold">
          <summary>高级：查看原始结构化 JSON 数据</summary>
          <pre class="result-box" style="margin-top:0.5rem">${esc(JSON.stringify({ storyBible: bible, script }, null, 2))}</pre>
        </details>`
      : ''}
  </section>`;
}

function chapterRangeSummary() {
  const chs = state.novelChapters || [];
  if (chs.length <= 1) return null;
  const sIdx = Math.max(1, Math.min(chs.length, parseInt(state.chapterStart, 10) || 1));
  const eIdx = Math.max(sIdx, Math.min(chs.length, parseInt(state.chapterEnd, 10) || chs.length));
  const selChars = chs.slice(sIdx - 1, eIdx).reduce((acc, c) => acc + (c.chars || 0), 0);
  return { sIdx, eIdx, count: eIdx - sIdx + 1, selChars };
}

function novel() {
  const res = state.novelResult;
  const charLen = (state.novelText || '').trim().length;
  const formFolded = !!(res && state.foldSourceForm && !uiBusy.adapting && !pendingAdaptChoice);
  const chapStat = chapterRangeSummary();
  const overQuota = !chapStat && charLen > MAX_ADAPT_CHARS;

  return (
    head(
      'STORY & SCRIPT',
      '剧本创作与网文拆集',
      '支持直接导入本地 .txt/.md 书稿按章节连载续写；自动识别第一人称主角、微信传讯与内心独白。',
      res ? '🎙 下一步：选角与配音 →' : '🔥 没灵感？挑热榜题材',
      res ? 'goto-casting' : 'goto-ideas'
    ) +
    (state.lastApiAlert ? `<div class="alert-banner" role="alert">⚠️ ${esc(state.lastApiAlert)}</div>` : '') +
    (pendingAdaptChoice
      ? `<section class="confirm-inline-bar" role="region" aria-label="缺少大模型密钥处理选项">
          <div>
            <strong>⚠️ 当前选择的商业大模型尚未填写 API Key</strong>
            <div class="muted">您可以前往模型页填写 Key，或本次直接切换内置极速引擎 1 秒生成剧本分镜：</div>
          </div>
          <div class="btn-row">
            <button type="button" class="primary small-btn" id="adapt-key-choice-go" data-action="adapt-choice-models">去填写 API Key</button>
            <button type="button" class="soft-primary small-btn" data-action="adapt-choice-fast">${ico('⚡')} 本次用极速引擎秒出稿</button>
            <button type="button" class="ghost small-btn" data-action="adapt-choice-cancel">取消</button>
          </div>
        </section>`
      : '') +
    (uiBusy.adapting
      ? `<section class="section card" style="border-color:var(--brand)">
          <div class="section-head" style="margin:0">
            <div>
              <strong>⏳ 正在为您创作剧本与分镜…</strong>
              <p class="muted" id="adapt-timer-text" style="margin:0.25rem 0 0">已用时 ${uiBusy.adaptSec}s · 正在拆解全剧角色、分集卡点与景别镜头…</p>
            </div>
            <div id="adapt-escape-wrap" class="btn-row" style="display:${uiBusy.adaptSec >= 6 ? 'flex' : 'none'}">
              <button type="button" class="primary small-btn" data-action="submit-novel-fast">${ico('⚡')} 不想排队？切换极速引擎 1 秒出稿</button>
            </div>
          </div>
        </section>`
      : '') +
    (formFolded
      ? `<section class="section card" style="padding:0.75rem 1rem">
          <div class="section-head" style="margin:0">
            <span class="muted">📝 原稿已收起：《${esc(state.title)}》· ${charLen.toLocaleString()} 字 · 当前共 ${Number(res?.episodeCount || state.episodeCount || 1)} 集</span>
            <button type="button" class="ghost small-btn" data-action="toggle-source-fold">展开修改原稿 / 选章续写新集 ▾</button>
          </div>
        </section>`
      : `<section class="section card">
          ${res ? `<div class="section-head"><h3>原稿与分集连载设置</h3><button type="button" class="ghost small-btn" data-action="toggle-source-fold">收起原稿面板 ▴</button></div>` : ''}
          <div class="form-grid">
            <label>短剧名称<input id="novel-title" data-bind="title" value="${esc(state.title || '')}" placeholder="输入短剧名称"></label>
            <label>题材类型<input id="novel-genre" data-bind="genre" value="${esc(state.genre || '')}" placeholder="古装情感 / 都市悬疑 / 男频刑侦 / 虐恋"></label>
            <label>单集目标时长（15~300 秒）<input id="novel-duration" data-bind="targetDuration" type="number" min="15" max="300" value="${esc(state.targetDuration || state.duration || 60)}"></label>
            <label>${state.appendEpisodes && res?.projectId ? `本次追加集数（已有 ${res.episodeCount || 1} 集）` : '本次生成集数（1~24 集）'}<input id="novel-episodes" data-bind="batchEpisodeCount" type="number" min="1" max="24" value="${esc(Number(state.batchEpisodeCount || 1))}"></label>
          </div>

          <div style="margin-top:0.875rem">
            <div class="section-head" style="margin:0 0 0.375rem">
              <label for="novel-text" style="font-weight:600;margin:0">
                小说正文 / 多章书稿（支持拖拽 .txt/.md，当前 <b id="novel-char-count" style="${overQuota ? 'color:#fca5a5' : ''}">${charLen.toLocaleString()}</b> / 150,000 字）
              </label>
              <div class="btn-row" style="gap:0.375rem">
                <label class="ghost small-btn file-btn-label" style="cursor:pointer;margin:0">
                  ${ico('📂')} 导入本地小说 (.txt/.md)
                  <input type="file" accept=".txt,.md,.markdown,text/plain,text/markdown" class="sr-only" id="import-novel-file">
                </label>
                <button type="button" class="ghost small-btn" data-action="scan-novel-chapters">${ico('📑')} 识别章节目录</button>
                <button type="button" class="ghost small-btn" data-action="expand-short-idea">${ico('✨')} 一键扩写三幕大纲</button>
              </div>
            </div>
            <textarea id="novel-text" data-bind="novelText" rows="8" spellcheck="false" placeholder="可直接拖入或粘贴包含“第一章… 第二章…”的网文书稿（自动兼容 GBK/UTF-8），支持第一人称“我”、【微信消息】与角色名（内心OS）：独白（按 Ctrl+Enter 快速提交）">${esc(state.novelText || '')}</textarea>
          </div>

          ${chapStat
            ? `<div class="chapter-picker-box" style="margin-top:0.75rem">
                <div class="section-head" style="margin-bottom:0.5rem">
                  <strong>${ico('📑')} 已识别全书 ${(state.novelChapters || []).length} 章 · 选择本次改编章节范围</strong>
                  <span class="badge ${chapStat.selChars > MAX_ADAPT_CHARS ? 'warn' : 'ok'}">已选 ${chapStat.count} 章 · 共 ${chapStat.selChars.toLocaleString()} 字</span>
                </div>
                <div class="form-grid">
                  <label>起始章节
                    <select data-bind="chapterStart" aria-label="改编起始章节">
                      ${(state.novelChapters || [])
                        .map((c, idx) => {
                          const cIdx = Math.max(1, parseInt(c.index, 10) || idx + 1);
                          const cChars = Math.max(0, parseInt(c.chars, 10) || 0);
                          return `<option value="${cIdx}" ${cIdx === chapStat.sIdx ? 'selected' : ''}>第${cIdx}章 · ${esc(c.title)} (${cChars}字)</option>`;
                        })
                        .join('')}
                    </select>
                  </label>
                  <label>结束章节
                    <select data-bind="chapterEnd" aria-label="改编结束章节">
                      ${(state.novelChapters || [])
                        .map((c, idx) => {
                          const cIdx = Math.max(1, parseInt(c.index, 10) || idx + 1);
                          const cChars = Math.max(0, parseInt(c.chars, 10) || 0);
                          return `<option value="${cIdx}" ${cIdx === chapStat.eIdx ? 'selected' : ''} ${cIdx < chapStat.sIdx ? 'disabled' : ''}>第${cIdx}章 · ${esc(c.title)} (${cChars}字)</option>`;
                        })
                        .join('')}
                    </select>
                  </label>
                </div>
                ${res?.projectId
                  ? `<label class="check-inline" style="margin-top:0.5rem">
                      <input type="checkbox" data-opt="appendEpisodes" ${state.appendEpisodes ? 'checked' : ''}>
                      ➕ 追加续写为新剧集（保留当前已生成的第 1~${res.episodeCount || 1} 集分镜与角色定妆立绘，最高支持 60 集连载）
                    </label>`
                  : ''}
              </div>`
            : res?.projectId
            ? `<div style="margin-top:0.5rem">
                <label class="check-inline">
                  <input type="checkbox" data-opt="appendEpisodes" ${state.appendEpisodes ? 'checked' : ''}>
                  ➕ 将当前新粘贴章节追加为第 ${(res.episodeCount || 1) + 1} 集起的新剧集（不覆盖已有集）
                </label>
              </div>`
            : ''}

          <div class="form-grid" style="margin-top:0.875rem">
            <div>
              <label>画面风格（改画风保存后自动联动全剧角色与分镜生图词）
                <input id="novel-style" data-bind="style" value="${esc(state.style || '')}" placeholder="例如：精致韩漫厚涂风·高颜值唯美漫剧">
              </label>
              <div class="preset-row" style="margin-top:0.375rem">
                ${STYLE_PRESETS.map(([shortLbl, fullStyle]) => `<button type="button" class="preset-chip" data-action="apply-style-preset" data-style="${esc(fullStyle)}">${esc(shortLbl)}</button>`).join('')}
              </div>
            </div>
            <div style="padding-top:1.5rem">
              <label class="check-inline"><input type="checkbox" data-opt="preserveDialogue" ${state.preserveDialogue ? 'checked' : ''}> 保留原著人物姓名、金句对白与内心独白</label>
            </div>
          </div>

          <div class="btn-row" style="margin-top:1rem">
            <button type="button" class="primary" data-action="submit-novel-fast" ${uiBusy.adapting ? 'disabled' : ''}>${ico('⚡')} ${state.appendEpisodes && res?.projectId ? '极速追加续写新集（约1秒）' : '极速生成剧本与分镜（约 1 秒）'}</button>
            <button type="button" class="ghost" data-action="submit-novel" ${uiBusy.adapting ? 'disabled' : ''}>${ico('🧠')} 用大模型深度扩写剧本</button>
            <button type="button" class="ghost" data-page="ideas">去灵感库挑爆款题材</button>
          </div>
        </section>`) +
    (res ? readableAdaptationResultHtml(res) : '')
  );
}

function assetManager() {
  const chars = state.novelResult?.assets?.characters || [];
  const allReal = chars.length > 0 && chars.every((c) => c.image && c.imageSource === 'model');
  const approved = !!state.novelResult?.assets?.castingApproved;
  const isPro = state.uiMode === 'pro';
  const epKey = String(Math.max(1, parseInt(state.activeEpisode, 10) || 1));
  const castAllLabel = uiBusy.casting && uiBusy.castingProgressText ? `生成中 ${uiBusy.castingProgressText}…` : '1. 生成全员形象照';

  return (
    head(
      'CASTING & VOICES',
      '角色形象与多语种配音',
      '支持中/英/日/韩/泰母语声线与情绪语调自动匹配；逐张实时生成立绘，跳过生图也可直接合成视频！',
      '▤ 下一步：去微调分镜 →',
      'goto-storyboard',
      false,
      true
    ) +
    episodeTabsHtml() +
    `<datalist id="voice-presets">
      ${VOICE_OPTIONS.map(([v, lbl]) => `<option value="${v}">${lbl}</option>`).join('')}
      <option value="en-US-AriaNeural">英语清冷女声 Aria (en-US)</option>
      <option value="en-US-GuyNeural">英语冷峻男声 Guy (en-US)</option>
      <option value="ja-JP-NanamiNeural">日语动漫女声 Nanami (ja-JP)</option>
      <option value="ja-JP-KeitaNeural">日语青年男声 Keita (ja-JP)</option>
      <option value="ko-KR-SunHiNeural">韩语财阀女主 SunHi (ko-KR)</option>
      <option value="ko-KR-InJoonNeural">韩语深沉男主 InJoon (ko-KR)</option>
      <option value="th-TH-PremwadeeNeural">泰语甜美女主 Premwadee (th-TH)</option>
      <option value="th-TH-NiwatNeural">泰语沉稳男主 Niwat (th-TH)</option>
      <option value="FunAudioLLM/CosyVoice2-0.5B:claire">硅基流动 CosyVoice2 女声 Claire</option>
      <option value="FunAudioLLM/CosyVoice2-0.5B:benjamin">硅基流动 CosyVoice2 低沉男声 Benjamin</option>
    </datalist>

    <section class="section card">
      <div class="section-head">
        <div class="btn-row">
          <button type="button" class="primary small-btn" data-action="save-project" ${uiBusy.savingProject ? 'disabled' : ''}>${ico('💾')} 保存角色与音色</button>
          <button type="button" class="ghost small-btn" data-action="gen-casting-all" ${!!uiBusy.casting || !chars.length ? 'disabled' : ''}>${esc(castAllLabel)}</button>
          <button type="button" class="ghost small-btn" data-action="approve-casting" ${uiBusy.casting || !allReal ? 'disabled' : ''}>${approved ? '✓ 2. 形象已锁定' : '2. 锁定形象（可选）'}</button>
          ${isPro ? `<button type="button" class="ghost small-btn" data-action="gen-views-all" ${uiBusy.casting || !allReal ? 'disabled' : ''}>3. 生成全身三视图（可选）</button>` : ''}
          <button type="button" class="ghost small-btn" data-action="add-char" ${chars.length >= 24 ? 'disabled' : ''}>＋ 新增角色 (${chars.length}/24)</button>
          ${charUndoStack.length ? `<button type="button" class="ghost small-btn" data-action="undo-char">↩ 撤销删角 (${charUndoStack.length})</button>` : ''}
        </div>
        <div class="btn-row" style="gap:0.375rem">
          <label class="check-inline" style="font-size:0.75rem">${ico('🎙')} 旁白/系统声线
            ${
              isPro
                ? `<input list="voice-presets" class="compact-ctrl" data-bind="narratorVoice" aria-label="旁白与系统提示音色" value="${esc(state.narratorVoice || 'fable')}" style="width:10.5rem">`
                : `<select class="compact-ctrl" data-bind="narratorVoice" aria-label="旁白与系统提示音色">
                    ${!VOICE_MAP_LABEL[state.narratorVoice || 'fable'] ? `<option value="${esc(state.narratorVoice)}" selected>自定义声线 (${esc(String(state.narratorVoice).slice(0, 22))})</option>` : ''}
                    ${VOICE_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(state.narratorVoice || 'fable') === v ? 'selected' : ''}>${lbl}</option>`).join('')}
                  </select>`
            }
          </label>
          <button type="button" class="ghost small-btn" data-action="audition-narrator" data-preview-key="narrator_preview" data-preview-label="🔊 试听旁白">${playingPreviewKey === 'narrator_preview' ? '⏹ 停止' : uiBusy.auditioning === 'narrator_preview' ? '⏳ 合成中…' : '🔊 试听旁白'}</button>
        </div>
      </div>

      ${isPro && chars.length
        ? `<div class="form-grid" style="margin-bottom:0.875rem">
            <label>当前整体画风（可一键套用韩漫/国漫/水墨/真人预设）
              <input data-bind="style" value="${esc(state.style || '')}" placeholder="如：精致韩漫厚涂风·高颜值唯美漫剧">
            </label>
            <label>全局防穿帮负向词（Negative Prompt · 拦截现代穿帮与水印）
              <input data-bind="negativePrompt" value="${esc(state.negativePrompt || '')}" placeholder="如：modern clothing, suit, glasses, watermark, text">
            </label>
          </div>`
        : ''}

      ${!chars.length
        ? `<div class="empty" style="text-align:center;padding:1.75rem">当前还没有角色（如纯旁白解说剧目可直接去微调分镜或手动添加角色）。<div class="btn-row" style="justify-content:center;margin-top:0.875rem"><button type="button" class="primary" data-page="novel">先去生成剧本提取角色 →</button><button type="button" class="ghost" data-action="add-char">＋ 手动新增角色</button></div></div>`
        : `<div class="asset-manager-grid">
            ${chars
              .map((c, idx) => {
                const cid = c.characterId || `char_00${idx + 1}`;
                const busyThis = uiBusy.casting.endsWith(`:${cid}`) || uiBusy.casting.endsWith(':all');
                const hist = c.history || [];
                const imgBust = state.novelResult?.assetsUpdatedAt || state.novelResult?.updatedAt || 1;
                const fullImgUrl = c.image ? mediaUrl(c.image, imgBust) : '';
                const thumbImgUrl = c.image ? mediaThumbUrl(c.image, imgBust) : '';
                const epOutfitVal = (c.episodeOutfits && c.episodeOutfits[epKey]) || '';
                const charNameSafe = c.name || `角色${idx + 1}`;
                return `<article class="character-card" aria-label="角色卡片：${esc(charNameSafe)}">
                  <h3 class="sr-only">${esc(charNameSafe)}（${esc(c.role || '角色')}）</h3>
                  <div class="char-card-upper">
                    <div class="char-portrait-col">
                      <div class="asset-main" ${fullImgUrl ? `tabindex="0" role="button" aria-label="放大查看 ${esc(charNameSafe)} 形象图" data-lb-id="char_${esc(cid)}_main" data-lightbox-url="${esc(fullImgUrl)}" data-lightbox-title="${esc(charNameSafe)} · 角色立绘"` : ''}>
                        ${thumbImgUrl ? `<img src="${esc(thumbImgUrl)}" alt="${esc(charNameSafe)}角色立绘" loading="lazy" decoding="async">` : '<div class="asset-empty" style="padding:0.5rem;font-size:0.75rem">待生成立绘<br>支持上传参考</div>'}
                      </div>
                    </div>
                    <div style="display:grid;gap:0.5rem;min-width:0">
                      <div class="form-grid" style="gap:0.5rem">
                        <label>角色姓名<input aria-label="${esc(charNameSafe)} 姓名" data-char-idx="${idx}" data-char-k="name" value="${esc(c.name || '')}"></label>
                        <label>身份定位<input aria-label="${esc(charNameSafe)} 身份定位" data-char-idx="${idx}" data-char-k="role" value="${esc(c.role || '')}"></label>
                      </div>
                      <div style="display:grid;grid-template-columns:1fr auto;gap:0.5rem;align-items:end">
                        <label>配音音色${isPro ? '（支持多语种 Voice ID）' : ''}
                          ${isPro
                            ? `<input list="voice-presets" aria-label="${esc(charNameSafe)} 配音音色" data-char-idx="${idx}" data-char-k="voice" value="${esc(c.voice || 'alloy')}">`
                            : `<select aria-label="${esc(charNameSafe)} 配音音色" data-char-idx="${idx}" data-char-k="voice">
                                ${c.voice && !VOICE_MAP_LABEL[c.voice] ? `<option value="${esc(c.voice)}" selected>自定义克隆声线 (${esc(String(c.voice).slice(0, 20))})</option>` : ''}
                                ${VOICE_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(c.voice || 'alloy') === v ? 'selected' : ''}>${lbl}</option>`).join('')}
                              </select>`}
                        </label>
                        <button type="button" class="ghost small-btn" style="height:2.375rem" data-action="audition-char" data-char-idx="${idx}" data-preview-key="char_${idx}" data-preview-label="🔊 试听" aria-label="试听角色 ${esc(charNameSafe)} 配音">${playingPreviewKey === `char_${idx}` ? '⏹ 停止' : uiBusy.auditioning === `char_${idx}` ? '⏳ 合成中…' : '🔊 试听'}</button>
                      </div>
                      <label>主服装与外貌锚点（保存后联动全剧关联分镜，不误删其他集素材）
                        <textarea aria-label="${esc(charNameSafe)} 主服装与外貌描述" data-char-idx="${idx}" data-char-k="appearance" rows="2">${esc(c.appearance || '')}</textarea>
                      </label>
                    </div>
                  </div>

                  ${hist.length > 1
                    ? `<div class="hist-row">历史定妆：${hist
                        .map((h, hi) => {
                          const isCurrent = h.url === c.image;
                          return `<button type="button" class="ghost small-btn ${isCurrent ? 'hist-chip-active' : ''}" data-action="use-char-hist" data-cid="${esc(cid)}" data-hi="${hi}" aria-label="切换 ${esc(charNameSafe)} 历史定妆 #${hist.length - hi}">${isCurrent ? '✓ 使用中' : `#${hist.length - hi}`}</button>`;
                        })
                        .join('')}</div>`
                    : ''}

                  ${c.viewsStale ? '<div class="badge warn" style="justify-self:start">⚠️ 主立绘或外貌已更新，建议重新生成三视图对齐服饰</div>' : ''}

                  ${isPro || (c.views && (c.views.front || c.views.side))
                    ? `<div class="view-grid">
                        ${[
                          ['front', '正面全身'],
                          ['side', '侧面全身'],
                          ['back', '背面全身'],
                        ]
                          .map(([k, label]) => {
                            const vu = c.views && c.views[k];
                            return `<div class="view-cell">
                              <span>${label}</span>
                              ${vu ? `<img src="${esc(mediaThumbUrl(vu, imgBust))}" alt="${esc(charNameSafe)} ${label}" loading="lazy" decoding="async" tabindex="0" role="button" data-lb-id="char_${esc(cid)}_${k}" data-lightbox-url="${esc(mediaUrl(vu, imgBust))}" data-lightbox-title="${esc(charNameSafe)} · ${label}">` : '<div class="asset-empty small">待生成</div>'}
                            </div>`;
                          })
                          .join('')}
                      </div>`
                    : ''}

                  ${isPro
                    ? `<div class="form-grid" style="gap:0.5rem;align-items:end">
                        <label>角色固定 Seed<input type="number" aria-label="${esc(charNameSafe)} 固定 Seed" data-char-idx="${idx}" data-char-k="seed" value="${esc(c.seed || 1000001)}"></label>
                        <label>第 ${epKey} 集专属换装（留空沿用主装）<input aria-label="${esc(charNameSafe)} 第 ${epKey} 集专属换装" data-char-outfit-idx="${idx}" data-ep="${epKey}" value="${esc(epOutfitVal)}" placeholder="如：夜行黑衣 / 大婚红袍"></label>
                      </div>
                      <label class="check-inline"><input type="checkbox" data-char-idx="${idx}" data-char-k="lockSeed" ${c.lockSeed ? 'checked' : ''}> 🔒 锁脸微调（保持五官发色一致）</label>
                      <details class="tech-fold">
                        <summary>自定义定妆 Prompt ${c.customPrompt ? '（● 已手动锁定）' : ''}</summary>
                        <textarea aria-label="${esc(charNameSafe)} 自定义定妆 Prompt" data-char-idx="${idx}" data-char-k="prompt" rows="2" style="margin-top:0.375rem;font-size:0.75rem">${esc(c.prompt || '')}</textarea>
                        ${c.customPrompt ? `<button type="button" class="ghost small-btn" style="margin-top:0.35rem" data-action="reset-char-prompt" data-char-idx="${idx}">↺ 恢复画风自动联动 Prompt</button>` : ''}
                      </details>`
                    : ''}

                  <div class="btn-row" style="margin-top:auto;padding-top:0.25rem">
                    <button type="button" class="primary small-btn" data-action="gen-casting-one" data-cid="${esc(cid)}" aria-label="生成 ${esc(charNameSafe)} 形象照" ${busyThis ? 'disabled' : ''}>${ico('🎲')} ${c.image ? '换一张形象' : '生成形象照'}</button>
                    <label class="ghost small-btn file-btn-label" style="cursor:pointer;margin:0">
                      ${ico('📤')} 上传参考图
                      <input type="file" accept="image/*" class="sr-only" aria-label="上传 ${esc(charNameSafe)} 参考形象图" data-upload-char="${esc(cid)}">
                    </label>
                    ${isPro ? `<button type="button" class="ghost small-btn" data-action="gen-views-one" data-cid="${esc(cid)}" aria-label="生成 ${esc(charNameSafe)} 全身三视图" ${busyThis || c.imageSource !== 'model' ? 'disabled' : ''}>${ico('📐')} 三视图</button>` : ''}
                    ${chars.length > 1 ? `<button type="button" class="danger-btn small-btn" data-action="del-char" data-char-idx="${idx}" aria-label="删除角色 ${esc(charNameSafe)}">删除</button>` : ''}
                  </div>
                </article>`;
              })
              .join('')}
          </div>`}
    </section>`
  );
}

function getFilteredStoryboardEntries(shots) {
  const spkF = (state.sbFilterSpeaker || '').trim();
  const stF = (state.sbFilterStatus || '').trim();
  const q = (state.sbSearchQuery || '').trim().toLowerCase();
  return shots
    .map((shot, origIdx) => ({ shot, origIdx }))
    .filter(({ shot }) => {
      if (spkF) {
        if (spkF === '__empty__' && (shot.line || '').trim()) return false;
        if (spkF !== '__empty__' && shot.speaker !== spkF) return false;
      }
      if (stF) {
        const isDone = shot.status === '已完成' || !!shot.image;
        const isOver = estimateSpokenSec(shot.line, shot.speed).sec > (+shot.duration || 4) + 0.35;
        if (stF === 'done' && !isDone) return false;
        if (stF === 'pending' && isDone) return false;
        if (stF === 'overpace' && !isOver) return false;
      }
      if (q) {
        const hay = `${shot.id} ${shot.scene} ${shot.speaker} ${shot.action} ${shot.line}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
}

function storyboard() {
  const shots = state.shots || [];
  const planned = totalPlannedSeconds();
  const target = +state.targetDuration || 60;
  const diff = Math.round((planned - target) * 10) / 10;
  const chars = state.novelResult?.assets?.characters || state.novelResult?.storyBible?.characters || [];
  const charNames = chars.map((c) => c.name).filter(Boolean);
  const extraShotSpeakers = Array.from(
    new Set(
      shots
        .map((s) => (s.speaker || '').trim())
        .filter((sp) => sp && sp !== '旁白' && sp !== '系统提示' && !charNames.includes(sp))
    )
  );
  const allSpeakerChoices = [...charNames, ...extraShotSpeakers];
  const isPro = state.uiMode === 'pro';
  const isMobile = window.innerWidth <= 760;
  const overCount = shots.filter((s) => estimateSpokenSec(s.line, s.speed).sec > (+s.duration || 4) + 0.35).length;
  const silentLongCount = shots.filter((s) => !(s.line || '').trim() && (+s.duration || 4) > 2.0).length;
  const filteredEntries = getFilteredStoryboardEntries(shots);
  const hasActiveFilter = !!(state.sbFilterSpeaker || state.sbFilterStatus || (state.sbSearchQuery || '').trim());
  const selCount = shots.filter((s) => selectedShotUids.has(s.uid)).length;

  return (
    head(
      `STORYBOARD · 第 ${Math.max(1, parseInt(state.activeEpisode, 10) || 1)} 集`,
      '分镜台词与镜头调度',
      '支持中/英/日/韩语速测算、景别与转场拆分、批量多选操作与 Ctrl+Z / Ctrl+Y 撤销重做。',
      '🎬 下一步：去合成视频 →',
      'goto-assets',
      false,
      true
    ) +
    episodeTabsHtml() +
    `<div class="storyboard-sticky-wrap">
      <div class="storyboard-toolbar">
        <div class="btn-row" style="gap:0.375rem">
          <strong id="sb-total-stat">共 ${shots.length} 镜 · 累计 ${planned}s</strong>
          <span id="sb-diff-badge" class="badge ${Math.abs(diff) > 12 ? 'warn' : 'ok'}">目标 ${target}s（${diff === 0 ? '✓ 刚好对齐' : diff > 0 ? `⚠️ 超 ${diff}s` : `● 少 ${Math.abs(diff)}s`}）</span>
          <span id="sb-sync-badge" class="badge ${state.dirtyShots ? 'warn' : 'ok'}">${state.dirtyShots ? '● 正在自动同步…' : '✓ 已自动同步'}</span>
        </div>
        <div class="btn-row" style="gap:0.375rem">
          <button type="button" class="primary small-btn" data-action="save-project" ${uiBusy.savingProject ? 'disabled' : ''}>${ico('💾')} 保存</button>
          <button type="button" class="ghost small-btn" data-action="add-shot-end">＋ 加镜</button>
          ${shotUndoStack.length ? `<button type="button" class="ghost small-btn" data-action="undo-shot" title="Ctrl+Z">↩ 撤销 (${shotUndoStack.length})</button>` : ''}
          ${shotRedoStack.length ? `<button type="button" class="ghost small-btn" data-action="redo-shot" title="Ctrl+Y">↪ 重做 (${shotRedoStack.length})</button>` : ''}
          ${isMobile ? `<button type="button" class="ghost small-btn" data-action="toggle-mobile-sb-tools" aria-expanded="${!!state.mobileToolsOpen}">${state.mobileToolsOpen ? '收起 ▴' : '筛选/更多 ▾'}</button>` : ''}
          ${!isMobile && overCount > 0 ? `<button type="button" class="soft-primary small-btn" data-action="fit-all-overpace">${ico('⚡')} 适配超长词 (${overCount}镜)</button>` : ''}
          ${!isMobile && silentLongCount > 0 && isPro ? `<button type="button" class="ghost small-btn" data-action="fast-cut-empty">✂️ 空镜快切 1.5s</button>` : ''}
          ${!isMobile && isPro ? `<button type="button" class="ghost small-btn" data-action="toggle-sb-view">${state.storyboardView === 'table' ? '🗂 卡片视图' : '📋 紧凑表格'}</button>` : ''}
          ${!isMobile ? `<button type="button" class="ghost small-btn" data-action="generate-shots" ${uiBusy.generatingShots ? 'disabled' : ''}>${ico('🔄')} 按原稿重排</button>` : ''}
        </div>
      </div>

      ${(!isMobile || state.mobileToolsOpen)
        ? `<div class="sb-filter-bar" style="display:flex;flex-wrap:wrap;gap:0.4rem;align-items:center;margin-top:0.4rem">
            <select class="compact-ctrl" data-sb-filter="speaker" aria-label="按说话角色筛选镜头">
              <option value="">全部角色 (${shots.length})</option>
              <option value="__empty__" ${state.sbFilterSpeaker === '__empty__' ? 'selected' : ''}>纯动作/空镜</option>
              <option value="旁白" ${state.sbFilterSpeaker === '旁白' ? 'selected' : ''}>旁白</option>
              <option value="系统提示" ${state.sbFilterSpeaker === '系统提示' ? 'selected' : ''}>系统提示</option>
              ${allSpeakerChoices.map((nm) => `<option value="${esc(nm)}" ${state.sbFilterSpeaker === nm ? 'selected' : ''}>${esc(nm)}</option>`).join('')}
            </select>
            <select class="compact-ctrl" data-sb-filter="status" aria-label="按镜头状态筛选">
              <option value="">全部状态</option>
              <option value="overpace" ${state.sbFilterStatus === 'overpace' ? 'selected' : ''}>⚠️ 语速偏紧 (${overCount})</option>
              <option value="pending" ${state.sbFilterStatus === 'pending' ? 'selected' : ''}>● 待生成画面</option>
              <option value="done" ${state.sbFilterStatus === 'done' ? 'selected' : ''}>✓ 已出图镜头</option>
            </select>
            <input id="sb-search-input" class="compact-search" aria-label="搜索分镜台词或动作" value="${esc(state.sbSearchQuery || '')}" placeholder="🔍 搜台词/动作/场景…">
            ${hasActiveFilter ? `<button type="button" class="ghost small-btn" data-action="clear-sb-filter">✕ 清除筛选 (${filteredEntries.length}/${shots.length})</button>` : ''}
            <label class="check-inline" style="font-size:0.75rem;margin-left:auto">全局语速
              <select class="compact-ctrl" data-opt="speechSpeed" aria-label="分镜测算全局语速">
                ${[
                  [0.9, '0.90x'],
                  [1.0, '1.00x'],
                  [1.08, '1.08x'],
                  [1.18, '1.18x'],
                  [1.28, '1.28x'],
                ]
                  .map(([v, lbl]) => `<option value="${v}" ${Math.abs((+state.speechSpeed || 1.08) - v) < 0.03 ? 'selected' : ''}>${lbl}</option>`)
                  .join('')}
              </select>
            </label>
            ${isPro ? `<button type="button" class="ghost small-btn" data-action="sb-select-all">${selCount === filteredEntries.length && filteredEntries.length > 0 ? '取消全选' : `☑ 批量多选 (${selCount})`}</button>` : ''}
            ${isMobile && overCount > 0 ? `<button type="button" class="soft-primary small-btn" data-action="fit-all-overpace">⚡ 适配超长词 (${overCount})</button>` : ''}
            ${isMobile ? `<button type="button" class="ghost small-btn" data-action="generate-shots">🔄 按原稿重排</button>` : ''}
          </div>`
        : ''}

      ${selCount > 0
        ? `<div class="sb-batch-bar" style="display:flex;flex-wrap:wrap;gap:0.4rem;align-items:center;margin-top:0.4rem;padding:0.45rem 0.65rem;background:#10233f;border:1px solid #2b4c7e;border-radius:0.5rem">
            <strong style="font-size:0.8rem">已选 ${selCount} 镜：</strong>
            <button type="button" class="ghost small-btn" data-action="batch-shot-dur" data-sec="2.0">统一设为 2.0s</button>
            <button type="button" class="ghost small-btn" data-action="batch-shot-dur" data-sec="3.5">统一设为 3.5s</button>
            <select data-batch-apply="sfx" aria-label="批量设置选中镜头音效" style="width:auto;min-height:2rem;padding:0.15rem 0.45rem;font-size:0.75rem">
              <option value="">批量设卡点音效…</option>
              ${SFX_OPTIONS.map(([v, lbl]) => `<option value="${v}">${lbl}</option>`).join('')}
            </select>
            <select data-batch-apply="transition" aria-label="批量设置选中镜头转场" style="width:auto;min-height:2rem;padding:0.15rem 0.45rem;font-size:0.75rem">
              <option value="">批量设转场…</option>
              ${TRANSITION_OPTIONS.map(([v, lbl]) => `<option value="${v}">${lbl}</option>`).join('')}
            </select>
            <button type="button" class="ghost small-btn" data-action="sb-clear-sel">取消选择</button>
            ${selCount < shots.length ? `<button type="button" class="danger-btn small-btn" data-action="batch-shot-del">批量删除 (${selCount})</button>` : ''}
          </div>`
        : ''}

      ${shots.length > 3 && !isMobile
        ? `<div class="jump-strip scroll-fade-x" aria-label="快速定位镜头">
            ${shots
              .map((s, i) => {
                const over = estimateSpokenSec(s.line, s.speed).sec > (+s.duration || 4) + 0.35;
                const isCur = state.expandedShotIdx === i;
                return `<button type="button" class="jump-chip ${over ? 'warn' : ''} ${isCur ? 'active' : ''}" data-action="jump-shot" data-idx="${i}">#${esc(s.id)}${over ? ' ⚠️' : ''}</button>`;
              })
              .join('')}
          </div>`
        : ''}
    </div>

    ${!filteredEntries.length
      ? `<div class="card empty" style="text-align:center;padding:1.75rem;margin-top:0.75rem">未找到符合筛选条件的镜头。<div class="btn-row" style="justify-content:center;margin-top:0.65rem"><button type="button" class="ghost small-btn" data-action="clear-sb-filter">清除筛选恢复全部镜头</button></div></div>`
      : !isMobile && isPro && state.storyboardView === 'table'
      ? `<div class="compact-table-wrap scroll-fade-x">
          <table class="compact-table">
            <thead>
              <tr>
                <th scope="col">镜号</th>
                <th scope="col">场景地点 / 景别</th>
                <th scope="col">运镜 / 转场 / 音效</th>
                <th scope="col">时长(s)</th>
                <th scope="col">说话人 / 类型</th>
                <th scope="col">画面动作</th>
                <th scope="col">台词与节奏监测</th>
                <th scope="col">导演操作</th>
              </tr>
            </thead>
            <tbody>
              ${filteredEntries
                .map(({ shot: s, origIdx: i }) => {
                  const paceInfo = renderPaceHintInner(s, i);
                  const { loc: scLoc, size: scSize } = splitSceneLocAndSize(s.scene);
                  const sizeOpts = SHOT_SIZE_OPTIONS.includes(scSize) ? SHOT_SIZE_OPTIONS : [scSize, ...SHOT_SIZE_OPTIONS];
                  return `<tr id="shot-anchor-${i}">
                    <td>
                      <label class="check-inline" style="gap:0.35rem">
                        <input type="checkbox" data-shot-sel="${esc(s.uid)}" aria-label="勾选镜头 #${esc(s.id)}" ${selectedShotUids.has(s.uid) ? 'checked' : ''}>
                        <strong>#${esc(s.id)}</strong>
                      </label>
                    </td>
                    <td style="min-width:8.5rem">
                      <input aria-label="镜头 #${esc(s.id)} 场景地点" data-shot-i="${i}" data-shot-k="sceneLoc" value="${esc(scLoc)}" style="margin-bottom:0.25rem">
                      <select aria-label="镜头 #${esc(s.id)} 景别" data-shot-i="${i}" data-shot-k="sceneSize">
                        ${sizeOpts.map((sz) => `<option value="${esc(sz)}" ${scSize === sz ? 'selected' : ''}>${esc(sz)}</option>`).join('')}
                      </select>
                    </td>
                    <td style="min-width:8.5rem">
                      <select aria-label="镜头 #${esc(s.id)} 运镜方式" data-shot-i="${i}" data-shot-k="camera" style="margin-bottom:0.25rem">${CAMERA_OPTIONS.map((cam) => `<option value="${esc(cam)}" ${(s.camera || '缓慢推近') === cam ? 'selected' : ''}>${esc(cam)}</option>`).join('')}</select>
                      <select aria-label="镜头 #${esc(s.id)} 视觉转场" data-shot-i="${i}" data-shot-k="transition" style="margin-bottom:0.25rem">${TRANSITION_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(s.transition || 'cut') === v ? 'selected' : ''}>${lbl}</option>`).join('')}</select>
                      <select aria-label="镜头 #${esc(s.id)} 卡点音效" data-shot-i="${i}" data-shot-k="sfx">${SFX_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(s.sfx || 'none') === v ? 'selected' : ''}>${lbl}</option>`).join('')}</select>
                    </td>
                    <td style="width:6.2rem">
                      <input type="number" min="0.5" max="60" step="0.5" aria-label="镜头 #${esc(s.id)} 时长秒数" data-shot-i="${i}" data-shot-k="duration" value="${esc(s.duration || 4)}" style="margin-bottom:0.2rem">
                      <input type="number" min="0.7" max="1.6" step="0.05" aria-label="镜头 #${esc(s.id)} 语速倍率" data-shot-i="${i}" data-shot-k="speed" value="${esc(s.speed || '')}" placeholder="语速x" style="margin-bottom:0.2rem">
                      <input type="number" min="0" max="3" step="0.1" aria-label="镜头 #${esc(s.id)} 句尾留白" data-shot-i="${i}" data-shot-k="padAfter" value="${esc((s.pauseAfter ?? s.padAfter) || '')}" placeholder="留白s">
                    </td>
                    <td style="min-width:8rem">
                      <select aria-label="镜头 #${esc(s.id)} 说话角色" data-shot-i="${i}" data-shot-k="speaker" style="margin-bottom:0.25rem">
                        <option value="">（自动/无）</option>
                        <option value="旁白" ${s.speaker === '旁白' ? 'selected' : ''}>旁白</option>
                        <option value="系统提示" ${s.speaker === '系统提示' ? 'selected' : ''}>系统提示</option>
                        ${allSpeakerChoices.map((nm) => `<option value="${esc(nm)}" ${s.speaker === nm ? 'selected' : ''}>${esc(nm)}</option>`).join('')}
                      </select>
                      <select aria-label="镜头 #${esc(s.id)} 台词类型" data-shot-i="${i}" data-shot-k="lineType">
                        ${LINE_TYPE_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(s.lineType || 'dialogue') === v ? 'selected' : ''}>${lbl}</option>`).join('')}
                      </select>
                    </td>
                    <td style="min-width:11rem"><textarea rows="2" aria-label="镜头 #${esc(s.id)} 画面动作" data-shot-i="${i}" data-shot-k="action">${esc(s.action || '')}</textarea></td>
                    <td style="min-width:13.5rem">
                      <textarea rows="2" aria-label="镜头 #${esc(s.id)} 台词" data-shot-i="${i}" data-shot-k="line">${esc(s.line || '')}</textarea>
                      <div class="pace-hint ${paceInfo.overPace ? 'over' : ''}" data-pace-box="${i}" style="margin-top:0.25rem">${paceInfo.html}</div>
                    </td>
                    <td style="white-space:nowrap">
                      <div class="btn-row" style="gap:0.25rem">
                        <button type="button" class="ghost small-btn" data-action="redraw-shot" data-sid="${esc(s.id)}" aria-label="重绘镜头 #${esc(s.id)}" ${uiBusy.redrawingShot === s.id ? 'disabled' : ''}>${ico('🎲')}重绘</button>
                        <button type="button" class="ghost small-btn" data-action="shot-insert-above" data-idx="${i}" aria-label="在镜头 #${esc(s.id)} 上方插镜">＋上插</button>
                        <button type="button" class="ghost small-btn" data-action="shot-insert-below" data-idx="${i}" aria-label="在镜头 #${esc(s.id)} 下方插入对手特写">＋特写</button>
                        <button type="button" class="ghost small-btn" data-action="shot-dup" data-idx="${i}" aria-label="复制镜头 #${esc(s.id)}">复制</button>
                        <button type="button" class="ghost small-btn" data-action="shot-up" data-idx="${i}" aria-label="上移镜头 #${esc(s.id)}" ${i === 0 ? 'disabled' : ''}>↑</button>
                        <button type="button" class="ghost small-btn" data-action="shot-down" data-idx="${i}" aria-label="下移镜头 #${esc(s.id)}" ${i === shots.length - 1 ? 'disabled' : ''}>↓</button>
                        ${shots.length > 1 ? `<button type="button" class="danger-btn small-btn" data-action="shot-del" data-idx="${i}" aria-label="删除镜头 #${esc(s.id)}">删</button>` : ''}
                      </div>
                    </td>
                  </tr>`;
                })
                .join('')}
            </tbody>
          </table>
        </div>`
      : `<section class="shot-cards">
          ${filteredEntries
            .map(({ shot: s, origIdx: i }) => {
              const paceInfo = renderPaceHintInner(s, i);
              const sBust = s._bust || state.novelResult?.updatedAt || 1;
              const thumbUrl = s.image ? mediaThumbUrl(s.image, sBust) : '';
              const collapsed = isMobile && state.expandedShotIdx !== i && shots.length > 2;
              const { loc: scLoc, size: scSize } = splitSceneLocAndSize(s.scene);
              const sizeOpts = SHOT_SIZE_OPTIONS.includes(scSize) ? SHOT_SIZE_OPTIONS : [scSize, ...SHOT_SIZE_OPTIONS];
              const statusDone = s.status === '已完成' || !!s.image;

              if (collapsed) {
                return `<article id="shot-anchor-${i}" class="shot-card collapsed" data-action="expand-shot" data-idx="${i}">
                  <h3 class="sr-only">镜头 #${esc(s.id)} ${esc(s.scene || '')}</h3>
                  <div class="shot-mini-bar">${thumbUrl ? `<img src="${esc(thumbUrl)}" alt="" loading="lazy" decoding="async">` : `#${esc(s.id)}`}</div>
                  <div style="min-width:0">
                    <div><strong>#${esc(s.id)} ${esc(s.scene || '')}</strong> · <span class="muted">${esc(s.duration || 4)}s ${paceInfo.overPace ? '⚠️超长' : ''}</span></div>
                    <div class="muted" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(s.line || s.action || '')}</div>
                  </div>
                  <button type="button" class="ghost small-btn" data-action="expand-shot" data-idx="${i}" aria-label="展开编辑镜头 #${esc(s.id)}">编辑 ▾</button>
                </article>`;
              }

              return `<article id="shot-anchor-${i}" class="shot-card" aria-label="镜头 #${esc(s.id)}">
                <h3 class="sr-only">镜头 #${esc(s.id)} · ${esc(s.scene || '现场')}</h3>
                <div class="shot-card-media-col">
                  <div class="shot-thumb-box" tabindex="0" role="button" aria-label="放大预览镜头 #${esc(s.id)}" data-shot-lightbox="${i}">
                    ${thumbUrl ? `<img src="${esc(thumbUrl)}" alt="镜头 #${esc(s.id)} 缩略图" loading="lazy" decoding="async">` : `<span>SHOT ${esc(s.id)}<br>待出图</span>`}
                    <span class="shot-thumb-tag">${s.imageSource === 'model' ? '✓ AI剧照' : s.imageSource === 'local' ? '● 分镜卡' : '点击放大'}</span>
                  </div>
                  <button type="button" class="ghost small-btn" style="width:100%;margin-top:0.35rem" data-action="redraw-shot" data-sid="${esc(s.id)}" aria-label="重绘镜头 #${esc(s.id)} 画面" ${uiBusy.redrawingShot === s.id ? 'disabled' : ''}>${uiBusy.redrawingShot === s.id ? '重绘中…' : '🎲 重绘画面'}</button>
                </div>

                <div class="shot-body">
                  <div class="shot-head">
                    <div class="btn-row" style="gap:0.35rem">
                      ${isPro ? `<input type="checkbox" data-shot-sel="${esc(s.uid)}" aria-label="勾选镜头 #${esc(s.id)}" ${selectedShotUids.has(s.uid) ? 'checked' : ''}>` : ''}
                      <strong>#${esc(s.id)}</strong>
                      <span class="badge ${statusDone ? 'ok' : ''}">${statusDone ? '✓ 已完成' : `● ${esc(s.status || '待生成')}`}</span>
                      ${s.videoSource === 'i2v' || String(s.clip || '').includes('_i2v_') ? (s.videoBackend === 'local-cinematic-motion' ? '<span class="badge">🎞️ 免Key超采样动态</span>' : '<span class="badge i2v">✨ 真I2V动态</span>') : ''}
                      ${!isMobile ? ((s.presentCharacters || []).length ? `<span class="muted">入画：${esc(s.presentCharacters.join('、'))}</span>` : '<span class="muted">空镜/道具特写</span>') : ''}
                      ${s.renderedDuration && Math.abs(s.renderedDuration - (+s.duration || 4)) > 0.6 ? `<span class="badge warn">⚠️ 配音撑展至 ${esc(s.renderedDuration)}s</span>` : ''}
                    </div>
                    ${!isMobile
                      ? `<div class="btn-row" style="gap:0.35rem">
                          <button type="button" class="ghost small-btn" data-action="shot-insert-above" data-idx="${i}" aria-label="在镜头 #${esc(s.id)} 上方插镜">＋上插</button>
                          <button type="button" class="ghost small-btn" data-action="shot-insert-below" data-idx="${i}" aria-label="在镜头 #${esc(s.id)} 下方插入对手反应特写">＋对手特写</button>
                          <button type="button" class="ghost small-btn" data-action="shot-up" data-idx="${i}" aria-label="上移镜头 #${esc(s.id)}" ${i === 0 ? 'disabled' : ''}>↑</button>
                          <button type="button" class="ghost small-btn" data-action="shot-down" data-idx="${i}" aria-label="下移镜头 #${esc(s.id)}" ${i === shots.length - 1 ? 'disabled' : ''}>↓</button>
                          ${isPro && shots.length > 2
                            ? `<select data-shot-move="${i}" aria-label="将镜头 #${esc(s.id)} 移动至指定镜号" style="width:auto;min-height:2rem;padding:0.15rem 0.35rem;font-size:0.75rem">
                                <option value="${i}">移至…</option>
                                ${shots.map((tShot, ti) => `<option value="${ti}" ${ti === i ? 'disabled' : ''}>#${esc(tShot.id)}</option>`).join('')}
                              </select>`
                            : ''}
                          <button type="button" class="ghost small-btn" data-action="shot-dup" data-idx="${i}" aria-label="复制镜头 #${esc(s.id)}">复制</button>
                          ${shots.length > 1 ? `<button type="button" class="danger-btn small-btn" data-action="shot-del" data-idx="${i}" aria-label="删除镜头 #${esc(s.id)}">删除</button>` : ''}
                        </div>`
                      : ''}
                  </div>

                  ${isMobile
                    ? `<div class="shot-fields-mid">
                        <div>
                          <label>💬 角色台词 / 内心独白
                            <textarea aria-label="镜头 #${esc(s.id)} 台词" data-shot-i="${i}" data-shot-k="line" rows="2" placeholder="直接填台词，或 角色名（内心OS）：心声">${esc(s.line || '')}</textarea>
                          </label>
                          <div class="pace-hint ${paceInfo.overPace ? 'over' : ''}" data-pace-box="${i}">${paceInfo.html}</div>
                        </div>
                        <label>△ 画面动作描述<textarea aria-label="镜头 #${esc(s.id)} 画面动作" data-shot-i="${i}" data-shot-k="action" rows="2">${esc(s.action || '')}</textarea></label>
                      </div>`
                    : ''}

                  <div class="shot-fields-top">
                    <label>场景地点<input aria-label="镜头 #${esc(s.id)} 场景地点" data-shot-i="${i}" data-shot-k="sceneLoc" value="${esc(scLoc)}"></label>
                    <label>景别
                      <select aria-label="镜头 #${esc(s.id)} 景别" data-shot-i="${i}" data-shot-k="sceneSize">
                        ${sizeOpts.map((sz) => `<option value="${esc(sz)}" ${scSize === sz ? 'selected' : ''}>${esc(sz)}</option>`).join('')}
                      </select>
                    </label>
                    <label>运镜方式
                      <select aria-label="镜头 #${esc(s.id)} 运镜方式" data-shot-i="${i}" data-shot-k="camera">
                        ${CAMERA_OPTIONS.map((cam) => `<option value="${esc(cam)}" ${(s.camera || '缓慢推近') === cam ? 'selected' : ''}>${esc(cam)}</option>`).join('')}
                      </select>
                    </label>
                    <label>说话角色
                      <select aria-label="镜头 #${esc(s.id)} 说话角色" data-shot-i="${i}" data-shot-k="speaker">
                        <option value="">（自动识别 / 无台词）</option>
                        <option value="旁白" ${s.speaker === '旁白' ? 'selected' : ''}>旁白（画外解说）</option>
                        <option value="系统提示" ${s.speaker === '系统提示' ? 'selected' : ''}>系统提示（规则播报）</option>
                        ${allSpeakerChoices.map((nm) => `<option value="${esc(nm)}" ${s.speaker === nm ? 'selected' : ''}>${esc(nm)}</option>`).join('')}
                      </select>
                    </label>
                    <label>时长 (0.5s)<input type="number" min="0.5" max="60" step="0.5" aria-label="镜头 #${esc(s.id)} 时长秒数" data-shot-i="${i}" data-shot-k="duration" value="${esc(s.duration || 4)}"></label>
                  </div>

                  ${isPro
                    ? `<div class="shot-fields-pro">
                        <label>台词类型（OS带混响与冰蓝花字）
                          <select aria-label="镜头 #${esc(s.id)} 台词类型" data-shot-i="${i}" data-shot-k="lineType">
                            ${LINE_TYPE_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(s.lineType || 'dialogue') === v ? 'selected' : ''}>${lbl}</option>`).join('')}
                          </select>
                        </label>
                        <label>短剧卡点音效（13种实效）
                          <div style="display:grid;grid-template-columns:1fr auto;gap:0.3rem;align-items:center">
                            <select aria-label="镜头 #${esc(s.id)} 卡点音效" data-shot-i="${i}" data-shot-k="sfx">
                              ${SFX_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(s.sfx || 'none') === v ? 'selected' : ''}>${lbl}</option>`).join('')}
                            </select>
                            <button type="button" class="ghost small-btn" style="padding:0.25rem 0.5rem" data-action="audition-sfx" data-idx="${i}" data-preview-key="sfx_${i}" data-preview-label="🔊" title="试听本镜卡点音效" aria-label="试听镜头 #${esc(s.id)} 音效">${playingPreviewKey === `sfx_${i}` ? '⏹' : '🔊'}</button>
                          </div>
                        </label>
                        <label>视觉转场
                          <select aria-label="镜头 #${esc(s.id)} 视觉转场" data-shot-i="${i}" data-shot-k="transition">
                            ${TRANSITION_OPTIONS.map(([v, lbl]) => `<option value="${v}" ${(s.transition || 'cut') === v ? 'selected' : ''}>${lbl}</option>`).join('')}
                          </select>
                        </label>
                        <label>单镜语速 / 留白(s)
                          <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.35rem">
                            <input type="number" min="0.7" max="1.6" step="0.05" aria-label="镜头 #${esc(s.id)} 专属语速倍率" data-shot-i="${i}" data-shot-k="speed" value="${esc(s.speed || '')}" placeholder="${esc(state.speechSpeed || 1.08)}x">
                            <input type="number" min="0" max="3" step="0.1" aria-label="镜头 #${esc(s.id)} 句尾留白秒数" data-shot-i="${i}" data-shot-k="padAfter" value="${esc((s.pauseAfter ?? s.padAfter) || '')}" placeholder="0.2s">
                          </div>
                        </label>
                      </div>`
                    : ''}

                  ${!isMobile
                    ? `<div class="shot-fields-mid">
                        <label>△ 画面动作描述<textarea aria-label="镜头 #${esc(s.id)} 画面动作" data-shot-i="${i}" data-shot-k="action" rows="2">${esc(s.action || '')}</textarea></label>
                        <div>
                          <label>💬 角色台词 / 内心独白（支持括号情绪提示如（怒吼）/（哽咽））
                            <textarea aria-label="镜头 #${esc(s.id)} 台词" data-shot-i="${i}" data-shot-k="line" rows="2" placeholder="直接填台词，或 角色名（内心OS）：心声内容">${esc(s.line || '')}</textarea>
                          </label>
                          <div class="pace-hint ${paceInfo.overPace ? 'over' : ''}" data-pace-box="${i}">
                            ${paceInfo.html}
                          </div>
                        </div>
                      </div>`
                    : ''}

                  ${isPro
                    ? `<details class="tech-fold">
                        <summary>高级：自定义本镜 AI 生图 Prompt ${s.customPrompt ? '（● 已手动锁定）' : ''}</summary>
                        <textarea aria-label="镜头 #${esc(s.id)} 生图 Prompt" data-shot-i="${i}" data-shot-k="imagePrompt" rows="2" style="margin-top:0.375rem;font-size:0.75rem">${esc(s.imagePrompt || '')}</textarea>
                        ${s.customPrompt ? `<button type="button" class="ghost small-btn" style="margin-top:0.35rem" data-action="reset-shot-prompt" data-idx="${i}">↺ 恢复画风与角色自动联动 Prompt</button>` : ''}
                      </details>`
                    : ''}
                  ${isMobile
                    ? `<div class="btn-row" style="gap:0.35rem;padding-top:0.25rem;border-top:1px solid var(--line-soft)">
                        <button type="button" class="ghost small-btn" data-action="shot-insert-above" data-idx="${i}" aria-label="在镜头 #${esc(s.id)} 上方插镜">＋上插</button>
                        <button type="button" class="ghost small-btn" data-action="shot-insert-below" data-idx="${i}" aria-label="在镜头 #${esc(s.id)} 下方插入对手反应特写">＋特写</button>
                        <button type="button" class="ghost small-btn" data-action="shot-up" data-idx="${i}" aria-label="上移镜头 #${esc(s.id)}" ${i === 0 ? 'disabled' : ''}>↑</button>
                        <button type="button" class="ghost small-btn" data-action="shot-down" data-idx="${i}" aria-label="下移镜头 #${esc(s.id)}" ${i === shots.length - 1 ? 'disabled' : ''}>↓</button>
                        <button type="button" class="ghost small-btn" data-action="shot-dup" data-idx="${i}" aria-label="复制镜头 #${esc(s.id)}">复制</button>
                        ${shots.length > 1 ? `<button type="button" class="danger-btn small-btn" data-action="shot-del" data-idx="${i}" aria-label="删除镜头 #${esc(s.id)}">删</button>` : ''}
                      </div>`
                    : ''}
                </div>
              </article>`;
            })
            .join('')}
        </section>`}`
  );
}

function assets() {
  const { job: activeJob, render: rec } = currentEpisodeRender();
  const job = activeJob || {};
  const running = job.status === 'running';
  const doneOk = job.status === 'success' || !!rec?.output;
  const stage = job.stage || '';
  const imageDone = ['audio', 'clips', 'render', 'done'].includes(stage) || doneOk;
  const audioDone = ['clips', 'render', 'done'].includes(stage) || doneOk;
  const videoDone = ['render', 'done'].includes(stage) || doneOk;
  const shots = state.shots || [];

  return (
    head(
      `PRODUCTION · 第 ${state.activeEpisode || 1} 集`,
      '合成竖屏成片与多集交付',
      '可先点「⚡ 15秒分镜排练样片」核对配音节奏，或点「✨ 前3镜 AI 试片」验画风，满意后导出成片、封面与剪映草稿包。',
      running ? '⏹ 停止当前合成' : '',
      running ? 'cancel-job' : ''
    ) +
    episodeTabsHtml() +
    episodeBatchMatrixHtml() +
    `<section class="section card">
      <div class="section-head">
        <h3>自动化合成进度</h3>
        <span class="muted">${running ? '● 后台正在合成中（可自由切页改稿，绝不丢焦点）' : doneOk ? '✓ 本集成片与封面已生成' : '○ 等待启动'}</span>
      </div>
      <div class="pipeline-assets">
        <div class="asset-step done"><b>✓ 01 分镜脚本</b><span>${shots.length} 镜 · 计划 ${totalPlannedSeconds()}s</span></div>
        <div class="asset-step ${imageDone ? 'done' : ''} ${stage === 'images' && running ? 'current' : ''}" data-pipe-step="images"><b>${imageDone ? '✓ ' : ''}02 镜头画面</b><span>${imageDone ? '画面就绪' : '分镜卡 / AI剧照'}</span></div>
        <div class="asset-step ${audioDone ? 'done' : ''} ${stage === 'audio' && running ? 'current' : ''}" data-pipe-step="audio"><b>${audioDone ? '✓ ' : ''}03 多语配音</b><span>${audioDone ? '情绪语音就绪' : '多语种多角色声线'}</span></div>
        <div class="asset-step ${videoDone ? 'done' : ''} ${stage === 'clips' && running ? 'current' : ''}" data-pipe-step="clips"><b>${videoDone ? '✓ ' : ''}04 运镜与字幕</b><span>${videoDone ? '30fps 花字就绪' : '防遮挡跳字与转场'}</span></div>
        <div class="asset-step ${doneOk ? 'done' : ''} ${stage === 'render' && running ? 'current' : ''}" data-pipe-step="render"><b>${doneOk ? '✓ ' : ''}05 配乐与封面</b><span>${doneOk ? '-14 LUFS 成片+海报' : '无缝配乐与竖版海报'}</span></div>
      </div>
    </section>` +
    autopilotLivePanelHtml() +
    `<section class="section card">
      <div class="section-head">
        <h3>${ico('🎞️')} 逐镜画面与配音审阅（点击缩略图可按 ← / → 键快速拉片）</h3>
        <button type="button" class="ghost small-btn" data-page="storyboard">返回分镜微调</button>
      </div>
      <div class="media-shot-list">
        ${shots
          .map((s, idx) => {
            const sBust = s._bust || state.novelResult?.updatedAt || 1;
            const thumb = s.image ? mediaThumbUrl(s.image, sBust) : '';
            const aud = s.audio ? mediaUrl(s.audio, sBust) : '';
            return `<div class="media-shot-row">
              <div class="media-mini-thumb" tabindex="0" role="button" aria-label="放大预览镜头 #${esc(s.id)}" data-shot-lightbox="${idx}">
                ${thumb ? `<img src="${esc(thumb)}" alt="SHOT ${esc(s.id)}" loading="lazy" decoding="async">` : `<span>#${esc(s.id)}</span>`}
              </div>
              <div style="min-width:0">
                <div><strong>SHOT ${esc(s.id)}</strong> · ${esc(s.scene || '')} <span class="muted">（${esc(s.camera || '推近')} · ${esc(s.renderedDuration || s.duration || 4)}s）</span></div>
                <div class="muted" style="margin-top:0.2rem">${esc(s.line || '△ 纯画面动作镜头')}</div>
              </div>
              <div>
                ${aud ? `<audio class="mini-audio" controls preload="none" aria-label="镜头 #${esc(s.id)} 配音试听" src="${esc(aud)}"></audio>` : `<span class="muted">${s.line ? '待合成配音' : '纯配乐铺底'}</span>`}
              </div>
              <div class="btn-row">
                ${s.videoSource === 'i2v' || String(s.clip || '').includes('_i2v_') ? (s.videoBackend === 'local-cinematic-motion' ? '<span class="badge">🎞️ 免Key超采样动态</span>' : '<span class="badge i2v">✨ 真I2V动态</span>') : ''}
                <span class="badge ${s.imageSource === 'model' ? 'ok' : s.imageSource === 'local' ? 'warn' : ''}">${s.imageSource === 'model' ? '✓ AI 真图' : s.imageSource === 'local' ? '● 分镜卡' : esc(s.status || '待生成')}</span>
                ${s.clip ? `<button type="button" class="ghost small-btn" data-shot-clip="${idx}" aria-label="播放镜头 #${esc(s.id)} 运镜分片">▶ 看单镜</button>` : ''}
                <button type="button" class="ghost small-btn" data-action="redraw-shot" data-sid="${esc(s.id)}" aria-label="重绘镜头 #${esc(s.id)}" ${uiBusy.redrawingShot === s.id ? 'disabled' : ''}>${ico('🎲')} 重绘</button>
              </div>
            </div>`;
          })
          .join('')}
      </div>
    </section>`
  );
}

function models() {
  const cfg = state.modelConfigs || {};
  const cardHtml = (id, label, desc, optional = false) => {
    const x = cfg[id] || {};
    const st = modelStateStatus(id);
    const presets = MODEL_PRESETS[id] || [];
    const tStatus = modelTestStatus[id];
    const showPlain = !!keyVisible[id];

    return `<section class="model-card card" data-model-card="${id}">
      <div class="section-head">
        <div><h3>${esc(label)}</h3><span class="muted">${esc(desc)}</span></div>
        <span data-model-badge="${id}" class="badge ${st.code === 'missing_key' ? 'warn' : st.code !== 'empty' ? 'ok' : ''}">${esc(st.label)}</span>
      </div>

      ${presets.length
        ? `<div class="preset-row">
            ${presets
              .map(
                ([pName, pUrl, pMod]) =>
                  `<button type="button" class="preset-chip" data-action="apply-preset" data-cap="${id}" data-url="${esc(pUrl)}" data-mod="${esc(pMod)}">${esc(pName)}</button>`
              )
              .join('')}
          </div>`
        : ''}

      <div class="form-grid">
        <label>服务地址 (Base URL · 支持 /v1、/api/v3、末尾#锁定)<input aria-label="${esc(label)} 服务地址" data-model="${id}" data-field="url" value="${esc(x.url || '')}" placeholder="http://127.0.0.1:9110/v1"></label>
        <label>模型名称<input aria-label="${esc(label)} 模型名称" data-model="${id}" data-field="model" value="${esc(x.model || '')}" placeholder="模型 ID"></label>
      </div>
      <label>API Key（默认仅存会话内存，不上传不写入导出包）
        <div class="secret-wrap">
          <input type="${showPlain ? 'text' : 'password'}" aria-label="${esc(label)} API 密钥" data-secret="${id}" value="${esc(sessionKeys[id] || '')}" placeholder="${isKeylessBase(x.url) ? '本机与内网地址免填 Key' : '输入 sk-... 密钥'}" autocomplete="off">
          <button type="button" class="eye-btn" data-action="toggle-key-vis" data-cap="${id}" aria-label="${showPlain ? '隐藏密钥' : '显示密钥'}">${showPlain ? '隐藏' : '显示'}</button>
        </div>
      </label>
      <div class="btn-row" style="margin-top:auto;justify-content:space-between">
        <button type="button" class="ghost small-btn" data-action="test-model" data-cap="${id}" style="display:${!optional || (x.url && x.model) ? 'inline-flex' : 'none'}" ${uiBusy.testingModel === id ? 'disabled' : ''}>${uiBusy.testingModel === id ? '探测中…' : '⚡ 测试连接（自动验鉴权/模型）'}</button>
        <span class="muted" data-model-opt-hint="${id}" style="display:${optional && !(x.url && x.model) ? 'inline' : 'none'}">留空时使用 2× 超采样运镜（点上方预设可一键开启混合真 I2V）</span>
        ${tStatus ? `<span class="badge ${tStatus.ok ? 'ok' : 'warn'}">${esc(tStatus.text)}</span>` : ''}
      </div>
    </section>`;
  };

  return (
    head('MODELS & BYOK', 'AI 模型路由与自定义密钥', '零基础用户无需修改本页即可免费使用；极客玩家可一键混搭 DeepSeek R1 / 硅基流动 / 火山豆包 Seedance / 本机 Ollama。', '💾 保存模型配置 (Ctrl+S)', 'save-models') +
    `<section class="section card">
      <div class="section-head">
        <div>
          <h3>${ico('🟢')} 双档创作指南：内置免 Key 零成本体验 vs 商业高锁脸量产套装</h3>
          <p class="muted" style="margin:0.25rem 0 0">● <b>免 Key 默认档</b>：内置本机 Flux 防穿帮生图 + 微软多语神经配音（字级对齐），零费用跑通全流程。<br>● <b>商业量产推荐档（约 ¥0.3/集）</b>：文本选「DeepSeek V3」+ 画图选「火山即梦 Seedream 4.0 (锁脸)」，支持将角色定妆立绘与全身三视图回喂锁住跨镜同一张脸！</p>
        </div>
        <div class="btn-row">
          <label class="check-inline">单次请求超时(秒)
            <input type="number" min="30" max="600" step="15" data-bind="modelTimeoutSec" aria-label="模型请求超时秒数" value="${esc(state.modelTimeoutSec || 180)}" style="width:5.25rem;min-height:2.1rem;padding:0.2rem 0.5rem">
          </label>
          <label class="check-inline"><input type="checkbox" data-opt="rememberKeysOnDevice" ${state.rememberKeysOnDevice ? 'checked' : ''}> 在此设备记住 API Key</label>
          <button type="button" class="ghost small-btn" data-action="fill-free">恢复全部默认免费网关</button>
          <button type="button" class="danger-btn small-btn" data-action="clear-keys">清空全部 Key</button>
        </div>
      </div>
    </section>
    <section class="model-grid">
      ${cardHtml('text', '① 剧本创作大模型', '支持 DeepSeek R1 / V3 / 豆包 / Qwen / Ollama')}
      ${cardHtml('image', '② 角色与分镜画图模型（支持垫图锁脸）', '自动适配 Seedream / Kolors / FLUX.1 / Sana 比例与三视图参考')}
      ${cardHtml('tts', '③ 多语种角色配音模型 (TTS)', '自动映射中英日韩泰 Edge-TTS (字级对齐) / OpenAI / CosyVoice2')}
      ${cardHtml('video', '④ 图生视频模型（混合真 I2V 动态表演）', '支持即梦 Seedance / Wan2.1-I2V / CogVideoX / 免Key试片（留空走超采样运镜）', true)}
    </section>`
  );
}

function lightboxHtml() {
  if (!lightboxState) return '';
  const { idx, mode, url, title } = lightboxState;
  const shots = state.shots || [];
  const hasShotNav = typeof idx === 'number' && idx >= 0 && idx < shots.length;
  const s = hasShotNav ? shots[idx] : null;
  const sBust = s?._bust || state.novelResult?.updatedAt || 1;
  const showClipVideo = mode === 'clip' && !!(url || s?.clip);
  const mediaSrc = url || (showClipVideo && s?.clip ? mediaUrl(s.clip, sBust) : s?.image ? mediaUrl(s.image, sBust) : '');
  const dialogHeading = title || (s ? `SHOT ${s.id} · ${s.scene}` : '素材放大审片');

  return `<div class="lightbox" role="dialog" aria-modal="true" aria-labelledby="lb-dialog-title" data-action="close-lightbox">
    <div class="lightbox-box" tabindex="-1" data-modal-stop="1">
      <div class="section-head" style="margin:0">
        <h2 id="lb-dialog-title" style="margin:0;font-size:1.05rem">${esc(dialogHeading)}</h2>
        <button type="button" id="lb-close-btn" class="ghost small-btn" data-action="close-lightbox">✕ 关闭 (Esc)</button>
      </div>
      ${showClipVideo && mediaSrc
        ? `<video class="lightbox-media" src="${esc(mediaSrc)}" controls autoplay playsinline></video>`
        : mediaSrc
        ? `<img class="lightbox-media" src="${esc(mediaSrc)}" alt="${esc(dialogHeading)}">`
        : `<div class="empty" style="text-align:center;padding:1.5rem">该镜头尚未生成画面，点击下方“🎲 重绘本镜”即可立即生成</div>`}
      ${mode === 'clip' && !s?.clip && s?.image ? '<div class="muted" style="font-size:0.75rem;text-align:center">该镜尚未合成视频分片，当前展示静态画面</div>' : ''}
      ${s
        ? `<div style="display:grid;gap:0.375rem">
            <label style="font-size:0.75rem">💬 快速改词（改完可直接点试听或重绘）
              <input aria-label="快速修改镜头 #${esc(s.id)} 台词" data-lb-shot-line="${idx}" value="${esc(s.line || '')}" placeholder="输入本镜台词">
            </label>
          </div>`
        : ''}
      ${hasShotNav
        ? `<div class="btn-row" style="justify-content:space-between">
            <button type="button" class="ghost small-btn" data-action="lb-prev" ${idx <= 0 ? 'disabled' : ''}>◀ 上一镜 (←)</button>
            <div class="btn-row" style="gap:0.375rem">
              ${s?.line ? `<button type="button" class="ghost small-btn" data-action="audition-shot" data-idx="${idx}" data-preview-key="shot_${idx}" data-preview-label="🔊 试听">${playingPreviewKey === `shot_${idx}` ? '⏹ 停止' : uiBusy.auditioning === `shot_${idx}` ? '⏳ 合成中…' : '🔊 试听'}</button>` : ''}
              ${s?.clip ? `<button type="button" class="ghost small-btn" data-action="lb-toggle-mode">${showClipVideo ? '🖼 看静态图' : '▶ 播运镜分片'}</button>` : ''}
              <button type="button" class="primary small-btn" data-action="redraw-shot" data-sid="${esc(s.id)}">${ico('🎲')} 重绘本镜</button>
            </div>
            <button type="button" class="ghost small-btn" data-action="lb-next" ${idx >= shots.length - 1 ? 'disabled' : ''}>下一镜 (→) ▶</button>
          </div>`
        : ''}
    </div>
  </div>`;
}

function confirmModalHtml() {
  if (!confirmDialogState) return '';
  const { title, message, confirmText, cancelText, danger } = confirmDialogState;
  return `<div class="lightbox" role="dialog" aria-modal="true" aria-labelledby="confirm-dialog-title" data-action="confirm-modal-cancel">
    <div class="lightbox-box confirm-modal-box" tabindex="-1" data-modal-stop="1" style="max-width:27rem;gap:0.875rem">
      <h2 id="confirm-dialog-title" style="margin:0;font-size:1.05rem">${esc(title)}</h2>
      <p class="muted" style="margin:0;line-height:1.55;font-size:0.9rem">${esc(message)}</p>
      <div class="btn-row" style="justify-content:flex-end;gap:0.5rem">
        <button type="button" id="confirm-modal-cancel" class="ghost small-btn" data-action="confirm-modal-cancel">${esc(cancelText || '取消')}</button>
        <button type="button" id="confirm-modal-ok" class="${danger ? 'danger-btn' : 'primary'} small-btn" data-action="confirm-modal-ok">${esc(confirmText || '确认')}</button>
      </div>
    </div>
  </div>`;
}

function projectDrawerRowsHtml() {
  const pid = state.novelResult?.projectId || '';
  const q = (projectSearchQuery || '').trim().toLowerCase();
  const filtered = (state.projectList || []).filter((p) => !q || `${p.title} ${p.genre} ${p.shortId}`.toLowerCase().includes(q));
  if (!filtered.length) {
    return '<div class="muted" style="text-align:center;padding:1.25rem">暂无匹配的剧目</div>';
  }
  return filtered
    .map((p) => {
      const epCnt = Number(p.episodeCount || 1);
      const doneCnt = Number(p.doneEpisodes || (p.output ? 1 : 0));
      return `<div class="proj-row ${p.projectId === pid ? 'active' : ''}">
        <div style="min-width:0;cursor:pointer" data-action="pick-proj" data-pid="${esc(p.projectId)}">
          <div>
            <strong>${esc(p.title)}</strong>
            <span class="muted">#${esc(p.shortId || p.projectId.slice(-4))}</span>
            ${p.running ? '<span class="badge">● 合成中</span>' : doneCnt > 0 ? `<span class="badge ok">✓ ${epCnt > 1 ? `${doneCnt}/${epCnt}集已出片` : '已出成片'}</span>` : ''}
          </div>
          <div class="muted" style="font-size:0.75rem">${esc(p.genre)} · ${epCnt}集 · ${Number(p.shotCount || 0)}镜 · ${esc(formatRelTime(p.updatedAt))}</div>
        </div>
        <div class="btn-row" style="gap:0.35rem">
          ${p.projectId !== pid ? `<button type="button" class="ghost small-btn" data-action="pick-proj" data-pid="${esc(p.projectId)}" aria-label="打开剧目 ${esc(p.title)}">打开</button>` : '<span class="badge">当前</span>'}
          <button type="button" class="ghost small-btn" data-action="dup-proj-item" data-pid="${esc(p.projectId)}" aria-label="复制剧目 ${esc(p.title)}">复制</button>
          <button type="button" class="danger-btn small-btn" data-action="del-proj-item" data-pid="${esc(p.projectId)}" aria-label="删除剧目 ${esc(p.title)}">删除</button>
        </div>
      </div>`;
    })
    .join('');
}

function projectDrawerHtml() {
  if (!projectDrawerOpen) return '';
  return `<div class="drawer-mask" role="dialog" aria-modal="true" aria-labelledby="drawer-dialog-title" data-action="close-proj-drawer">
    <div class="drawer-box" data-modal-stop="1">
      <div class="section-head" style="margin:0">
        <h2 id="drawer-dialog-title" style="margin:0;font-size:1.1rem">${ico('📂')} 我的短剧剧目库（共 ${(state.projectList || []).length} 部）</h2>
        <button type="button" class="ghost small-btn" id="drawer-close-btn" data-action="close-proj-drawer">✕ 关闭 (Esc)</button>
      </div>
      <div class="btn-row">
        <input id="proj-search-input" aria-label="搜索历史剧目" style="flex:1;min-width:10rem" value="${esc(projectSearchQuery)}" placeholder="🔍 搜剧名 / 题材 / #尾号">
        <button type="button" class="primary small-btn" data-action="new-project">＋ 新建空白剧目</button>
        <label class="ghost small-btn file-btn-label" style="cursor:pointer;margin:0">
          ${ico('📥')} 导入工程包 (.zip/.json)
          <input type="file" accept=".zip,.json" class="sr-only" id="import-proj-input">
        </label>
      </div>
      <div class="proj-list-rows" id="proj-list-container">
        ${projectDrawerRowsHtml()}
      </div>
    </div>
  </div>`;
}

// ---------------------------------------------------------------- 全局渲染与事件委托

function modeSegHtml() {
  const isPro = state.uiMode === 'pro';
  return `<div class="mode-seg" role="group" aria-label="界面复杂度模式">
    <button type="button" class="${!isPro ? 'active' : ''}" data-action="set-ui-mode" data-mode="simple" aria-pressed="${!isPro}">新手</button>
    <button type="button" class="${isPro ? 'active' : ''}" data-action="set-ui-mode" data-mode="pro" aria-pressed="${isPro}">专业</button>
  </div>`;
}

function ensureModalRoot() {
  let root = document.getElementById('modal-root');
  if (!root) {
    root = document.createElement('div');
    root.id = 'modal-root';
    document.body.append(root);
  }
  return root;
}

function syncInertChrome() {
  const overlayModalOpen = !!(lightboxState || projectDrawerOpen || confirmDialogState);
  const fsOpen = !!state.fullscreenPlayer && !overlayModalOpen;
  document.querySelectorAll('.skip-link, .mobile-topbar, .mobile-tabbar').forEach((el) => {
    el.inert = overlayModalOpen || fsOpen;
  });
  const sideEl = document.querySelector('.side');
  if (sideEl) sideEl.inert = overlayModalOpen || fsOpen;
  const shellEl = document.querySelector('.shell');
  if (shellEl) shellEl.inert = overlayModalOpen;
  const drawerMaskEl = document.querySelector('#modal-root .drawer-mask');
  if (drawerMaskEl) drawerMaskEl.inert = !!confirmDialogState;
}

function toggleSafeZoneInPlace() {
  state.safeZoneGuide = !state.safeZoneGuide;
  saveDebounced();
  const wrap = document.getElementById('live-player-wrap');
  const overlay = wrap?.querySelector('.safe-zone-overlay');
  if (overlay) {
    overlay.style.display = state.safeZoneGuide || state.fullscreenPlayer ? 'block' : 'none';
  }
  const btn = document.getElementById('safezone-toggle-btn');
  if (btn) {
    btn.setAttribute('aria-pressed', String(!!state.safeZoneGuide));
    btn.textContent = state.safeZoneGuide ? '隐藏抖音安全框' : '📱 显示抖音/红果防遮挡线';
  }
}

function toggleFullscreenPlayerInPlace(forceClose = false) {
  const nextFs = forceClose ? false : !state.fullscreenPlayer;
  if (nextFs === !!state.fullscreenPlayer) return;
  if (nextFs) {
    lastModalTriggerEl = '[data-fs-trigger="1"]';
  }
  state.fullscreenPlayer = nextFs;
  document.body.classList.toggle('fs-player-open', nextFs);
  saveDebounced();

  const wrap = document.getElementById('live-player-wrap');
  if (wrap) {
    wrap.classList.toggle('fullscreen-stage', nextFs);
    const overlay = wrap.querySelector('.safe-zone-overlay');
    if (overlay) overlay.style.display = state.safeZoneGuide || nextFs ? 'block' : 'none';
    const exitBtn = document.getElementById('fs-exit-btn');
    if (exitBtn) exitBtn.style.display = nextFs ? 'inline-flex' : 'none';
    syncInertChrome();
    if (nextFs) {
      (document.getElementById('live-main-video') || document.getElementById('fs-exit-btn'))?.focus();
    } else if (lastModalTriggerEl) {
      const restoreSel = lastModalTriggerEl;
      lastModalTriggerEl = null;
      focusVisibleTrigger(restoreSel);
    }
    return;
  }
  render();
}

function renderModals() {
  const modalRoot = ensureModalRoot();
  modalRoot.innerHTML = `${lightboxHtml()}${projectDrawerHtml()}${confirmModalHtml()}`;
  syncInertChrome();

  modalRoot.querySelectorAll('[data-modal-stop]').forEach((box) => {
    box.onclick = (ev) => ev.stopPropagation();
  });

  const searchIn = modalRoot.querySelector('#proj-search-input');
  if (searchIn) {
    const refreshDrawerListOnly = () => {
      projectSearchQuery = searchIn.value;
      const listBox = modalRoot.querySelector('#proj-list-container');
      if (listBox) {
        listBox.innerHTML = projectDrawerRowsHtml();
        bindActionButtons(listBox);
      }
    };
    searchIn.oncompositionstart = () => {
      isImeComposing = true;
    };
    searchIn.oncompositionend = () => {
      refreshDrawerListOnly();
    };
    searchIn.oninput = () => {
      if (!isImeComposing) refreshDrawerListOnly();
    };
  }

  const importIn = modalRoot.querySelector('#import-proj-input');
  if (importIn) {
    importIn.onchange = () => {
      if (importIn.files?.[0]) handleImportProjectFile(importIn.files[0]);
    };
  }

  modalRoot.querySelectorAll('[data-lb-shot-line]').forEach((el) => {
    const commitLbLine = () => {
      const idx = +el.dataset.lbShotLine;
      const shot = state.shots[idx];
      if (shot) {
        pushTextEditUndoOnce(idx, 'line');
        shot.line = el.value;
        const parsed = parseLineSpeakerClient(el.value);
        if (parsed.speaker && isKnownShotSpeakerCandidate(parsed.speaker, parsed)) shot.speaker = parsed.speaker;
        if (parsed.lineType && (parsed.isNarr || parsed.hasExplicitOs || isKnownShotSpeakerCandidate(parsed.speaker, parsed))) shot.lineType = parsed.lineType;
        state.dirtyShots = true;
        saveDebounced();
        const cardLine = document.querySelector(`[data-shot-i="${idx}"][data-shot-k="line"]`);
        if (cardLine && cardLine !== el) cardLine.value = el.value;
        patchStoryboardToolbarDOM();
        patchAutopilotStaleBadgeDOM();
      }
    };
    el.oninput = (ev) => {
      if (ev?.isComposing || isImeComposing) return;
      commitLbLine();
    };
    el.oncompositionend = () => commitLbLine();
  });

  bindActionButtons(modalRoot);

  const isTouchDevice = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
  if (confirmDialogState) {
    (modalRoot.querySelector(confirmDialogState.danger ? '#confirm-modal-cancel' : '#confirm-modal-ok') || modalRoot.querySelector('.confirm-modal-box'))?.focus();
  } else if (projectDrawerOpen) {
    if (isTouchDevice) {
      if (!modalRoot.contains(document.activeElement)) {
        modalRoot.querySelector('#drawer-close-btn')?.focus();
      }
    } else if (document.activeElement?.id !== 'proj-search-input') {
      modalRoot.querySelector('#proj-search-input')?.focus();
    }
  } else if (lightboxState) {
    if (!modalRoot.querySelector('.lightbox-box')?.contains(document.activeElement)) {
      // 聚焦视频或容器而非关闭按钮，确保按空格键暂停/播放视频而非误关弹窗！
      (modalRoot.querySelector('video.lightbox-media') || modalRoot.querySelector('.lightbox-box'))?.focus();
    }
  } else if (!state.fullscreenPlayer && lastModalTriggerEl) {
    const restoreSelector = lastModalTriggerEl;
    lastModalTriggerEl = null;
    focusVisibleTrigger(restoreSelector);
  }
}

function render(preserveAnchor = null) {
  const page = state.page || 'dashboard';
  const running = state.autopilot && state.autopilot.status === 'running' && state.autopilot.projectId === state.novelResult?.projectId;
  const projOptions = buildProjectOptionsHtml();
  const hasSavedProj = !!state.novelResult?.projectId;
  const showDeleteBtn = hasSavedProj || !!state.hasEditedDraft;
  const prevJumpScroll = document.querySelector('.jump-strip')?.scrollLeft || 0;
  const prevTableScroll = document.querySelector('.compact-table-wrap')?.scrollLeft || 0;
  const prevEpTabsScroll = document.querySelector('.ep-tabs')?.scrollLeft || 0;
  document.body.classList.toggle('fs-player-open', !!state.fullscreenPlayer && (page === 'assets' || page === 'dashboard'));

  document.querySelector('#app').innerHTML = `
    <a href="#main-workspace" class="skip-link">跳至主工作区</a>
    <header class="mobile-topbar">
      <h1 class="brand">镜<span>界</span></h1>
      <div class="btn-row" style="gap:0.35rem;flex-wrap:nowrap">
        <button type="button" class="ghost mobile-proj-btn" data-drawer-trigger="mobile" data-action="open-proj-drawer" aria-label="打开剧目库切换剧目">${ico('📂')} ${esc((state.title || '剧目库').slice(0, 7))} ▾</button>
        ${modeSegHtml()}
        <button type="button" class="ghost small-btn" data-page="ideas" aria-label="热门灵感选品" title="热门灵感">✦</button>
        <button type="button" class="ghost small-btn" data-page="models" aria-label="AI模型设置" title="模型设置">⚙</button>
      </div>
    </header>

    <div class="shell">
      <aside class="side">
        <div class="brand-row">
          <h1 class="brand">镜<span>界</span><small>AI短剧台</small></h1>
          ${modeSegHtml()}
        </div>

        <div class="proj-switcher">
          <div class="proj-switcher-head">
            <span class="muted" style="font-size:0.75rem;font-weight:600">${ico('📂')} 当前剧目（自动存档）</span>
            <button type="button" class="preset-chip" data-drawer-trigger="sidebar" data-action="open-proj-drawer">剧目库/导入</button>
          </div>
          <select data-role="project-select" aria-label="切换历史剧目">${projOptions}</select>
          <div class="proj-switcher-btns">
            <button type="button" class="ghost small-btn" data-action="new-project">＋新建</button>
            <button type="button" class="ghost small-btn" data-action="dup-project" ${!hasSavedProj ? 'disabled title="生成剧本后可复制副本"' : ''}>复制</button>
            ${showDeleteBtn ? `<button type="button" class="danger-btn small-btn" data-action="delete-project">${hasSavedProj ? '删除' : '清空'}</button>` : ''}
          </div>
        </div>

        <nav class="nav" aria-label="主工作区导航">
          ${NAV_ITEMS.map(
            ([id, sym, fullLabel], idx) =>
              `<button type="button" class="${page === id ? 'active' : ''}" ${page === id ? 'aria-current="page"' : ''} data-page="${id}" title="Alt+${idx + 1}">
                <i class="nav-ico" aria-hidden="true">${sym}</i><span>${fullLabel}</span>
                ${id === 'assets' && running ? '<span class="nav-dot" title="后台正在合成视频"></span>' : ''}
              </button>`
          ).join('')}
        </nav>

        <div class="shortcut-hint">
          ${ico('⌨️')} <b>效率快捷键</b><br>
          <code>Ctrl+S</code> 保存 · <code>Ctrl+Z/Y</code> 撤销重做<br>
          <code>Alt+1~7</code> 切页 · <code>Alt+↑/↓</code> 跳镜改词
        </div>
      </aside>

      <main id="main-workspace" class="main" tabindex="-1">
        <div id="offline-status-banner" class="offline-banner" role="status" style="display:${backendOffline ? 'flex' : 'none'}">
          <span>⚠️ 后端服务暂时离线（您的书稿与分镜修改已安全缓存在浏览器 IndexedDB 中）</span>
          <button type="button" class="ghost small-btn" data-action="retry-backend-ping">重试连接</button>
        </div>
        ${['ideas', 'novel', 'asset-manager', 'storyboard', 'assets'].includes(page)
          ? `<nav class="pipeline" aria-label="五步创作进度条" style="margin-bottom:0.875rem">
              ${PIPELINE_STEPS.map(([targetPage, label], idxStep) => {
                const activeIdx = PIPELINE_STEPS.findIndex(([tp]) => tp === page);
                const maxReached = Math.max(activeIdx, realStepIndex());
                const isCur = idxStep === activeIdx;
                const isDone = !isCur && idxStep < maxReached;
                const pfx = isCur ? '● ' : isDone ? '✓ ' : '';
                return `<button type="button" class="stage ${isDone ? 'done' : ''} ${isCur ? 'current' : ''}" ${isCur ? 'aria-current="step"' : ''} data-nav-only="${targetPage}">${esc(pfx + label)}</button>`;
              }).join('')}
            </nav>`
          : ''}
        ${page === 'ideas'
          ? ideas()
          : page === 'novel'
          ? novel()
          : page === 'asset-manager'
          ? assetManager()
          : page === 'storyboard'
          ? storyboard()
          : page === 'assets'
          ? assets()
          : page === 'models'
          ? models()
          : dashboard()}
      </main>
    </div>

    <nav class="mobile-tabbar" aria-label="手机端底部导航">
      ${MOBILE_TABS.map(([id, sym, shortLabel]) => {
        const isActive = page === id || (id === 'novel' && page === 'ideas');
        return `<button type="button" class="${isActive ? 'active' : ''}" ${isActive ? 'aria-current="page"' : ''} data-page="${id}" aria-label="${shortLabel}">
          <i aria-hidden="true">${sym}</i><span>${shortLabel}</span>
          ${id === 'assets' && running ? '<span class="nav-dot"></span>' : ''}
        </button>`;
      }).join('')}
    </nav>
  `;

  if (prevJumpScroll > 0) {
    const jsEl = document.querySelector('.jump-strip');
    if (jsEl) jsEl.scrollLeft = prevJumpScroll;
  }
  if (prevTableScroll > 0) {
    const tbEl = document.querySelector('.compact-table-wrap');
    if (tbEl) tbEl.scrollLeft = prevTableScroll;
  }
  if (prevEpTabsScroll > 0) {
    const epEl = document.querySelector('.ep-tabs');
    if (epEl) epEl.scrollLeft = prevEpTabsScroll;
  }
  if (preserveAnchor && preserveAnchor.id && typeof preserveAnchor.prevTop === 'number') {
    const targetCard = document.getElementById(preserveAnchor.id);
    if (targetCard) {
      const curTop = targetCard.getBoundingClientRect().top;
      if (Math.abs(curTop - preserveAnchor.prevTop) > 1) {
        window.scrollBy({ top: curTop - preserveAnchor.prevTop, behavior: 'instant' });
      }
    }
  }

  bind();
  renderModals();

  if (pendingFocusSelector) {
    const focusInfo = pendingFocusSelector;
    pendingFocusSelector = null;
    const sel = typeof focusInfo === 'string' ? focusInfo : focusInfo.selector;
    let targetEl = document.querySelector(sel);
    if (targetEl && targetEl.disabled) {
      const mMove = sel.match(/\[data-action="(shot-up|shot-down)"\]\[data-idx="(\d+)"\]/);
      if (mMove) {
        const altAction = mMove[1] === 'shot-up' ? 'shot-down' : 'shot-up';
        const altEl = document.querySelector(`[data-action="${altAction}"][data-idx="${mMove[2]}"]:not([disabled])`);
        targetEl = altEl || document.querySelector(`[data-shot-i="${mMove[2]}"][data-shot-k="line"]`);
      }
    }
    if (targetEl && !targetEl.disabled) {
      try {
        targetEl.focus({ preventScroll: true });
        if (typeof focusInfo === 'object' && typeof focusInfo.caret === 'number' && typeof targetEl.setSelectionRange === 'function') {
          targetEl.setSelectionRange(focusInfo.caret, focusInfo.caret);
        }
      } catch (_e) {}
    }
  }
}

function renumberShots() {
  editVersion += 1;
  (state.shots || []).forEach((s, idx) => {
    const oldId = s.id || String(idx + 1).padStart(3, '0');
    s.id = String(idx + 1).padStart(3, '0');
    if (!s.uid) s.uid = `legacy_${oldId}`;
  });
  state.duration = totalPlannedSeconds();
  state.dirtyShots = true;
}

function resolveFallbackSceneId(pos = 'first') {
  const epNum = Math.max(1, parseInt(state.activeEpisode, 10) || 1);
  const scenes = state.novelResult?.script?.scenes;
  if (Array.isArray(scenes) && scenes.length) {
    return (pos === 'last' ? scenes[scenes.length - 1]?.id : scenes[0]?.id) || `ep${epNum}_scene_001`;
  }
  return `ep${epNum}_scene_001`;
}

function createBlankShot(adjShot = null, overrides = {}) {
  const baseLoc = adjShot?.scene ? splitSceneLocAndSize(adjShot.scene).loc : '主场景';
  return {
    id: '000',
    uid: `u_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
    sceneId: overrides.sceneId || adjShot?.sceneId || resolveFallbackSceneId('first'),
    duration: 3.0,
    scene: `${baseLoc}·中景`,
    camera: '缓慢推近',
    transition: 'cut',
    speaker: '',
    lineType: 'dialogue',
    sfx: 'none',
    action: '人物做出关键情绪反应',
    line: '',
    status: '待生成',
    ...overrides,
  };
}

function reorderClientShotsByScenes(scenes) {
  if (!Array.isArray(scenes) || !Array.isArray(state.shots) || state.shots.length <= 1) return;
  const ordMap = new Map(scenes.map((sc, i) => [sc.id, i]));
  state.shots = state.shots
    .map((sh, origIdx) => ({ sh, origIdx }))
    .sort((a, b) => {
      const oa = ordMap.has(a.sh.sceneId) ? ordMap.get(a.sh.sceneId) : 9999;
      const ob = ordMap.has(b.sh.sceneId) ? ordMap.get(b.sh.sceneId) : 9999;
      return oa !== ob ? oa - ob : a.origIdx - b.origIdx;
    })
    .map(({ sh }) => sh);
  renumberShots();
}

function ensureMutableScenes() {
  const scenes = state.novelResult?.script?.scenes;
  if (!Array.isArray(scenes)) return null;
  const epNum = +(state.activeEpisode || 1);
  const epObj = (state.novelResult?.episodes || []).find((e) => +e.episode === epNum);
  if (epObj) {
    epObj.scenes = scenes;
    if (epObj.script) epObj.script.scenes = scenes;
  }
  return scenes;
}

function renumberScenes(scenes) {
  scenes.forEach((sc, idx) => {
    if (!sc.id) sc.id = `sc_${Date.now()}_${idx + 1}`;
  });
  state.dirtyScript = true;
  saveDebounced();
}

async function scanNovelChaptersManual(silent = false) {
  const txt = (state.novelText || '').trim();
  if (txt.length < 20) {
    if (!silent) toast('请先粘贴或导入小说章节内容', 'warn');
    return;
  }
  try {
    const resp = await apiFetch(
      `${API_BASE}/api/novels/chapters`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ text: txt }),
      },
      20000
    );
    const data = await readJsonSafe(resp);
    state.novelChapters = data.chapters || [];
    state.chapterStart = 1;
    let acc = 0;
    let safeEnd = state.novelChapters.length || 1;
    for (let i = 0; i < state.novelChapters.length; i += 1) {
      acc += state.novelChapters[i].chars || 0;
      if (acc > 135000 && i >= 1) {
        safeEnd = i;
        break;
      }
    }
    state.chapterEnd = safeEnd;
    saveDebounced(true);
    if (!silent) {
      toast(
        state.novelChapters.length > 1
          ? `📑 已识别共 ${state.novelChapters.length} 章目录，可选择起止章节分批改编！`
          : '当前文本未检测到多章标题（按单篇整体改编）'
      );
    }
    renderSafeIfIdle();
  } catch (err) {
    if (!silent) toast('扫描章节目录失败：' + humanizeClientError(err), 'error');
  }
}

function bindActionButtons(root = document) {
  root.querySelectorAll('[data-action]').forEach((b) => {
    b.onclick = async (ev) => {
      const a = b.dataset.action;
      if (a === 'toggle-ui-mode' || a === 'set-ui-mode') {
        const nextMode = a === 'set-ui-mode' ? b.dataset.mode : state.uiMode === 'pro' ? 'simple' : 'pro';
        if (state.uiMode === nextMode) return;
        state.uiMode = nextMode;
        save();
        toast(state.uiMode === 'pro' ? '🎬 已开启「专业导演模式」：解锁分场增删、景别转场、批量操作与多模型预设' : '🎛 已切换至「新手精简模式」：界面更清爽直观');
        render();
      } else if (a === 'toggle-simple-edit') {
        state.simpleEditOpen = !state.simpleEditOpen;
        render();
      } else if (a === 'toggle-mobile-sb-tools') {
        state.mobileToolsOpen = !state.mobileToolsOpen;
        render();
      } else if (a === 'goto-ideas') {
        await syncBeforeLeave();
        state.page = 'ideas';
        save();
        render();
      } else if (a === 'goto-casting') {
        await syncBeforeLeave();
        state.page = 'asset-manager';
        save();
        render();
      } else if (a === 'goto-storyboard') {
        await syncBeforeLeave();
        state.page = 'storyboard';
        save();
        render();
      } else if (a === 'goto-assets') {
        await syncBeforeLeave();
        state.page = 'assets';
        save();
        render();
      } else if (a === 'open-proj-drawer') {
        const trig = b.dataset.drawerTrigger;
        lastModalTriggerEl = trig ? `[data-drawer-trigger="${trig}"]` : '[data-action="open-proj-drawer"]';
        await refreshProjectList();
        projectDrawerOpen = true;
        renderModals();
      } else if (a === 'close-proj-drawer') {
        projectDrawerOpen = false;
        renderModals();
      } else if (a === 'pick-proj') {
        ev.stopPropagation();
        loadProjectById(b.dataset.pid);
      } else if (a === 'dup-project') {
        duplicateCurrentProject();
      } else if (a === 'dup-proj-item') {
        ev.stopPropagation();
        duplicateCurrentProject(b.dataset.pid);
      } else if (a === 'del-proj-item') {
        ev.stopPropagation();
        deleteProjectById(b.dataset.pid);
      } else if (a === 'new-project') {
        createNewBlankProject();
      } else if (a === 'delete-project') {
        deleteProjectById();
      } else if (a === 'save-project') {
        syncProjectToBackend(false);
      } else if (a === 'confirm-modal-ok') {
        closeConfirmModal(true);
      } else if (a === 'confirm-modal-cancel') {
        closeConfirmModal(false);
      } else if (a === 'del-current-ep') {
        deleteCurrentEpisode();
      } else if (a === 'dl-export') {
        triggerExportDownload(b.dataset.url, b);
      } else if (a === 'copy-promo-text') {
        const txt = buildPromoCopyText();
        try {
          await navigator.clipboard.writeText(txt);
          toast('✅ 已复制爆款短剧标题与 #话题标签，可直接粘贴发布抖音/红果！');
        } catch (_e) {
          const ta = document.createElement('textarea');
          ta.value = txt;
          document.body.append(ta);
          ta.select();
          document.execCommand('copy');
          ta.remove();
          toast('✅ 已复制爆款短剧标题与 #话题标签！');
        }
      } else if (a === 'retry-backend-ping') {
        try {
          const r = await apiFetch(`${API_BASE}/api/health`, {}, 8000);
          if (r.ok) {
            setOfflineBannerState(false);
            toast('✅ 后端服务连接已恢复！');
            await refreshProjectList();
          }
        } catch (err) {
          toast(humanizeClientError(err), 'warn');
        }
      } else if (a === 'refresh-ideas') {
        updateIdeas();
      } else if (a === 'filter-idea') {
        state.ideaFilter = b.dataset.filter || 'all';
        save();
        render();
      } else if (a === 'use-idea-instant') {
        adoptIdeaInstant(+b.dataset.idea, true);
      } else if (a === 'use-idea-edit') {
        adoptIdeaInstant(+b.dataset.idea, false);
      } else if (a === 'expand-short-idea') {
        const draft = ideaBrief({ title: state.title || '逆袭短剧', trend: state.genre || '都市悬疑' });
        state.novelText = draft;
        state.novelChapters = [];
        state.dirtySourceText = true;
        save();
        toast('✨ 已按当前剧名与题材自动扩写三幕剧本大纲！');
        render();
      } else if (a === 'scan-novel-chapters') {
        scanNovelChaptersManual(false);
      } else if (a === 'apply-style-preset') {
        const nextSt = b.dataset.style || state.style;
        if (nextSt !== state.style) state.negativePrompt = '';
        state.style = nextSt;
        state.dirtyShots = true;
        saveDebounced();
        const stIn = document.getElementById('novel-style');
        if (stIn) stIn.value = state.style;
        toast(`🎨 已切换画风为「${state.style}」，保存后自动更新角色与分镜生图词`);
      } else if (a === 'adapt-choice-models') {
        pendingAdaptChoice = null;
        state.page = 'models';
        save();
        render();
      } else if (a === 'adapt-choice-fast') {
        const choice = pendingAdaptChoice;
        pendingAdaptChoice = null;
        submitNovel({ forceFastTemplate: true, asNewProject: !!choice?.asNewProject });
      } else if (a === 'adapt-choice-cancel') {
        pendingAdaptChoice = null;
        render();
      } else if (a === 'toggle-source-fold') {
        state.foldSourceForm = !state.foldSourceForm;
        save();
        render();
      } else if (a === 'submit-novel') {
        submitNovel({ forceFastTemplate: false });
      } else if (a === 'submit-novel-fast') {
        submitNovel({ forceFastTemplate: true });
      } else if (a === 'scene-add-end') {
        const scenes = ensureMutableScenes();
        if (!scenes) return;
        const newId = `sc_${Date.now()}`;
        scenes.push({ id: newId, beat: '高潮推进', location: '核心现场', duration: 10, action: '人物神情骤变，亮出关键底牌', dialogue: '' });
        dirtySceneIds.add(newId);
        renumberScenes(scenes);
        render();
      } else if (a === 'scene-insert-above' || a === 'scene-insert-below') {
        const scenes = ensureMutableScenes();
        if (!scenes) return;
        const idx = +b.dataset.idx;
        const pos = a === 'scene-insert-above' ? idx : idx + 1;
        const newId = `sc_${Date.now()}`;
        scenes.splice(pos, 0, {
          id: newId,
          beat: '冲突升级',
          location: scenes[idx]?.location || '主场景',
          duration: 8,
          action: '镜头切入交代人物反应与环境悬念',
          dialogue: '',
        });
        dirtySceneIds.add(newId);
        renumberScenes(scenes);
        render();
      } else if (a === 'scene-up') {
        const scenes = ensureMutableScenes();
        const idx = +b.dataset.idx;
        if (scenes && idx > 0) {
          pushSceneUndo(`上移第 ${idx + 1} 场`, scenes);
          [scenes[idx - 1], scenes[idx]] = [scenes[idx], scenes[idx - 1]];
          renumberScenes(scenes);
          reorderClientShotsByScenes(scenes);
          syncProjectToBackend(true, { reorder_by_scenes: true }).catch(() => {});
          render();
        }
      } else if (a === 'scene-down') {
        const scenes = ensureMutableScenes();
        const idx = +b.dataset.idx;
        if (scenes && idx < scenes.length - 1) {
          pushSceneUndo(`下移第 ${idx + 1} 场`, scenes);
          [scenes[idx + 1], scenes[idx]] = [scenes[idx], scenes[idx + 1]];
          renumberScenes(scenes);
          reorderClientShotsByScenes(scenes);
          syncProjectToBackend(true, { reorder_by_scenes: true }).catch(() => {});
          render();
        }
      } else if (a === 'scene-del') {
        const scenes = ensureMutableScenes();
        const idx = +b.dataset.idx;
        if (scenes && scenes.length > 1) {
          pushSceneUndo(`删除第 ${idx + 1} 场`, scenes);
          const [delSc] = scenes.splice(idx, 1);
          if (delSc?.id) {
            pushShotUndo(`删除第 ${idx + 1} 场及关联镜头`);
            const remainShots = (state.shots || []).filter((s) => s.sceneId !== delSc.id);
            if (remainShots.length) {
              state.shots = remainShots;
            } else {
              const firstRemSc = scenes[0] || {};
              state.shots = [
                createBlankShot(null, {
                  sceneId: firstRemSc.id || resolveFallbackSceneId('first'),
                  scene: `${firstRemSc.location || '主场景'}·中景`,
                  duration: Math.min(60, Math.max(2, +(firstRemSc.duration || 4))),
                  action: firstRemSc.action || '人物做出关键情绪反应',
                  line: firstRemSc.dialogue || '',
                }),
              ];
            }
            renumberShots();
          }
          renumberScenes(scenes);
          syncProjectToBackend(true, { prune_deleted_scenes: true }).catch(() => {});
          toast('已删除该场次并同步清理对应分镜', 'warn', 5500, '↩ 撤销删场', () => popSceneUndo());
          render();
        }
      } else if (a === 'undo-scene') {
        popSceneUndo();
      } else if (a === 'remap-scene') {
        const scid = b.dataset.scid || 'all';
        const affectedRendered = (state.shots || []).some(
          (s) => (scid === 'all' || s.sceneId === scid) && (s.image || s.audio)
        );
        if (affectedRendered) {
          const okRemap = await askConfirmModal({
            title: scid === 'all' ? '全量重拆本集分镜' : '按新分场更新镜头',
            message:
              scid === 'all'
                ? '全量重拆本集分镜将替换当前集已手工调整的镜头与配音画面（角色形象照不受影响）。确定继续吗？'
                : '该场次已有生成好的分镜画面或配音，按新分场重拆将刷新本场对应镜头（其他场次不受影响）。确定继续吗？',
            confirmText: '确认重拆',
            danger: false,
          });
          if (!okRemap) return;
        }
        pushShotUndo(scid === 'all' ? '全量重拆本集分镜' : '按分场更新分镜');
        syncProjectToBackend(false, { remap_scene_id: scid });
      } else if (a === 'switch-ep') {
        switchEpisode(+b.dataset.ep);
      } else if (a === 'generate-shots') {
        regenerateShotsWithConfirm();
      } else if (a === 'toggle-sb-view') {
        state.storyboardView = state.storyboardView === 'table' ? 'cards' : 'table';
        save();
        render();
      } else if (a === 'expand-shot') {
        ev.stopPropagation();
        const nextIdx = +b.dataset.idx;
        const anchorId = `shot-anchor-${nextIdx}`;
        const prevEl = document.getElementById(anchorId);
        const prevTop = prevEl ? prevEl.getBoundingClientRect().top : null;
        state.expandedShotIdx = nextIdx;
        pendingFocusSelector = `[data-shot-i="${nextIdx}"][data-shot-k="line"]`;
        render(prevTop !== null ? { id: anchorId, prevTop } : null);
      } else if (a === 'jump-shot') {
        const idx = +b.dataset.idx;
        state.expandedShotIdx = idx;
        render();
        const preferInstant = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        document.getElementById(`shot-anchor-${idx}`)?.scrollIntoView({ behavior: preferInstant ? 'auto' : 'smooth', block: 'center' });
      } else if (a === 'clear-sb-filter') {
        state.sbFilterSpeaker = '';
        state.sbFilterStatus = '';
        state.sbSearchQuery = '';
        render();
      } else if (a === 'sb-select-all') {
        const entries = getFilteredStoryboardEntries(state.shots || []);
        const allChecked = entries.length > 0 && entries.every(({ shot }) => selectedShotUids.has(shot.uid));
        if (allChecked) entries.forEach(({ shot }) => selectedShotUids.delete(shot.uid));
        else entries.forEach(({ shot }) => selectedShotUids.add(shot.uid));
        render();
      } else if (a === 'sb-clear-sel') {
        selectedShotUids.clear();
        render();
      } else if (a === 'batch-shot-dur') {
        const sec = clampShotDuration(b.dataset.sec || 3.0);
        pushShotUndo(`批量将 ${selectedShotUids.size} 镜时长设为 ${sec}s`);
        (state.shots || []).forEach((s) => {
          if (selectedShotUids.has(s.uid)) s.duration = sec;
        });
        state.duration = totalPlannedSeconds();
        state.dirtyShots = true;
        saveDebounced();
        toast(`⚡ 已将选中的 ${selectedShotUids.size} 个镜头时长统一设为 ${sec}s`);
        render();
      } else if (a === 'batch-shot-del') {
        const remain = (state.shots || []).filter((s) => !selectedShotUids.has(s.uid));
        if (!remain.length) {
          toast('至少需保留 1 个镜头', 'warn');
          return;
        }
        const delCnt = (state.shots || []).length - remain.length;
        pushShotUndo(`批量删除 ${delCnt} 个镜头`);
        state.shots = remain;
        selectedShotUids.clear();
        renumberShots();
        saveDebounced();
        render();
        toast(`已批量删除 ${delCnt} 个镜头`, 'warn', 5500, '↩ 撤销恢复', () => popShotUndo());
      } else if (a === 'reset-shot-prompt') {
        const idx = +b.dataset.idx;
        if (state.shots[idx]) {
          state.shots[idx].customPrompt = false;
          state.shots[idx].imagePrompt = '';
          state.dirtyShots = true;
          await syncProjectToBackend(false);
          toast('↺ 已恢复该镜头的画风与角色自动联动生图词');
        }
      } else if (a === 'undo-shot') {
        popShotUndo();
      } else if (a === 'redo-shot') {
        popShotRedo();
      } else if (a === 'autopilot') {
        startAutopilot('full');
      } else if (a === 'autopilot-trial') {
        startAutopilot('trial');
      } else if (a === 'autopilot-fast') {
        startAutopilot('fast');
      } else if (a === 'batch-autopilot') {
        startBatchAutopilot(false);
      } else if (a === 'batch-autopilot-fast') {
        startBatchAutopilot(true);
      } else if (a === 'batch-retry-failed') {
        const failedEps = batchAutopilot?.failedEpisodes || [];
        if (failedEps.length) startBatchAutopilot(false, failedEps);
      } else if (a === 'cancel-batch') {
        cancelBatchAutopilot();
      } else if (a === 'cancel-job') {
        cancelAutopilot();
      } else if (a === 'audition-bgm') {
        auditionBgmTrack();
      } else if (a === 'clear-bgm') {
        clearCustomBgmFile();
      } else if (a === 'toggle-safezone') {
        toggleSafeZoneInPlace();
      } else if (a === 'toggle-fs-player') {
        toggleFullscreenPlayerInPlace(false);
      } else if (a === 'gen-casting-all') {
        castingAction('images', '');
      } else if (a === 'gen-casting-one') {
        castingAction('images', b.dataset.cid);
      } else if (a === 'use-char-hist') {
        castingAction('images', b.dataset.cid, +b.dataset.hi);
      } else if (a === 'gen-views-all') {
        castingAction('views', '');
      } else if (a === 'gen-views-one') {
        castingAction('views', b.dataset.cid);
      } else if (a === 'approve-casting') {
        castingAction('approve');
      } else if (a === 'add-char') {
        if (!state.novelResult) {
          await ensureEditableBlankProject();
        }
        if (state.novelResult && !state.novelResult.assets) state.novelResult.assets = { characters: [] };
        if (state.novelResult?.assets && !Array.isArray(state.novelResult.assets.characters)) {
          state.novelResult.assets.characters = [];
        }
        const chars = state.novelResult?.assets?.characters;
        if (!chars) return;
        const nextIdx = chars.length + 1;
        const newChar = {
          characterId: `char_${String(nextIdx).padStart(3, '0')}_${Date.now() % 1000}`,
          name: `新角色${nextIdx}`,
          role: '重要配角',
          appearance: `${state.genre || '短剧'}鲜明配角造型`,
          voice: nextIdx % 2 === 0 ? 'echo' : 'shimmer',
          seed: 1000000 + nextIdx * 97,
          lockSeed: false,
          approved: false,
          history: [],
        };
        chars.push(newChar);
        if (Array.isArray(state.novelResult?.storyBible?.characters)) {
          state.novelResult.storyBible.characters.push({
            id: newChar.characterId,
            name: newChar.name,
            role: newChar.role,
            appearance: newChar.appearance,
            voice: newChar.voice,
            seed: newChar.seed,
          });
        }
        pendingFocusSelector = `[data-char-idx="${chars.length - 1}"][data-char-k="name"]`;
        state.dirtyShots = true;
        render();
        save();
        ensureBackendProjectSynced()
          .then(() => {
            save();
            refreshProjectList();
          })
          .catch(() => {});
      } else if (a === 'del-char') {
        const chars = state.novelResult?.assets?.characters;
        const idx = +b.dataset.charIdx;
        if (chars && chars.length > 1 && chars[idx]) {
          const [removed] = chars.splice(idx, 1);
          if (state.novelResult?.storyBible?.characters) {
            const bIdx = state.novelResult.storyBible.characters.findIndex((x) => x.name === removed.name);
            if (bIdx >= 0) state.novelResult.storyBible.characters.splice(bIdx, 1);
          }
          charUndoStack.push({
            projectId: state.novelResult?.projectId || '',
            idx,
            char: JSON.parse(JSON.stringify(removed)),
          });
          if (charUndoStack.length > 15) charUndoStack.shift();
          state.dirtyShots = true;
          saveDebounced();
          render();
          toast(`已删除角色「${removed.name}」`, 'warn', 5500, '↩ 撤销恢复', () => popCharUndo());
        }
      } else if (a === 'undo-char') {
        popCharUndo();
      } else if (a === 'reset-char-prompt') {
        const chars = state.novelResult?.assets?.characters;
        const idx = +b.dataset.charIdx;
        if (chars && chars[idx]) {
          chars[idx].customPrompt = false;
          chars[idx].prompt = '';
          state.dirtyShots = true;
          await syncProjectToBackend(false);
          toast('↺ 已恢复该角色定妆 Prompt 自动画风联动');
        }
      } else if (a === 'audition-narrator') {
        const v = state.narratorVoice || 'fable';
        const sampleCtx = `${state.novelText || ''} ${(state.shots || []).map((s) => s.line || '').join(' ')}`.slice(0, 400);
        const narrSample = /[\u0e00-\u0e7f]/.test(sampleCtx) || v.toLowerCase().startsWith('th-')
          ? 'ค่ำคืนนี้ไม่มีใครรู้เลยว่า เกมกระดานที่วางแผนมาสิบปีกำลังจะปิดฉากลง'
          : /[\uac00-\ud7af]/.test(sampleCtx) || v.toLowerCase().startsWith('ko-')
          ? '깊은 밤, 십 년간 이어진 거대한 설계의 마지막 막이 마침내 올랐다.'
          : /[\u3040-\u30ff]/.test(sampleCtx) || v.toLowerCase().startsWith('ja-')
          ? '夜が更け、十年に及ぶ復讐の盤面がついに今夜、最終局面を迎えた。'
          : /^[A-Za-z0-9\s.,!?;:'"()-]{30,}/.test(sampleCtx) || v.toLowerCase().startsWith('en-')
          ? 'As midnight fell over the city, no one knew the ten-year endgame had finally begun.'
          : '夜幕降临，整座城市没有人知道，这场持续十年的棋局今晚终于收网。';
        playTTSPreview(narrSample, v, 'narrator_preview', '旁白', 'narration', true);
      } else if (a === 'audition-sfx') {
        const s = state.shots[+b.dataset.idx];
        if (s) auditionSfxTrack(s.sfx, `sfx_${b.dataset.idx}`);
      } else if (a === 'audition-char') {
        const c = state.novelResult?.assets?.characters?.[+b.dataset.charIdx];
        if (c) playTTSPreview(sampleAuditionTextForChar(c), c.voice, `char_${b.dataset.charIdx}`, c.name, 'dialogue', true);
      } else if (a === 'audition-shot') {
        const s = state.shots[+b.dataset.idx];
        if (!s) return;
        const parsed = parseLineSpeakerClient(s.line);
        const spkName = s.speaker || parsed.speaker;
        const chars = state.novelResult?.assets?.characters || [];
        const matchedChar = chars.find((c) => c.name === spkName);
        const isNarr = s.lineType === 'narration' || spkName === '旁白' || spkName === '系统提示';
        const chosenVoice = isNarr ? (spkName === '系统提示' && (state.narratorVoice || 'fable') === 'fable' ? 'echo' : state.narratorVoice || 'fable') : matchedChar?.voice || 'alloy';
        playTTSPreview(s.line, chosenVoice, `shot_${b.dataset.idx}`, spkName, s.lineType || '', !!(isNarr || matchedChar?.voice), s.speed || null);
      } else if (a === 'fit-shot-dur') {
        const idx = +b.dataset.idx;
        if (state.shots[idx]) {
          pushShotUndo(`适配镜头 #${state.shots[idx].id} 台词时长`);
          state.shots[idx].duration = clampShotDuration(b.dataset.sec || 4);
          state.duration = totalPlannedSeconds();
          state.dirtyShots = true;
          saveDebounced();
          render();
        }
      } else if (a === 'fast-cut-empty') {
        pushShotUndo('批量将空镜快切设为 1.5s');
        (state.shots || []).forEach((s) => {
          if (!(s.line || '').trim() && (+s.duration || 4) > 2.0) {
            s.duration = 1.5;
          }
        });
        state.duration = totalPlannedSeconds();
        state.dirtyShots = true;
        saveDebounced();
        toast('✂️ 已将所有无台词空镜统一设为 1.5s 快切节奏！');
        render();
      } else if (a === 'fit-all-overpace') {
        pushShotUndo('批量适配超长台词时长');
        (state.shots || []).forEach((s) => {
          const p = estimateSpokenSec(s.line, s.speed);
          if (p.sec > (+s.duration || 4) + 0.35) {
            s.duration = Math.max(1.0, Math.round(p.sec * 2) / 2);
          }
        });
        state.duration = totalPlannedSeconds();
        state.dirtyShots = true;
        saveDebounced();
        toast('⚡ 已一键对齐本集所有超长台词的镜头时长！');
        render();
      } else if (a === 'add-shot-end') {
        pushShotUndo('末尾追加镜头');
        const lastShot = (state.shots || [])[state.shots.length - 1] || null;
        state.shots.push(
          createBlankShot(lastShot, {
            sceneId: lastShot?.sceneId || resolveFallbackSceneId('last'),
            duration: 3.5,
          })
        );
        renumberShots();
        state.expandedShotIdx = state.shots.length - 1;
        pendingFocusSelector = `[data-shot-i="${state.shots.length - 1}"][data-shot-k="line"]`;
        saveDebounced();
        render();
      } else if (a === 'shot-insert-above') {
        const idx = +b.dataset.idx;
        pushShotUndo(`在 #${state.shots[idx]?.id || idx + 1} 上方插镜`);
        const ref = state.shots[idx] || {};
        state.shots.splice(
          idx,
          0,
          createBlankShot(ref, {
            sceneId: ref.sceneId || resolveFallbackSceneId('first'),
            duration: 2.5,
            scene: `${splitSceneLocAndSize(ref.scene).loc}·近景`,
            camera: '快速切入',
            action: '镜头切入交代环境或前置动作细节',
          })
        );
        renumberShots();
        state.expandedShotIdx = idx;
        pendingFocusSelector = `[data-shot-i="${idx}"][data-shot-k="action"]`;
        saveDebounced();
        render();
      } else if (a === 'shot-insert-below') {
        const idx = +b.dataset.idx;
        pushShotUndo(`在 #${state.shots[idx]?.id || idx + 1} 下方插入反应特写`);
        const ref = state.shots[idx] || {};
        const allNames = (state.novelResult?.assets?.characters || []).map((c) => c.name).filter(Boolean);
        const curSpk = ref.speaker || parseLineSpeakerClient(ref.line).speaker;
        const rivalName = allNames.find((nm) => nm !== curSpk) || allNames[0] || '';
        const reactAction = rivalName ? `${rivalName}瞳孔微缩，脸色骤变露出震惊神情` : '人物瞳孔微缩，神情骤然紧绷';
        state.shots.splice(
          idx + 1,
          0,
          createBlankShot(ref, {
            sceneId: ref.sceneId || resolveFallbackSceneId('first'),
            duration: 2.0,
            scene: `${splitSceneLocAndSize(ref.scene).loc}·特写`,
            camera: '快速切入',
            sfx: 'boom',
            presentCharacters: rivalName ? [rivalName] : [],
            action: reactAction,
          })
        );
        renumberShots();
        state.expandedShotIdx = idx + 1;
        pendingFocusSelector = `[data-shot-i="${idx + 1}"][data-shot-k="action"]`;
        saveDebounced();
        render();
      } else if (a === 'shot-up') {
        const idx = +b.dataset.idx;
        if (idx > 0) {
          pushShotUndo(`上移镜头 #${state.shots[idx].id}`);
          [state.shots[idx - 1], state.shots[idx]] = [state.shots[idx], state.shots[idx - 1]];
          renumberShots();
          state.expandedShotIdx = idx - 1;
          pendingFocusSelector = `[data-action="shot-up"][data-idx="${idx - 1}"]`;
          saveDebounced();
          render();
        }
      } else if (a === 'shot-down') {
        const idx = +b.dataset.idx;
        if (idx < state.shots.length - 1) {
          pushShotUndo(`下移镜头 #${state.shots[idx].id}`);
          [state.shots[idx + 1], state.shots[idx]] = [state.shots[idx], state.shots[idx + 1]];
          renumberShots();
          state.expandedShotIdx = idx + 1;
          pendingFocusSelector = `[data-action="shot-down"][data-idx="${idx + 1}"]`;
          saveDebounced();
          render();
        }
      } else if (a === 'shot-dup') {
        const idx = +b.dataset.idx;
        pushShotUndo(`复制镜头 #${state.shots[idx].id}`);
        const copy = { ...state.shots[idx], uid: `u_${Date.now()}`, image: undefined, clip: undefined, audio: undefined, status: '待生成' };
        state.shots.splice(idx + 1, 0, copy);
        renumberShots();
        state.expandedShotIdx = idx + 1;
        pendingFocusSelector = `[data-action="shot-dup"][data-idx="${idx + 1}"]`;
        saveDebounced();
        render();
      } else if (a === 'shot-del') {
        const idx = +b.dataset.idx;
        if (state.shots.length > 1) {
          const delId = state.shots[idx]?.id || String(idx + 1);
          const delUid = state.shots[idx]?.uid;
          pushShotUndo(`删除镜头 #${delId}`);
          if (delUid) selectedShotUids.delete(delUid);
          state.shots.splice(idx, 1);
          renumberShots();
          saveDebounced();
          render();
          toast(`已删除镜头 #${delId}`, 'warn', 5500, '↩ 撤销恢复', () => popShotUndo());
        }
      } else if (a === 'redraw-shot') {
        redrawSingleShot(b.dataset.sid);
      } else if (a === 'close-lightbox') {
        closeLightboxClean();
      } else if (a === 'lb-prev' && lightboxState && lightboxState.idx > 0) {
        stopPreviewAudio();
        lightboxState.idx -= 1;
        renderModals();
      } else if (a === 'lb-next' && lightboxState && lightboxState.idx < state.shots.length - 1) {
        stopPreviewAudio();
        lightboxState.idx += 1;
        renderModals();
      } else if (a === 'lb-toggle-mode' && lightboxState) {
        lightboxState.mode = lightboxState.mode === 'clip' ? 'image' : 'clip';
        renderModals();
      } else if (a === 'apply-preset') {
        const cap = b.dataset.cap;
        state.modelConfigs[cap] = {
          ...(state.modelConfigs[cap] || {}),
          url: b.dataset.url || '',
          model: b.dataset.mod || '',
        };
        if (isKeylessBase(b.dataset.url)) {
          sessionKeys[cap] = '';
          saveSessionKeys();
        }
        save();
        toast(`已填入预设「${b.textContent}」，${isKeylessBase(b.dataset.url) ? '免 Key 可直接保存使用' : '请填写 API Key 后点测试连接'}`);
        render();
      } else if (a === 'toggle-key-vis') {
        const cap = b.dataset.cap;
        keyVisible[cap] = !keyVisible[cap];
        render();
      } else if (a === 'test-model') {
        testModelCard(b.dataset.cap);
      } else if (a === 'clear-keys') {
        sessionKeys = { text: '', image: '', video: '', tts: '' };
        saveSessionKeys();
        Object.values(state.modelConfigs || {}).forEach((m) => {
          m.hasKey = false;
        });
        save();
        toast('已清除保存的所有 API Key');
        render();
      } else if (a === 'fill-free') {
        Object.keys(FREE_MODELS).forEach((k) => {
          state.modelConfigs[k] = { ...FREE_MODELS[k], hasKey: false };
          sessionKeys[k] = '';
        });
        saveSessionKeys();
        save();
        toast('✅ 已恢复全部内置免费网关配置');
        render();
      } else if (a === 'save-models') {
        saveModelSettings();
      }
    };
  });
}

function saveModelSettings() {
  document.querySelectorAll('.field-invalid').forEach((x) => x.classList.remove('field-invalid'));
  const hasVideoInput = !!((state.modelConfigs.video?.url || '').trim() || (state.modelConfigs.video?.model || '').trim());
  const coreCaps = hasVideoInput ? ['text', 'image', 'tts', 'video'] : ['text', 'image', 'tts'];
  for (const cap of coreCaps) {
    const uEl = document.querySelector(`[data-model="${cap}"][data-field="url"]`);
    const mEl = document.querySelector(`[data-model="${cap}"][data-field="model"]`);
    const sEl = document.querySelector(`[data-secret="${cap}"]`);
    const uVal = (state.modelConfigs[cap]?.url || '').trim();
    const mVal = (state.modelConfigs[cap]?.model || '').trim();
    const sVal = (sessionKeys[cap] || '').trim();

    if (!uVal || !/^https?:\/\//i.test(uVal)) {
      uEl?.classList.add('field-invalid');
      toast(`请为「${cap}」填写以 http:// 或 https:// 开头的服务地址`, 'error');
      uEl?.focus();
      return;
    }
    if (!mVal) {
      mEl?.classList.add('field-invalid');
      toast(`请填写「${cap}」的模型名称`, 'error');
      mEl?.focus();
      return;
    }
    if (!isKeylessBase(uVal) && !sVal) {
      sEl?.classList.add('field-invalid');
      toast(`远程商业服务「${cap}」需填写 API Key（或点击上方预设切回免费网关）`, 'warn');
      sEl?.focus();
      return;
    }
  }
  Object.keys(state.modelConfigs).forEach((k) => {
    state.modelConfigs[k].hasKey = !!(sessionKeys[k] || '').trim();
  });
  saveSessionKeys();
  save();
  toast('✅ 模型配置已保存生效');
  renderSafeIfIdle();
}

function bind() {
  document.querySelectorAll('[data-page]').forEach((b) => {
    b.onclick = async () => {
      const targetPage = b.dataset.page;
      if (state.fullscreenPlayer) state.fullscreenPlayer = false;
      await syncBeforeLeave();
      state.page = targetPage;
      save();
      render();
      window.scrollTo({ top: 0, behavior: 'instant' });
    };
  });

  document.querySelectorAll('[data-nav-only]').forEach((b) => {
    b.onclick = async () => {
      const targetPage = b.dataset.navOnly;
      if (state.fullscreenPlayer) state.fullscreenPlayer = false;
      await syncBeforeLeave();
      state.page = targetPage;
      save();
      render();
      window.scrollTo({ top: 0, behavior: 'instant' });
    };
  });

  document.querySelectorAll('[data-role="project-select"]').forEach((sel) => {
    sel.onchange = () => {
      if (sel.value) loadProjectById(sel.value);
    };
  });

  const novelFileIn = document.getElementById('import-novel-file');
  if (novelFileIn) {
    novelFileIn.onchange = () => {
      if (novelFileIn.files?.[0]) handleLocalNovelFile(novelFileIn.files[0]);
    };
  }

  const novelTa = document.getElementById('novel-text');
  if (novelTa) {
    novelTa.oncompositionstart = () => {
      isImeComposing = true;
    };
    novelTa.oncompositionend = () => {
      state.novelText = novelTa.value;
      state.dirtySourceText = true;
      const cnt = document.getElementById('novel-char-count');
      if (cnt) cnt.textContent = novelTa.value.trim().length.toLocaleString();
      saveDebounced(true);
    };
    novelTa.onpaste = (ev) => {
      const pasted = (ev.clipboardData?.getData('text') || '').trim();
      if (!(novelTa.value || '').trim() && pasted && isBareUrlInput(pasted)) {
        ev.preventDefault();
        toast('检测到您粘贴的是网页链接而非小说正文，请复制章节文字内容粘贴，或点击「导入本地小说 (.txt/.md)」', 'warn', 4800);
      }
    };
    novelTa.ondragover = (ev) => {
      ev.preventDefault();
      novelTa.classList.add('drop-target');
    };
    novelTa.ondragleave = () => {
      novelTa.classList.remove('drop-target');
    };
    novelTa.ondrop = (ev) => {
      ev.preventDefault();
      novelTa.classList.remove('drop-target');
      const f = ev.dataTransfer?.files?.[0];
      if (f) handleLocalNovelFile(f);
    };
  }

  const bgmFileIn = document.getElementById('upload-bgm-input');
  if (bgmFileIn) {
    bgmFileIn.onchange = () => {
      if (bgmFileIn.files?.[0]) uploadCustomBgmFile(bgmFileIn.files[0]);
    };
  }

  document.querySelectorAll('[data-upload-char]').forEach((inp) => {
    inp.onchange = () => {
      if (inp.files?.[0]) uploadCharacterPortrait(inp.dataset.uploadChar, inp.files[0]);
    };
  });

  const refreshModelCardLiveDOM = (id) => {
    const st = modelStateStatus(id);
    const badgeEl = document.querySelector(`[data-model-badge="${id}"]`);
    if (badgeEl) {
      badgeEl.className = `badge ${st.code === 'missing_key' ? 'warn' : st.code !== 'empty' ? 'ok' : ''}`;
      badgeEl.textContent = st.label;
    }
    const cfgItem = (state.modelConfigs || {})[id] || {};
    const hasBoth = !!(cfgItem.url && cfgItem.model);
    const testBtn = document.querySelector(`[data-action="test-model"][data-cap="${id}"]`);
    const optHint = document.querySelector(`[data-model-opt-hint="${id}"]`);
    if (testBtn && id === 'video') testBtn.style.display = hasBoth ? 'inline-flex' : 'none';
    if (optHint && id === 'video') optHint.style.display = hasBoth ? 'none' : 'inline';
  };

  document.querySelectorAll('[data-model]').forEach((el) => {
    el.oninput = () => {
      const id = el.dataset.model;
      const field = el.dataset.field;
      state.modelConfigs[id] = state.modelConfigs[id] || {};
      state.modelConfigs[id][field] = el.value.trim();
      refreshModelCardLiveDOM(id);
      saveDebounced();
    };
  });
  document.querySelectorAll('[data-secret]').forEach((el) => {
    el.oninput = () => {
      const id = el.dataset.secret;
      sessionKeys[id] = el.value.trim().replace(/^Bearer\s+/i, '');
      saveSessionKeys();
      refreshModelCardLiveDOM(id);
    };
  });

  document.querySelectorAll('[data-bind]').forEach((el) => {
    const field = el.dataset.bind;
    const handleBind = (ev) => {
      if (field === 'novelText' && isImeComposing && ev?.type === 'input') return;
      state.hasEditedDraft = true;
      if (field === 'duration' || field === 'targetDuration') {
        const raw = +el.value;
        if (!Number.isNaN(raw) && raw > 0) {
          state.targetDuration = raw;
          if (!state.novelResult?.projectId) state.duration = raw;
        }
      } else if (field === 'episodeCount' || field === 'batchEpisodeCount') {
        const raw = +el.value;
        if (!Number.isNaN(raw) && raw >= 1) {
          const clampedEp = Math.min(24, Math.max(1, Math.round(raw)));
          state.batchEpisodeCount = clampedEp;
          if (!state.novelResult?.projectId) state.episodeCount = clampedEp;
        }
      } else if (field === 'chapterStart' || field === 'chapterEnd') {
        const raw = Math.max(1, parseInt(el.value, 10) || 1);
        state[field] = raw;
        if (field === 'chapterStart' && state.chapterEnd < raw) state.chapterEnd = raw;
        if (field === 'chapterEnd' && state.chapterStart > raw) state.chapterStart = raw;
        saveDebounced(true);
        render();
        return;
      } else if (field === 'modelTimeoutSec') {
        const raw = parseInt(el.value, 10);
        if (!Number.isNaN(raw)) state.modelTimeoutSec = Math.min(600, Math.max(30, raw));
      } else {
        state[field] = el.value;
        if (field === 'novelText') {
          state.dirtySourceText = true;
          const trimmedLen = el.value.trim().length;
          const cnt = document.getElementById('novel-char-count');
          if (cnt) cnt.textContent = trimmedLen.toLocaleString();
          saveDebounced(true);
          return;
        }
        if (field === 'genre') {
          state.style = styleForGenre(el.value);
          state.negativePrompt = '';
          const styleInput = document.querySelector('#novel-style');
          if (styleInput) styleInput.value = state.style;
        }
        if (field === 'style') {
          state.negativePrompt = '';
        }
        if (['title', 'logline', 'style', 'negativePrompt', 'narratorVoice'].includes(field)) {
          state.dirtyShots = true;
          if (field === 'logline') state.dirtyScript = true;
        }
      }
      saveDebounced();
    };
    el.oninput = handleBind;
    el.onchange = handleBind;
  });

  document.querySelectorAll('[data-bible-k]').forEach((el) => {
    el.oninput = () => {
      const k = el.dataset.bibleK;
      if (k === 'logline') state.logline = el.value;
      if (state.novelResult?.storyBible) state.novelResult.storyBible[k] = el.value;
      state.dirtyScript = true;
      saveDebounced();
    };
  });
  document.querySelectorAll('[data-script-k]').forEach((el) => {
    el.oninput = () => {
      const k = el.dataset.scriptK;
      if (state.novelResult?.script) state.novelResult.script[k] = el.value;
      state.dirtyScript = true;
      saveDebounced();
    };
  });
  document.querySelectorAll('[data-scene-i]').forEach((el) => {
    el.oninput = () => {
      const idx = +el.dataset.sceneI;
      const k = el.dataset.sceneK;
      const sc = state.novelResult?.script?.scenes?.[idx];
      if (!sc) return;
      sc[k] = k === 'duration' ? Math.max(2, Math.min(120, parseFloat(el.value) || 8)) : el.value;
      if (sc.id) dirtySceneIds.add(sc.id);
      state.dirtyScript = true;
      saveDebounced();
    };
  });

  document.querySelectorAll('[data-opt]').forEach((el) => {
    const evt = el.type === 'range' ? 'oninput' : 'onchange';
    el[evt] = () => {
      const k = el.dataset.opt;
      state[k] = el.type === 'checkbox' ? el.checked : Number.isNaN(+el.value) ? el.value : +el.value;
      if (k === 'rememberKeysOnDevice') saveSessionKeys();
      if (
        state.autopilot &&
        ['burnSubtitles', 'bgmEnabled', 'bgmStyle', 'bgmVolume', 'speechSpeed', 'subtitlePos', 'subtitleSpeakerMode', 'titleOverlay', 'endingCard', 'i2vMode', 'useRefImages'].includes(k)
      ) {
        state.autopilot.stale = true;
      }
      if (state.novelResult?.projectId) state.dirtyShots = true;
      patchAutopilotStaleBadgeDOM();
      saveDebounced();
      if (k === 'bgmVolume') {
        const volSpan = document.getElementById('bgm-vol-val');
        if (volSpan) volSpan.textContent = `${Math.round((+state.bgmVolume || 0.26) * 100)}%`;
        return;
      }
      if (k === 'speechSpeed' && state.page === 'storyboard') {
        render();
        return;
      }
      if (k === 'appendEpisodes') {
        renderSafeIfIdle();
      }
    };
  });

  document.querySelectorAll('[data-char-idx]').forEach((el) => {
    const idx = +el.dataset.charIdx;
    const k = el.dataset.charK;
    const applyCharField = (commitRename = false) => {
      const chars = state.novelResult?.assets?.characters;
      if (!chars || !chars[idx]) return;
      if (k === 'name' && !commitRename) {
        // 角色改名仅在失焦/回车 (onchange) 时写入状态并触发全局分镜联动，彻底阻断前序 autoSyncTimer 泄漏半截名！
        return;
      }
      const val = el.type === 'checkbox' ? el.checked : k === 'seed' ? +el.value || 1000001 : el.value;
      chars[idx][k] = val;
      if (k === 'prompt') chars[idx].customPrompt = true;
      if (state.novelResult?.storyBible?.characters?.[idx] && k !== 'prompt') {
        state.novelResult.storyBible.characters[idx][k] = val;
      }
      state.dirtyShots = true;
      saveDebounced();
    };
    el.oninput = () => applyCharField(false);
    el.onchange = () => applyCharField(true);
  });

  document.querySelectorAll('[data-char-outfit-idx]').forEach((el) => {
    el.oninput = () => {
      const idx = +el.dataset.charOutfitIdx;
      const ep = el.dataset.ep || '1';
      const chars = state.novelResult?.assets?.characters;
      if (!chars || !chars[idx]) return;
      chars[idx].episodeOutfits = chars[idx].episodeOutfits || {};
      if (el.value.trim()) chars[idx].episodeOutfits[ep] = el.value.trim();
      else delete chars[idx].episodeOutfits[ep];
      state.dirtyShots = true;
      saveDebounced();
    };
  });

  // 分镜筛选、搜索、多选与快速移动绑定
  document.querySelectorAll('[data-sb-filter]').forEach((sel) => {
    sel.onchange = () => {
      const fType = sel.dataset.sbFilter;
      if (fType === 'speaker') state.sbFilterSpeaker = sel.value;
      else if (fType === 'status') state.sbFilterStatus = sel.value;
      render();
    };
  });

  const sbSearchIn = document.getElementById('sb-search-input');
  if (sbSearchIn) {
    const applySbSearch = () => {
      state.sbSearchQuery = sbSearchIn.value;
      const caret = sbSearchIn.selectionStart ?? sbSearchIn.value.length;
      pendingFocusSelector = { selector: '#sb-search-input', caret };
      render();
    };
    sbSearchIn.oncompositionstart = () => {
      isImeComposing = true;
    };
    sbSearchIn.oncompositionend = () => {
      applySbSearch();
    };
    sbSearchIn.oninput = () => {
      if (!isImeComposing) applySbSearch();
    };
  }

  document.querySelectorAll('[data-shot-sel]').forEach((chk) => {
    chk.onchange = () => {
      const uid = chk.dataset.shotSel;
      if (chk.checked) selectedShotUids.add(uid);
      else selectedShotUids.delete(uid);
      render();
    };
  });

  document.querySelectorAll('[data-batch-apply]').forEach((sel) => {
    sel.onchange = () => {
      const field = sel.dataset.batchApply;
      const val = sel.value;
      if (!val || !selectedShotUids.size) return;
      pushShotUndo(`批量修改 ${selectedShotUids.size} 镜 ${field === 'sfx' ? '音效' : '转场'}`);
      (state.shots || []).forEach((s) => {
        if (selectedShotUids.has(s.uid)) s[field] = val;
      });
      state.dirtyShots = true;
      saveDebounced();
      toast(`✅ 已批量应用至 ${selectedShotUids.size} 个镜头`);
      render();
    };
  });

  document.querySelectorAll('[data-shot-move]').forEach((sel) => {
    sel.onchange = () => {
      const fromIdx = +sel.dataset.shotMove;
      const toIdx = +sel.value;
      if (Number.isNaN(toIdx) || fromIdx === toIdx || !state.shots[fromIdx]) return;
      pushShotUndo(`移动镜头 #${state.shots[fromIdx].id} 至 #${String(toIdx + 1).padStart(3, '0')}`);
      const [moved] = state.shots.splice(fromIdx, 1);
      state.shots.splice(toIdx, 0, moved);
      renumberShots();
      state.expandedShotIdx = toIdx;
      pendingFocusSelector = `[data-shot-move="${toIdx}"]`;
      saveDebounced();
      render();
    };
  });

  document.querySelectorAll('[data-shot-i]').forEach((el) => {
    const idx = +el.dataset.shotI;
    const k = el.dataset.shotK;
    const handler = () => {
      const shot = state.shots[idx];
      if (!shot) return;
      if (['scene', 'sceneLoc', 'action', 'line', 'imagePrompt'].includes(k)) {
        pushTextEditUndoOnce(idx, k);
      }
      if (k === 'duration') {
        const v = parseFloat(el.value);
        if (!Number.isNaN(v) && v >= 0.5) {
          shot.duration = Math.min(60, Math.round(v * 10) / 10);
          state.duration = totalPlannedSeconds();
        }
      } else if (k === 'sceneLoc' || k === 'sceneSize') {
        const cur = splitSceneLocAndSize(shot.scene);
        const nextLoc = k === 'sceneLoc' ? el.value.trim() || '现场' : cur.loc;
        const nextSz = k === 'sceneSize' ? el.value.trim() || '中景' : cur.size;
        shot.scene = `${nextLoc}·${nextSz}`;
      } else if (k === 'speed') {
        if (el.value.trim() === '') {
          shot.speed = null;
        } else {
          const sv = parseFloat(el.value);
          shot.speed = !Number.isNaN(sv) ? Math.min(1.6, Math.max(0.7, Math.round(sv * 100) / 100)) : null;
        }
      } else if (k === 'padAfter' || k === 'pauseAfter') {
        const pv = parseFloat(el.value);
        const pClamped = !Number.isNaN(pv) && pv > 0 ? Math.min(3.0, Math.max(0.0, Math.round(pv * 100) / 100)) : 0;
        shot.pauseAfter = pClamped;
        shot.padAfter = pClamped;
      } else {
        shot[k] = el.value;
        if (k === 'imagePrompt') shot.customPrompt = true;
        if (k === 'line') {
          const parsed = parseLineSpeakerClient(el.value);
          if (parsed.speaker && isKnownShotSpeakerCandidate(parsed.speaker, parsed)) {
            shot.speaker = parsed.speaker;
            const spkSel = document.querySelector(`select[data-shot-i="${idx}"][data-shot-k="speaker"]`);
            if (spkSel) {
              if (![...spkSel.options].some((o) => o.value === parsed.speaker)) {
                const dynOpt = document.createElement('option');
                dynOpt.value = parsed.speaker;
                dynOpt.textContent = parsed.speaker;
                spkSel.append(dynOpt);
              }
              spkSel.value = parsed.speaker;
            }
          }
          if (parsed.lineType && (parsed.isNarr || parsed.hasExplicitOs || isKnownShotSpeakerCandidate(parsed.speaker, parsed))) {
            shot.lineType = parsed.lineType;
            const ltSel = document.querySelector(`select[data-shot-i="${idx}"][data-shot-k="lineType"]`);
            if (ltSel) ltSel.value = parsed.lineType;
          }
        }
      }
      state.dirtyShots = true;
      saveDebounced();
      patchStoryboardToolbarDOM();

      if (k === 'line' || k === 'duration' || k === 'speed') {
        const box = document.querySelector(`[data-pace-box="${idx}"]`);
        if (box) {
          const info = renderPaceHintInner(shot, idx);
          box.classList.toggle('over', info.overPace);
          box.innerHTML = info.html;
          bindActionButtons(box);
        }
      }
    };
    el.oninput = handler;
    el.onchange = handler;
    if (k === 'duration') {
      el.onblur = () => {
        const clamped = clampShotDuration(el.value);
        if (parseFloat(el.value) !== clamped) {
          el.value = String(clamped);
          state.shots[idx].duration = clamped;
          state.duration = totalPlannedSeconds();
          saveDebounced();
          patchStoryboardToolbarDOM();
        }
      };
    }
  });

  const bindKeyActivate = (el, fn) => {
    el.onclick = fn;
    el.onkeydown = (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        fn();
      }
    };
  };

  document.querySelectorAll('[data-shot-lightbox]').forEach((el) => {
    bindKeyActivate(el, () => {
      lastModalTriggerEl = `[data-shot-lightbox="${el.dataset.shotLightbox}"]`;
      lightboxState = { idx: +el.dataset.shotLightbox, mode: 'image' };
      renderModals();
    });
  });
  document.querySelectorAll('[data-shot-clip]').forEach((el) => {
    el.onclick = () => {
      lastModalTriggerEl = `[data-shot-clip="${el.dataset.shotClip}"]`;
      lightboxState = { idx: +el.dataset.shotClip, mode: 'clip' };
      renderModals();
    };
  });
  document.querySelectorAll('[data-lightbox-url]').forEach((el) => {
    bindKeyActivate(el, () => {
      lastModalTriggerEl = el.dataset.lbId ? `[data-lb-id="${el.dataset.lbId}"]` : null;
      lightboxState = { idx: -1, mode: 'image', url: el.dataset.lightboxUrl, title: el.dataset.lightboxTitle };
      renderModals();
    });
  });

  document.querySelectorAll('.recent-proj-card[data-pid]').forEach((el) => {
    el.onkeydown = (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        loadProjectById(el.dataset.pid);
      }
    };
  });

  bindActionButtons(document.getElementById('app') || document);
}

// 全局输入法组词状态跟踪（防 WebKit 后置 Escape 误关弹窗及节点销毁卡死）
window.addEventListener('compositionstart', () => {
  if (imeComposeClearTimer) {
    clearTimeout(imeComposeClearTimer);
    imeComposeClearTimer = null;
  }
  isImeComposing = true;
});
window.addEventListener('compositionend', () => {
  if (imeComposeClearTimer) clearTimeout(imeComposeClearTimer);
  imeComposeClearTimer = setTimeout(() => {
    isImeComposing = false;
    imeComposeClearTimer = null;
  }, 35);
});
window.addEventListener('focusout', () => {
  isImeComposing = false;
});

// 全局高阶键盘快捷键路由（IME 防误触 + 弹窗叠层 Tab 焦点环 + Esc / ← → / Ctrl+S / Ctrl+Z / Ctrl+Y / Alt+1~7 / Alt+↑↓）
window.addEventListener('keydown', (e) => {
  if (e.isComposing || isImeComposing || e.keyCode === 229) return;
  const active = document.activeElement;
  const inField = active && ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName);
  const hasOverlayModal = !!(confirmDialogState || lightboxState || projectDrawerOpen);

  if (e.key === 'Tab' && hasOverlayModal) {
    const modalContainer = confirmDialogState
      ? document.querySelector('#modal-root .confirm-modal-box')
      : lightboxState
      ? document.querySelector('#modal-root .lightbox-box')
      : document.querySelector('#modal-root .drawer-box');
    if (modalContainer) {
      const focusables = Array.from(
        modalContainer.querySelectorAll('button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), video[controls], [tabindex]:not([tabindex="-1"])')
      ).filter((el) => el.offsetParent !== null || el.getClientRects().length > 0);
      if (focusables.length > 0) {
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && (active === first || active === modalContainer || !modalContainer.contains(active))) {
          e.preventDefault();
          last.focus();
          return;
        }
        if (!e.shiftKey && (active === last || !modalContainer.contains(active))) {
          e.preventDefault();
          first.focus();
          return;
        }
      }
    }
  }

  if (e.key === 'Escape') {
    if (confirmDialogState) {
      e.preventDefault();
      closeConfirmModal(false);
      return;
    }
    if (lightboxState) {
      e.preventDefault();
      closeLightboxClean();
      return;
    }
    if (projectDrawerOpen) {
      e.preventDefault();
      projectDrawerOpen = false;
      renderModals();
      return;
    }
    if (state.fullscreenPlayer) {
      e.preventDefault();
      toggleFullscreenPlayerInPlace(true);
      return;
    }
    if (pendingAdaptChoice) {
      e.preventDefault();
      pendingAdaptChoice = null;
      render();
      return;
    }
    if (previewAudio && !previewAudio.paused) {
      stopPreviewAudio();
      toast('⏹ 已停止语音/配乐试听');
    }
    return;
  }

  if (lightboxState && !inField && !confirmDialogState) {
    if (e.key === 'ArrowLeft' && lightboxState.idx > 0) {
      e.preventDefault();
      stopPreviewAudio();
      lightboxState.idx -= 1;
      renderModals();
      return;
    }
    if (e.key === 'ArrowRight' && lightboxState.idx >= 0 && lightboxState.idx < (state.shots || []).length - 1) {
      e.preventDefault();
      stopPreviewAudio();
      lightboxState.idx += 1;
      renderModals();
      return;
    }
  }

  if (hasOverlayModal) return;

  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault();
    flushSave();
    if (state.page === 'models') saveModelSettings();
    else syncProjectToBackend(false);
    return;
  }

  if ((e.ctrlKey || e.metaKey) && !inField && state.page === 'storyboard') {
    if (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z')) {
      e.preventDefault();
      popShotRedo();
      return;
    }
    if (!e.shiftKey && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      popShotUndo();
      return;
    }
  }

  if ((e.ctrlKey || e.metaKey) && !inField && state.page === 'novel' && !e.shiftKey && e.key.toLowerCase() === 'z') {
    e.preventDefault();
    popSceneUndo();
    return;
  }

  if (e.altKey && !e.ctrlKey && !e.metaKey) {
    const num = parseInt(e.key, 10);
    if (num >= 1 && num <= NAV_ITEMS.length) {
      e.preventDefault();
      const targetPage = NAV_ITEMS[num - 1][0];
      if (state.fullscreenPlayer) state.fullscreenPlayer = false;
      syncBeforeLeave().finally(() => {
        state.page = targetPage;
        save();
        render();
        window.scrollTo({ top: 0, behavior: 'instant' });
      });
      return;
    }
    if (state.page === 'storyboard' && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      const curIdxAttr = active?.dataset?.shotI;
      const baseIdx = curIdxAttr !== undefined ? +curIdxAttr : state.expandedShotIdx || 0;
      const nextIdx = e.key === 'ArrowDown' ? Math.min((state.shots || []).length - 1, baseIdx + 1) : Math.max(0, baseIdx - 1);
      if (state.shots?.[nextIdx]) {
        e.preventDefault();
        if (window.innerWidth <= 760 && state.expandedShotIdx !== nextIdx) {
          state.expandedShotIdx = nextIdx;
          pendingFocusSelector = `[data-shot-i="${nextIdx}"][data-shot-k="line"]`;
          render();
        } else {
          document.querySelector(`[data-shot-i="${nextIdx}"][data-shot-k="line"]`)?.focus();
        }
      }
      return;
    }
  }

  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && active?.id === 'novel-text') {
    e.preventDefault();
    submitNovel({ forceFastTemplate: false });
  }
});

if (window.matchMedia) {
  try {
    window.matchMedia('(max-width: 760px)').addEventListener('change', () => renderSafeIfIdle());
  } catch (_e) {}
}

// 启动初始化：优先渲染首屏 -> 恢复 IndexedDB 分离长稿与服务端最新剧目快照 -> 同步批量队列与剧目库
render();

(async function bootstrapWorkspace() {
  try {
    const idbSnap = await idbGetWorkspace();
    if (idbSnap) {
      if (idbSnap.novelText && (!state.novelText || (!state.currentProjectId && idbSnap.novelText.length > state.novelText.length))) {
        state.novelText = idbSnap.novelText;
      }
      if (!state.novelResult && idbSnap.novelResult && idbSnap.currentProjectId === state.currentProjectId) {
        state.novelResult = idbSnap.novelResult;
        if (Array.isArray(idbSnap.shots) && idbSnap.shots.length) state.shots = idbSnap.shots;
      }
    }
    const targetPid = state.currentProjectId || state.novelResult?.projectId;
    if (targetPid) {
      const resp = await apiFetch(`${API_BASE}/api/projects/${encodeURIComponent(targetPid)}`, { headers: { Accept: 'application/json' } });
      if (resp.ok) {
        const serverProj = await resp.json();
        applyProjectToState(serverProj);
        if (serverProj.activeJob && serverProj.activeJob.status === 'running') {
          state.autopilot = serverProj.activeJob;
          pollJob(serverProj.activeJob.jobId, serverProj.projectId, serverProj.activeJob.episode || serverProj.activeEpisode || 1);
        } else if (serverProj.latestJob && serverProj.latestJob.status === 'failed' && state.autopilot?.status === 'running') {
          state.autopilot = serverProj.latestJob;
        }
        if (serverProj.batchState && ['running', 'partial', 'failed'].includes(serverProj.batchState.status)) {
          batchAutopilot = serverProj.batchState;
          if (serverProj.batchState.status === 'running') pollBatchAutopilot(serverProj.projectId);
        }
      } else if (resp.status === 404) {
        state.currentProjectId = '';
        state.novelResult = null;
        state.autopilot = null;
        save();
      }
    }
    await refreshProjectList();
    renderSafeIfIdle();
  } catch (_e) {
    refreshProjectList();
  }
})();
