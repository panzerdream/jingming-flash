<script setup>
import { ref, nextTick, onMounted, watch } from 'vue'
import { marked } from 'marked'
import { useUserStore } from './stores/user'

marked.setOptions({ breaks: true, gfm: true })

// 生产环境通过 import.meta.env.VITE_API_BASE 配置 API 前缀（如 /jingming/api）
const API_BASE = import.meta.env.VITE_API_BASE || '/api'

const userStore = useUserStore()

const messages = ref([])
const inputText = ref('')
const isLoading = ref(false)
const sessionId = ref('')
const streamingContent = ref('')
const currentIntent = ref(null)
const chatContainer = ref(null)

// Login modal
const showLogin = ref(false)
const isRegisterMode = ref(false)
const loginUsername = ref('')
const loginPassword = ref('')
const loginError = ref('')

// Conversation switcher
const showConvMenu = ref(false)

const quickQuestions = [
  { emoji: '🎭', label: '人物', query: '阿比盖尔喜欢什么礼物？' },
  { emoji: '📦', label: '物品', query: '上古水果怎么种？' },
  { emoji: '🎪', label: '节日', query: '花舞节是什么时候？' },
  { emoji: '📖', label: '攻略', query: '第一年春天应该做什么？' },
  { emoji: '💬', label: '闲聊', query: '今天在星露谷天气真好！' },
]

const welcomeMessages = [
  { role: 'bot', content: `🌾 **欢迎来到星露谷！**\n\n我是**景明**，你的星露谷百事通助手。\n\n有什么想了解的吗？\n- 🎭 想知道某个村民的喜好？\n- 📦 想查某个物品的用途？\n- 📖 需要攻略建议？\n\n尽管问我吧！` },
]

onMounted(async () => {
  messages.value = [...welcomeMessages]
  await userStore.fetchMe()
  if (userStore.isLoggedIn) {
    await userStore.fetchConversations()
  }
})

function sendMessage() {
  const text = inputText.value.trim()
  if (!text || isLoading.value) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  isLoading.value = true
  streamingContent.value = ''
  currentIntent.value = null
  scrollToBottom()

  const botMsg = { role: 'bot', content: '', intent: null }
  messages.value.push(botMsg)
  const botIndex = messages.value.length - 1

  const xhr = new XMLHttpRequest()
  xhr.open('POST', `${API_BASE}/query`, true)
  xhr.setRequestHeader('Content-Type', 'application/json')
  if (userStore.token) {
    xhr.setRequestHeader('Authorization', `Bearer ${userStore.token}`)
  }

  let lastLen = 0
  let buffer = ''

  xhr.onprogress = () => {
    const newText = xhr.responseText.substring(lastLen)
    lastLen = xhr.responseText.length
    buffer += newText
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''
    for (const line of lines) {
      if (!line.startsWith('data: ')) continue
      try {
        const data = JSON.parse(line.slice(6))
        handleSSE(data, botIndex)
      } catch (e) {}
    }
  }

  xhr.onload = () => {
    if (buffer) {
      const line = buffer.trim()
      if (line.startsWith('data: ')) {
        try { handleSSE(JSON.parse(line.slice(6)), botIndex) } catch (e) {}
      }
    }
    isLoading.value = false
    streamingContent.value = ''
    if (userStore.isLoggedIn && userStore.currentConvId) {
      userStore.fetchConversations()
    }
  }

  xhr.onerror = () => {
    if (!messages.value[botIndex].content) {
      messages.value[botIndex].content = '😢 网络出错了，请稍后再试~'
    }
    isLoading.value = false
    streamingContent.value = ''
  }

  xhr.send(JSON.stringify({
    query: text,
    conversation_id: userStore.currentConvId,
  }))
}

