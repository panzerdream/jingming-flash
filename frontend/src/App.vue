<script setup>
import { ref, nextTick, onMounted } from 'vue'
import { marked } from 'marked'

marked.setOptions({ breaks: true, gfm: true })

const messages = ref([])
const inputText = ref('')
const isLoading = ref(false)
const sessionId = ref('')
const streamingContent = ref('')
const currentIntent = ref(null)
const chatContainer = ref(null)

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

onMounted(() => {
  messages.value = [...welcomeMessages]
})

async function sendMessage() {
  const text = inputText.value.trim()
  if (!text || isLoading.value) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  isLoading.value = true
  streamingContent.value = ''
  currentIntent.value = null
  await scrollToBottom()

  const botMsg = { role: 'bot', content: '', intent: null }
  messages.value.push(botMsg)
  const botIndex = messages.value.length - 1

  try {
    const response = await fetch('/api/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: text, session_id: sessionId.value }),
    })

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try {
          const data = JSON.parse(line.slice(6))
          handleSSE(data, botIndex)
        } catch (e) {
          // skip malformed lines
        }
      }
    }
  } catch (e) {
    messages.value[botIndex].content = '😢 网络出错了，请稍后再试~'
  } finally {
    isLoading.value = false
    streamingContent.value = ''
  }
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
      <div class="header-decoration">
        <span class="pixel-icon">🌻</span>
        <span class="pixel-icon">🐄</span>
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
          <div v-if="msg.intent && msg.role === 'bot'" class="intent-tag">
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
  </div>
</template>

<style>
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap');

:root {
  --soil-dark: #5D3A1A;
  --soil-mid: #8B4513;
  --soil-light: #A0522D;
  --wood: #C8A87C;
  --wood-light: #DEB887;
  --parchment: #F0D9A0;
  --parchment-dark: #E0C88E;
  --cream: #FFF5E0;
  --grass-dark: #3B5323;
  --grass-mid: #4A6B2E;
  --grass-light: #6B8E23;
  --grass-bright: #7CB342;
  --sunset: #D96C06;
  --sunset-light: #F0A050;
  --sky-blue: #5B9BD5;
  --sky-light: #8EC8F0;
  --night: #2C3E2D;
  --gold: #DAA520;
  --gold-light: #F0D060;
  --heart-red: #CC4444;
  --user-bubble-bg: #C8D8E8;
  --user-bubble-border: #5B9BD5;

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
  background: #2C3E2D;
  font-family: var(--font-body);
  color: #3B2F2F;
  overflow: hidden;
  image-rendering: pixelated;
}

#app {
  width: 100vw;
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}

.game-container {
  width: 100%;
  max-width: 860px;
  height: 100vh;
  max-height: 900px;
  display: flex;
  flex-direction: column;
  background: var(--wood);
  border: var(--pixel-border-size) solid var(--soil-dark);
  box-shadow:
    inset -2px -2px 0 0 rgba(0,0,0,0.3),
    inset 2px 2px 0 0 rgba(255,255,255,0.15),
    0 0 0 var(--pixel-border-size) var(--soil-mid),
    0 0 0 2px var(--soil-dark),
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
      rgba(139, 69, 19, 0.03) 2px,
      rgba(139, 69, 19, 0.03) 4px
    ),
    repeating-linear-gradient(
      90deg,
      transparent,
      transparent 4px,
      rgba(139, 69, 19, 0.02) 4px,
      rgba(139, 69, 19, 0.02) 8px
    );
}

/* ===== HEADER ===== */
.game-header {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 20px;
  background: linear-gradient(180deg, var(--grass-mid) 0%, var(--grass-dark) 100%);
  border-bottom: var(--pixel-border-size) solid var(--soil-dark);
  box-shadow:
    inset 0 -2px 0 rgba(0,0,0,0.3),
    inset 0 2px 0 rgba(255,255,255,0.1);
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
  color: var(--gold-light);
  text-shadow:
    2px 2px 0 var(--soil-dark),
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
  color: var(--parchment);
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
  background: rgba(44, 62, 45, 0.7);
  border-bottom: 2px solid rgba(0,0,0,0.2);
  backdrop-filter: blur(2px);
}