function handleSSE(data, botIndex) {
  if (data.type === 'intent') {
    currentIntent.value = data.data
    messages.value[botIndex].intent = data.data.category
  } else if (data.type === 'chunk') {
    messages.value[botIndex].content += data.data
    streamingContent.value = messages.value[botIndex].content
    scrollToBottom()
  } else if (data.type === 'done') {
    if (data.session_id) sessionId.value = data.session_id
  } else if (data.type === 'error') {
    messages.value[botIndex].content = `😢 ${data.data}`
  }
}

async function scrollToBottom() {
  await nextTick()
  if (chatContainer.value) {
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
}

function handleKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendMessage()
  }
}

function renderMarkdown(text) {
  if (!text) return ''
  return marked(text)
}

function getIntentIcon(category) {
  const map = { '人物': '🎭', '物品': '📦', '攻略': '📖', '闲聊': '💬' }
  return map[category] || '💬'
}

function getIntentLabel(category) {
  const map = { '人物': '人物查询', '物品': '物品查询', '攻略': '攻略指南', '闲聊': '轻松闲聊' }
  return map[category] || '未知'
}

function quickAsk(query) {
  inputText.value = query
  sendMessage()
}

// ===== 根据实际时间自动切换背景主题 =====
function getTimeBasedTheme() {
  const h = new Date().getHours()
  if (h >= 6 && h < 12) return 'light'    // 早晨 → 明亮
  if (h >= 12 && h < 18) return 'summer'  // 下午 → 温暖
  return 'night'                           // 18:00~5:59 → 星空
}

const currentTheme = ref(getTimeBasedTheme())

onMounted(() => {
  document.documentElement.dataset.theme = currentTheme.value
  // 每小时检查一次，自动切换
  setInterval(() => {
    const newTheme = getTimeBasedTheme()
    if (newTheme !== currentTheme.value) {
      currentTheme.value = newTheme
      document.documentElement.dataset.theme = newTheme
    }
  }, 60000)
})

// ===== 登录相关 =====
async function handleLogin() {
  loginError.value = ''
  try {
    if (isRegisterMode.value) {
      await userStore.register(loginUsername.value, loginPassword.value)
    } else {
      await userStore.login(loginUsername.value, loginPassword.value)
    }
    showLogin.value = false
    loginUsername.value = ''
    loginPassword.value = ''
    if (!userStore.currentConvId) {
      await userStore.createConversation()
    }
  } catch (e) {
    loginError.value = e.message || '登录失败'
  }
}

function doLogout() {
  userStore.logout()
  messages.value = [...welcomeMessages]
}

async function switchConversation(id) {
  showConvMenu.value = false
  userStore.setCurrentConv(id)
  const conv = await userStore.loadConversation(id)
  if (conv && conv.messages) {
    messages.value = conv.messages.map(m => ({
      role: m.role === 'assistant' ? 'bot' : m.role,
      content: m.content,
      intent: m.intent || null,
    }))
    scrollToBottom()
  } else {
    messages.value = [...welcomeMessages]
  }
}

async function createNewConversation() {
  showConvMenu.value = false
  await userStore.createConversation('新对话')
  messages.value = [...welcomeMessages]
}
</script>

<template>
  <div class="game-container">
    <div class="dirt-overlay"></div>

    <header class="game-header">
      <div class="header-decoration">
        <span class="pixel-icon">🐓</span>
        <span class="pixel-icon">🌾</span>
      </div>
      <div class="header-center">
        <h1 class="game-title">
          <span class="title-star">⭐</span>
          星露谷百事通
          <span class="title-star">⭐</span>
        </h1>
        <p class="game-subtitle">· 景明 ·</p>
      </div>
      <div class="header-right" style="display:flex;align-items:center;gap:8px;">
        <template v-if="userStore.isLoggedIn">
          <div class="conv-menu-wrapper">
            <button class="pixel-btn tag-btn" @click="showConvMenu = !showConvMenu" style="font-size:11px;padding:4px 8px;">
              📜 会话
            </button>
            <div v-if="showConvMenu" class="conv-dropdown">
              <div class="conv-item" @click="createNewConversation">➕ 新建会话</div>
              <div v-for="conv in userStore.conversations" :key="conv.id"
                   class="conv-item" :class="{active: userStore.currentConvId === conv.id}"
                   @click="switchConversation(conv.id)">
                {{ conv.title }}
              </div>
            </div>
          </div>
          <span style="font-size:11px;color:var(--p-parchment);">{{ userStore.user?.username }}</span>
          <button class="pixel-btn tag-btn" @click="doLogout" style="font-size:11px;padding:4px 8px;">退出</button>
        </template>
        <button v-else class="pixel-btn tag-btn" @click="showLogin = true" style="font-size:11px;padding:4px 8px;">🔑 登录</button>
      </div>
    </header>

    <div class="hud-bar">
      <div class="hud-item">
        <span class="hud-icon">🍂</span>
        <span class="hud-label">星露谷 · 鹈鹕镇</span>
      </div>
      <div class="hud-item">
        <span class="hud-icon">🌤</span>
        <span class="hud-label">天气晴好</span>
      </div>
      <div class="hud-item">
        <span class="hud-icon">⏰</span>
        <span class="hud-label">随时为你服务</span>
      </div>
    </div>

    <main class="chat-area" ref="chatContainer">
      <div
        v-for="(msg, i) in messages"
        :key="i"
        :class="['message-row', msg.role === 'user' ? 'msg-user' : 'msg-bot']"
      >
        <div class="msg-avatar">
          <span v-if="msg.role === 'user'">🧑‍🌾</span>
          <span v-else>🌸</span>
        </div>
        <div class="msg-body">
          <div class="msg-bubble" :class="msg.role">
            <div v-if="msg.role === 'bot'" class="bubble-content" v-html="renderMarkdown(msg.content || '')"></div>
            <div v-else class="bubble-content">{{ msg.content }}</div>
            <span v-if="isLoading && i === messages.length - 1 && msg.role === 'bot' && !msg.content" class="typing-cursor">▍</span>
          </div>
          <div v-if="msg.role === 'bot' && false" class="intent-tag">
            <span class="intent-icon">{{ getIntentIcon(msg.intent) }}</span>
            <span class="intent-text">{{ getIntentLabel(msg.intent) }}</span>
          </div>
          <div v-if="msg.role === 'user'" class="msg-time">玩家</div>
        </div>
      </div>
    </main>

    <footer class="game-footer">
      <div class="quick-tags">
        <button
          v-for="q in quickQuestions"
          :key="q.label"
          class="pixel-btn tag-btn"
          @click="quickAsk(q.query)"
          :disabled="isLoading"
        >
          <span class="tag-emoji">{{ q.emoji }}</span>
          <span>{{ q.label }}</span>
        </button>
      </div>

      <div class="input-area">
        <div class="input-wrapper">
          <input
            v-model="inputText"
            type="text"
            class="pixel-input"
            placeholder="💭 想了解星露谷的什么？输入你的问题..."
            @keydown="handleKeydown"
            :disabled="isLoading"
          />
        </div>
        <button
          class="pixel-btn send-btn"
          @click="sendMessage"
          :disabled="isLoading || !inputText.trim()"
        >
          <span v-if="!isLoading">📨 发送</span>
          <span v-else>⏳ 思考中...</span>
        </button>
      </div>
    </footer>

    <!-- Login Modal -->
    <div v-if="showLogin" class="login-overlay" @click.self="showLogin = false">
      <div class="login-box">
        <h3 class="login-title">{{ isRegisterMode ? '注册新农场主' : '农场主登录' }}</h3>
        <div class="login-field">
          <label>用户名</label>
          <input v-model="loginUsername" type="text" class="pixel-input" placeholder="输入用户名" />
        </div>
        <div class="login-field">
          <label>密码</label>
          <input v-model="loginPassword" type="password" class="pixel-input" placeholder="输入密码" @keyup.enter="handleLogin" />
        </div>
        <div v-if="loginError" class="login-error">{{ loginError }}</div>
        <button class="pixel-btn send-btn" @click="handleLogin" style="width:100%;margin-top:8px;">
          {{ isRegisterMode ? '注册' : '登录' }}
        </button>
        <div class="login-switch">
          {{ isRegisterMode ? '已有账号？' : '还没有账号？' }}
          <a href="#" @click.prevent="isRegisterMode = !isRegisterMode; loginError = ''">{{ isRegisterMode ? '去登录' : '去注册' }}</a>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap');