.hud-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--parchment);
  text-shadow: 1px 1px 0 rgba(0,0,0,0.5);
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
  background:
    linear-gradient(135deg, var(--parchment) 0%, var(--parchment-dark) 100%);
  scroll-behavior: smooth;
}

.chat-area::-webkit-scrollbar {
  width: 8px;
}

.chat-area::-webkit-scrollbar-track {
  background: var(--parchment-dark);
}

.chat-area::-webkit-scrollbar-thumb {
  background: var(--soil-light);
  border: 1px solid var(--soil-dark);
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
  background: var(--wood);
  border: 2px solid var(--soil-mid);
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
  background: var(--user-bubble-bg);
  color: #2A3A4A;
  border: var(--pixel-border-size) solid var(--user-bubble-border);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.1),
    inset 2px 2px 0 rgba(255,255,255,0.4),
    var(--pixel-shadow-offset) var(--pixel-shadow-offset) 0 rgba(91, 155, 213, 0.3);
  border-radius: 16px 4px 16px 16px;
}

.msg-bubble.bot {
  background: var(--cream);
  color: #3B2F2F;
  border: var(--pixel-border-size) solid var(--soil-mid);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.1),
    inset 2px 2px 0 rgba(255,255,255,0.5),
    var(--pixel-shadow-offset) var(--pixel-shadow-offset) 0 rgba(139, 69, 19, 0.3);
  border-radius: 4px 16px 16px 16px;
}

.bubble-content :deep(p) {
  margin: 0 0 8px 0;
}

.bubble-content :deep(p:last-child) {
  margin-bottom: 0;
}

.bubble-content :deep(strong) {
  color: var(--sunset);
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
  border-top: 2px dashed var(--soil-light);
  margin: 10px 0;
}

.typing-cursor {
  display: inline-block;
  animation: blink 1s steps(2) infinite;
  color: var(--sunset);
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
  background: var(--soil-dark);
  color: var(--gold-light);
  font-size: 11px;
  border: 1px solid var(--soil-mid);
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
  color: var(--soil-mid);
  opacity: 0.7;
}

/* ===== FOOTER ===== */
.game-footer {
  position: relative;
  z-index: 1;
  padding: 10px 20px 14px;
  background: linear-gradient(0deg, var(--grass-dark) 0%, var(--grass-mid) 100%);
  border-top: var(--pixel-border-size) solid var(--soil-dark);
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
  border: var(--pixel-border-size) solid var(--soil-dark);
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
  background: var(--wood);
  color: #3B2F2F;
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.2),
    inset 2px 2px 0 rgba(255,255,255,0.3),
    3px 3px 0 rgba(0,0,0,0.3);
  display: flex;
  align-items: center;
  gap: 4px;
}

.tag-btn:hover:not(:disabled) {
  background: var(--wood-light);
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
  background: var(--sunset);
  color: white;
  text-shadow: 1px 1px 0 rgba(0,0,0,0.3);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.3),
    inset 2px 2px 0 rgba(255,255,255,0.2),
    3px 3px 0 #8B4A0A;
  white-space: nowrap;
}

.send-btn:hover:not(:disabled) {
  background: var(--sunset-light);
  transform: translate(-1px, -1px);
  box-shadow:
    inset -2px -2px 0 rgba(0,0,0,0.3),
    inset 2px 2px 0 rgba(255,255,255,0.2),
    4px 4px 0 #8B4A0A;
}

.pixel-input {
  width: 100%;
  padding: 10px 14px;
  font-size: 14px;
  font-family: var(--font-body);
  background: var(--cream);
  border: var(--pixel-border-size) solid var(--soil-mid);
  color: #3B2F2F;
  outline: none;
  box-shadow:
    inset 3px 3px 0 rgba(0,0,0,0.1),
    inset -1px -1px 0 rgba(255,255,255,0.5);
}

.pixel-input:focus {
  border-color: var(--sunset);
  box-shadow:
    inset 3px 3px 0 rgba(0,0,0,0.1),
    inset -1px -1px 0 rgba(255,255,255,0.5),
    0 0 0 2px rgba(217, 108, 6, 0.3);
}

.pixel-input::placeholder {
  color: var(--soil-light);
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
</style>