:root {
  /* === 像素风新配色：温暖柔和，与背景协调 === */
  --p-green:       #3a7d4a;
  --p-green-dark:  #2d5e38;
  --p-green-light: #5a9e68;
  --p-amber:       #c47a32;
  --p-amber-light: #da9a55;
  --p-wood:        #d4b896;
  --p-wood-light:  #e6d0b4;
  --p-parchment:   #f0e0c8;
  --p-parchment-dark: #e0d0b0;
  --p-cream:       #fff5e8;
  --p-soil:        #5a3a22;
  --p-soil-mid:    #8b5e3c;
  --p-soil-light:  #a87c58;
  --p-gold:        #d4a030;
  --p-gold-light:  #e8c060;
  --p-night:       #1a2a35;
  --p-night-light: #2a3a48;
  --p-user-bg:     #c8d8e8;
  --p-user-border: #5b9bd5;
  --p-text:        #3a2a1a;
  --p-text-muted:  #7a6040;

  --pixel-border-size: 3px;
  --pixel-shadow-offset: 4px;
  --font-pixel: 'Press Start 2P', monospace;
  --font-body: 'Noto Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: var(--font-body);
  color: var(--p-text);
  overflow: hidden;
  image-rendering: pixelated;
}

/* ===== 主题背景 ===== */
html[data-theme="light"] body {
  background: url('./assets/stardew-bg-light.png') no-repeat center center fixed;
  background-size: cover;
}
html[data-theme="summer"] body {
  background: url('./assets/stardew-bg-summer.png') no-repeat center center fixed;
  background-size: cover;
}
html[data-theme="night"] body {
  background: url('./assets/stardew-bg-night.png') no-repeat center center fixed;
  background-size: cover;
}

/* ===== 各主题容器颜色 ===== */
html[data-theme="light"] .game-container {
  background: rgba(212, 184, 150, 0.72);
}
html[data-theme="summer"] .game-container {
  background: rgba(220, 190, 155, 0.70);
}
html[data-theme="night"] .game-container {
  background: rgba(26, 42, 53, 0.78);
}

html[data-theme="night"] .chat-area {
  background: rgba(42, 58, 72, 0.55);
}
html[data-theme="night"] .msg-bubble.bot {
  background: rgba(240, 225, 200, 0.92);
  color: var(--p-text);
}
html[data-theme="night"] .hud-bar {
  background: rgba(26, 42, 53, 0.80);
}
html[data-theme="night"] .game-header {
  background: linear-gradient(180deg, rgba(58, 125, 74, 0.90) 0%, rgba(45, 94, 56, 0.95) 100%);
}
html[data-theme="night"] .game-footer {
  background: linear-gradient(0deg, rgba(45, 94, 56, 0.92) 0%, rgba(58, 125, 74, 0.85) 100%);
}

#app {
  width: 100vw;
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}

/* ===== CONTAINER ===== */
.game-container {
  width: 100%;
  max-width: 860px;
  height: 100vh;
  max-height: 900px;
  display: flex;
  flex-direction: column;
  background: rgba(212, 184, 150, 0.72);
  border: var(--pixel-border-size) solid var(--p-soil);
  box-shadow:
    inset -2px -2px 0 0 rgba(0,0,0,0.3),
    inset 2px 2px 0 0 rgba(255,255,255,0.15),
    0 0 0 var(--pixel-border-size) var(--p-soil-mid),
    0 0 0 2px var(--p-soil),
    0 var(--pixel-shadow-offset) 0 rgba(0,0,0,0.4),
    8px 8px 16px rgba(0,0,0,0.5);
  position: relative;
  overflow: hidden;
}

.dirt-overlay {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  background:
    repeating-linear-gradient(
      0deg,
      transparent,
      transparent 2px,
      rgba(90, 58, 34, 0.03) 2px,
      rgba(90, 58, 34, 0.03) 4px
    ),
    repeating-linear-gradient(
      90deg,
      transparent,
      transparent 4px,
      rgba(90, 58, 34, 0.02) 4px,
      rgba(90, 58, 34, 0.02) 8px
    );
}

/* ===== HEADER ===== */
.game-header {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  padding: 12px 20px;
  background: linear-gradient(180deg, var(--p-green) 0%, var(--p-green-dark) 100%);
  border-bottom: var(--pixel-border-size) solid var(--p-soil);
  box-shadow:
    inset 0 -2px 0 rgba(0,0,0,0.3),
    inset 0 2px 0 rgba(255,255,255,0.1);
}

.header-right {
  justify-self: end;
}

.header-decoration {
  display: flex;
  gap: 8px;
}

.pixel-icon {
  font-size: 22px;
  filter: drop-shadow(2px 2px 0 rgba(0,0,0,0.3));
  animation: pixelBounce 2s ease-in-out infinite;
}

.pixel-icon:nth-child(2) {
  animation-delay: 0.5s;
}

@keyframes pixelBounce {
  0%, 100% { transform: translateY(0); }
  25% { transform: translateY(-3px); }
  75% { transform: translateY(-1px); }
}

.header-center {
  text-align: center;
}

.game-title {
  font-family: var(--font-pixel);
  font-size: 16px;
  color: var(--p-gold-light);
  text-shadow:
    2px 2px 0 var(--p-soil),
    3px 3px 0 rgba(0,0,0,0.4);
  letter-spacing: 1px;
  line-height: 1.6;
}

.title-star {
  display: inline-block;
  animation: starSpin 3s linear infinite;
  font-size: 14px;
}

@keyframes starSpin {
  0% { transform: rotate(0deg) scale(1); }
  50% { transform: rotate(180deg) scale(1.3); }
  100% { transform: rotate(360deg) scale(1); }
}

.game-subtitle {
  font-size: 13px;
  color: var(--p-parchment);
  text-shadow: 1px 1px 0 rgba(0,0,0,0.5);
  font-family: var(--font-body);
  opacity: 0.85;
}

/* ===== HUD BAR ===== */
.hud-bar {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: center;
  gap: 24px;
  padding: 8px 20px;
  background: rgba(58, 125, 74, 0.25);
  border-bottom: 2px solid rgba(90, 58, 34, 0.15);
  backdrop-filter: blur(2px);
}

.hud-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--p-text);
  text-shadow: none;
}

.hud-icon {
  font-size: 14px;
}

/* ===== CHAT AREA ===== */
.chat-area {
  position: relative;
  z-index: 1;
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
  background: rgba(240, 224, 200, 0.55);
  scroll-behavior: smooth;
}

.chat-area::-webkit-scrollbar {
  width: 8px;
}

.chat-area::-webkit-scrollbar-track {
  background: var(--p-parchment-dark);
}

.chat-area::-webkit-scrollbar-thumb {
  background: var(--p-soil-light);
  border: 1px solid var(--p-soil);
}

.message-row {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
  animation: msgSlideIn 0.3s ease-out;
}

@keyframes msgSlideIn {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.msg-user {
  flex-direction: row-reverse;
}

.msg-avatar {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  background: var(--p-wood);
  border: 2px solid var(--p-soil-mid);
  box-shadow:
    inset -1px -1px 0 rgba(0,0,0,0.3),
    inset 1px 1px 0 rgba(255,255,255,0.2);
}

.msg-body {
  max-width: 75%;
  display: flex;
  flex-direction: column;
}

.msg-user .msg-body {
  align-items: flex-end;
}

.msg-bot .msg-body {
  align-items: flex-start;
}

.msg-bubble {
  padding: 12px 16px;
  font-size: 14px;
  line-height: 1.7;
  position: relative;
  word-break: break-word;
}

.msg-bubble.user {
  background: var(--p-user-bg);
  color: #2A3A4A;
  border: var(--pixel-border-size) solid var(--p-user-border);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.1),
    inset 2px 2px 0 rgba(255,255,255,0.4),
    var(--pixel-shadow-offset) var(--pixel-shadow-offset) 0 rgba(91, 155, 213, 0.3);
  border-radius: 16px 4px 16px 16px;
}

.msg-bubble.bot {
  background: var(--p-cream);
  color: var(--p-text);
  border: var(--pixel-border-size) solid var(--p-soil-mid);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.1),
    inset 2px 2px 0 rgba(255,255,255,0.5),
    var(--pixel-shadow-offset) var(--pixel-shadow-offset) 0 rgba(139, 94, 60, 0.3);
  border-radius: 4px 16px 16px 16px;
}

.bubble-content :deep(p) {
  margin: 0 0 8px 0;
}

.bubble-content :deep(p:last-child) {
  margin-bottom: 0;
}

.bubble-content :deep(strong) {
  color: var(--p-amber);
}

.bubble-content :deep(ul), .bubble-content :deep(ol) {
  padding-left: 18px;
  margin: 6px 0;
}

.bubble-content :deep(li) {
  margin: 3px 0;
}

.bubble-content :deep(code) {
  background: rgba(0,0,0,0.08);
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 13px;
}

.bubble-content :deep(hr) {
  border: none;
  border-top: 2px dashed var(--p-soil-light);
  margin: 10px 0;
}

.typing-cursor {
  display: inline-block;
  animation: blink 1s steps(2) infinite;
  color: var(--p-amber);
  font-weight: bold;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

.intent-tag {
  margin-top: 6px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  background: var(--p-green-dark);
  color: var(--p-gold-light);
  font-size: 11px;
  border: 1px solid var(--p-soil-mid);
  box-shadow:
    inset 1px 1px 0 rgba(255,255,255,0.15),
    2px 2px 0 rgba(0,0,0,0.3);
}

.intent-icon {
  font-size: 12px;
}

.intent-text {
  font-family: var(--font-body);
}

.msg-time {
  margin-top: 4px;
  font-size: 11px;
  color: var(--p-soil-mid);
  opacity: 0.7;
}

/* ===== FOOTER ===== */
.game-footer {
  position: relative;
  z-index: 1;
  padding: 10px 20px 14px;
  background: linear-gradient(0deg, var(--p-green-dark) 0%, var(--p-green) 100%);
  border-top: var(--pixel-border-size) solid var(--p-soil);
  box-shadow:
    inset 0 2px 0 rgba(0,0,0,0.3),
    inset 0 4px 0 rgba(255,255,255,0.05);
}

.quick-tags {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
  justify-content: center;
}

.input-area {
  display: flex;
  gap: 10px;
}

.input-wrapper {
  flex: 1;
}

/* ===== PIXEL BUTTONS ===== */
.pixel-btn {
  font-family: var(--font-body);
  font-size: 12px;
  font-weight: 600;
  padding: 8px 14px;
  border: var(--pixel-border-size) solid var(--p-soil);
  cursor: pointer;
  transition: all 0.1s steps(2);
  position: relative;
  outline: none;
}

.pixel-btn:active {
  transform: translate(2px, 2px);
}

.pixel-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.tag-btn {
  background: var(--p-wood);
  color: var(--p-text);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.2),
    inset 2px 2px 0 rgba(255,255,255,0.3),
    3px 3px 0 rgba(0,0,0,0.3);
  display: flex;
  align-items: center;
  gap: 4px;
}

.tag-btn:hover:not(:disabled) {
  background: var(--p-wood-light);
  transform: translate(-1px, -1px);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.2),
    inset 2px 2px 0 rgba(255,255,255,0.3),
    4px 4px 0 rgba(0,0,0,0.3);
}

.tag-emoji {
  font-size: 14px;
}

.send-btn {
  background: var(--p-amber);
  color: white;
  text-shadow: 1px 1px 0 rgba(0,0,0,0.3);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.3),
    inset 2px 2px 0 rgba(255,255,255,0.2),
    3px 3px 0 #7a4a20;
  white-space: nowrap;
}

.send-btn:hover:not(:disabled) {
  background: var(--p-amber-light);
  transform: translate(-1px, -1px);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.3),
    inset 2px 2px 0 rgba(255,255,255,0.2),
    4px 4px 0 #7a4a20;
}

.pixel-input {
  width: 100%;
  padding: 10px 14px;
  font-size: 14px;
  font-family: var(--font-body);
  background: var(--p-cream);
  border: var(--pixel-border-size) solid var(--p-soil-mid);
  color: var(--p-text);
  outline: none;
  box-shadow:
    inset 3px 3px 0 rgba(0,0,0,0.1),
    inset -1px -1px 0 rgba(255,255,255,0.5);
}

.pixel-input:focus {
  border-color: var(--p-amber);
  box-shadow:
    inset 3px 3px 0 rgba(0,0,0,0.1),
    inset -1px -1px 0 rgba(255,255,255,0.5),
    0 0 0 2px rgba(196, 122, 50, 0.3);
}

.pixel-input::placeholder {
  color: var(--p-soil-light);
  opacity: 0.6;
}

/* ===== RESPONSIVE ===== */
@media (max-width: 640px) {
  .game-container {
    height: 100vh;
    max-height: none;
    border: none;
    box-shadow: none;
  }

  .game-title {
    font-size: 12px;
  }

  .hud-bar {
    gap: 10px;
    padding: 6px 12px;
  }

  .hud-item {
    font-size: 10px;
  }

  .msg-body {
    max-width: 85%;
  }

  .quick-tags {
    gap: 4px;
  }

  .pixel-btn {
    font-size: 11px;
    padding: 6px 10px;
  }
}

/* ===== LOGIN MODAL ===== */
.login-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
}

.login-box {
  background: var(--p-parchment);
  border: var(--pixel-border-size) solid var(--p-soil);
  padding: 20px 24px;
  width: 320px;
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.1),
    inset 2px 2px 0 rgba(255,255,255,0.3),
    6px 6px 0 rgba(0,0,0,0.4);
}

.login-title {
  font-family: var(--font-pixel);
  font-size: 12px;
  color: var(--p-amber);
  text-align: center;
  margin-bottom: 16px;
  text-shadow: 1px 1px 0 var(--p-soil);
}

.login-field {
  margin-bottom: 10px;
}

.login-field label {
  display: block;
  font-size: 12px;
  color: var(--p-text);
  margin-bottom: 4px;
}

.login-error {
  color: #c44;
  font-size: 12px;
  margin-bottom: 8px;
}

.login-switch {
  text-align: center;
  font-size: 12px;
  margin-top: 10px;
  color: var(--p-text-muted);
}

.login-switch a {
  color: var(--p-amber);
  text-decoration: underline;
}

/* ===== CONVERSATION DROPDOWN ===== */
.conv-menu-wrapper {
  position: relative;
}

.conv-dropdown {
  position: absolute;
  top: 100%;
  right: 0;
  margin-top: 4px;
  background: var(--p-parchment);
  border: var(--pixel-border-size) solid var(--p-soil);
  min-width: 140px;
  box-shadow: 4px 4px 0 rgba(0,0,0,0.3);
  z-index: 50;
}

.conv-item {
  padding: 6px 10px;
  font-size: 12px;
  cursor: pointer;
  border-bottom: 1px solid rgba(90,58,34,0.15);
  color: var(--p-text);
}

.conv-item:last-child {
  border-bottom: none;
}

.conv-item:hover {
  background: var(--p-wood-light);
}

.conv-item.active {
  background: var(--p-green);
  color: var(--p-gold-light);
}
</style>
