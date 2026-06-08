<script setup>
import { ref, onMounted, watch, nextTick } from 'vue'
import { useUserStore } from './stores/user'

const API_BASE = '/api'
const userStore = useUserStore()

const messages = ref([])
const inputText = ref('')
const isLoading = ref(false)
const streamingContent = ref('')
const currentIntent = ref(null)
const chatContainer = ref(null)
const showLogin = ref(false)
const isRegister = ref(false)
const loginUsername = ref('')
const loginPassword = ref('')
const loginError = ref('')

const quickQuestions = [
  { icon: '🎭', text: '阿比盖尔喜欢什么礼物？', category: '人物' },
  { icon: '📦', text: '上古水果怎么获得？', category: '物品' },
  { icon: '🎪', text: '花舞节是什么时候？', category: '攻略' },
  { icon: '📖', text: '第一年春天种什么好？', category: '攻略' },
  { icon: '💬', text: '你好！', category: '闲聊' },
]

onMounted(async () => {
  await userStore.fetchMe()
  if (userStore.isLoggedIn) {
    await userStore.fetchConversations()
    if (!userStore.currentConvId && userStore.conversations.length > 0) {
      userStore.setCurrentConv(userStore.conversations[0].id)
    }
    await loadCurrentConversation()
  }
})

watch(() => userStore.currentConvId, async () => {
  messages.value = []
  currentIntent.value = null
  await loadCurrentConversation()
})

async function loadCurrentConversation() {
  if (!userStore.currentConvId) return
  const conv = await userStore.loadConversation(userStore.currentConvId)
  if (conv && conv.messages) {
    messages.value = conv.messages.map(m => ({
      role: m.role === 'assistant' ? 'bot' : m.role,
      content: m.content,
      intent: m.intent || null,
    }))
    await scrollToBottom()
  }
}

async function scrollToBottom() {
  await nextTick()
  if (chatContainer.value) {
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
}

function handleIntentClick(question) {
  inputText.value = question.text
  sendMessage()
}

function handleSSE(data, botIndex) {
  if (data.type === 'intent') {
    currentIntent.value = data.data
    messages.value[botIndex].intent = data.data.category
  } else if (data.type === 'chunk') {
    messages.value[botIndex].content += data.data
    streamingContent.value += data.data
    scrollToBottom()
  } else if (data.type === 'done') {
    currentIntent.value = null
  } else if (data.type === 'error') {
    messages.value[botIndex].content = data.data
  }
}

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
      } catch (e) {
        // skip malformed lines
      }
    }
  }

  xhr.onload = () => {
    if (buffer) {
      const line = buffer.trim()
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          handleSSE(data, botIndex)
        } catch (e) {}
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

async function handleLogin() {
  loginError.value = ''
  try {
    if (isRegister.value) {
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
    await loadCurrentConversation()
  } catch (e) {
    loginError.value = e.message
  }
}

async function newConversation() {
  await userStore.createConversation('新对话')
  messages.value = []
}

async function switchConversation(id) {
  userStore.setCurrentConv(id)
}

async function deleteConversation(id, event) {
  event.stopPropagation()
  await userStore.deleteConversation(id)
  if (userStore.currentConvId === id) {
    messages.value = []
  }
}

function getIntentBadge(intent) {
  const map = {
    '人物': 'bg-green-100 text-green-700',
    '物品': 'bg-blue-100 text-blue-700',
    '攻略': 'bg-orange-100 text-orange-700',
    '闲聊': 'bg-gray-100 text-gray-700',
  }
  return map[intent] || 'bg-gray-100 text-gray-700'
}

function getIntentEmoji(intent) {
  const map = {
    '人物': '🎭',
    '物品': '📦',
    '攻略': '🎪',
    '闲聊': '💬',
  }
  return map[intent] || '✨'
}
</script>

<template>
  <div class="flex h-screen bg-amber-50">
    <!-- Sidebar -->
    <aside v-if="userStore.isLoggedIn" class="w-64 bg-white border-r border-amber-200 flex flex-col">
      <div class="p-4 border-b border-amber-200">
        <div class="flex items-center gap-2 mb-3">
          <img src="/jingming/logo.svg" alt="景明" class="w-8 h-8" />
          <span class="text-lg font-bold text-amber-800">星露谷百事通</span>
        </div>
        <button
          @click="newConversation"
          class="w-full py-2 px-3 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-sm font-medium transition-colors flex items-center justify-center gap-1"
        >
          <span>+</span> 新对话
        </button>
      </div>

      <div class="flex-1 overflow-y-auto p-2 space-y-1">
        <div
          v-for="conv in userStore.conversations"
          :key="conv.id"
          @click="switchConversation(conv.id)"
          :class="[
            'px-3 py-2 rounded-lg cursor-pointer text-sm flex items-center justify-between group transition-colors',
            userStore.currentConvId === conv.id
              ? 'bg-amber-100 text-amber-900'
              : 'hover:bg-gray-100 text-gray-700',
          ]"
        >
          <span class="truncate flex-1">{{ conv.title }}</span>
          <button
            @click="deleteConversation(conv.id, $event)"
            class="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-500 px-1"
          >
            ✕
          </button>
        </div>
      </div>

      <div class="p-4 border-t border-amber-200">
        <div class="flex items-center justify-between">
          <div class="text-sm text-gray-600 truncate">
            {{ userStore.user?.username }}
          </div>
          <button
            @click="userStore.logout(); messages = []"
            class="text-xs text-gray-500 hover:text-amber-700"
          >
            退出
          </button>
        </div>
      </div>
    </aside>

    <!-- Main Chat Area -->
    <main class="flex-1 flex flex-col">
      <!-- Header -->
      <header class="bg-white/80 backdrop-blur-sm border-b border-amber-200 px-6 py-4 flex items-center justify-between">
        <div class="flex items-center gap-3">
          <img src="/jingming/logo.svg" alt="景明" class="w-10 h-10" />
          <div>
            <h1 class="text-xl font-bold text-amber-800">星露谷百事通</h1>
            <p class="text-sm text-amber-600">你的星露谷专属助手</p>
          </div>
        </div>
        <div class="flex items-center gap-3">
          <div v-if="currentIntent" class="flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium transition-all duration-300" :class="getIntentBadge(currentIntent.category)">
            <span>{{ getIntentEmoji(currentIntent.category) }}</span>
            <span>{{ currentIntent.category }}</span>
            <span class="opacity-60">{{ currentIntent.confidence === 'high' ? '高置信度' : '低置信度' }}</span>
          </div>
          <button
            v-if="!userStore.isLoggedIn"
            @click="showLogin = true"
            class="px-4 py-2 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-sm font-medium transition-colors"
          >
            登录 / 注册
          </button>
        </div>
      </header>

      <!-- Messages -->
      <div ref="chatContainer" class="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        <div v-if="messages.length === 0" class="flex flex-col items-center justify-center h-full space-y-6">
          <div class="text-center">
            <img src="/jingming/logo.svg" alt="景明" class="w-20 h-20 mx-auto mb-4 opacity-80" />
            <h2 class="text-2xl font-bold text-amber-800 mb-2">你好，我是景明！</h2>
            <p class="text-amber-600">你的星露谷专属百事通助手</p>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-lg w-full">
            <button
              v-for="q in quickQuestions"
              :key="q.text"
              @click="handleIntentClick(q)"
              class="p-3 bg-white rounded-xl border border-amber-200 hover:border-amber-400 hover:shadow-md transition-all text-left group"
            >
              <span class="text-lg mr-2">{{ q.icon }}</span>
              <span class="text-sm text-gray-700 group-hover:text-amber-800">{{ q.text }}</span>
            </button>
          </div>
        </div>

        <div
          v-for="(msg, index) in messages"
          :key="index"
          :class="[
            'flex gap-3',
            msg.role === 'user' ? 'flex-row-reverse' : 'flex-row',
          ]"
        >
          <div
            :class="[
              'w-8 h-8 rounded-full flex items-center justify-center text-sm flex-shrink-0',
              msg.role === 'user' ? 'bg-amber-500 text-white' : 'bg-amber-100 text-amber-800',
            ]"
          >
            {{ msg.role === 'user' ? '你' : '景' }}
          </div>

          <div class="max-w-[80%] space-y-1">
            <div
              :class="[
                'px-4 py-3 rounded-2xl',
                msg.role === 'user'
                  ? 'bg-amber-500 text-white rounded-br-md'
                  : 'bg-white border border-amber-200 rounded-bl-md text-gray-800',
              ]"
            >
              <div class="whitespace-pre-wrap leading-relaxed">{{ msg.content }}</div>
            </div>

            <div v-if="msg.intent && msg.role === 'bot'" class="flex items-center gap-2 px-2">
              <span class="text-xs px-2 py-0.5 rounded-full font-medium" :class="getIntentBadge(msg.intent)">
                {{ getIntentEmoji(msg.intent) }} {{ msg.intent }}
              </span>
            </div>
          </div>
        </div>

        <div v-if="isLoading && streamingContent === ''" class="flex gap-3">
          <div class="w-8 h-8 rounded-full bg-amber-100 flex items-center justify-center text-sm text-amber-800 flex-shrink-0">
            景
          </div>
          <div class="bg-white border border-amber-200 rounded-2xl rounded-bl-md px-4 py-3">
            <div class="flex gap-1">
              <div class="w-2 h-2 bg-amber-400 rounded-full animate-bounce"></div>
              <div class="w-2 h-2 bg-amber-400 rounded-full animate-bounce" style="animation-delay: 0.1s"></div>
              <div class="w-2 h-2 bg-amber-400 rounded-full animate-bounce" style="animation-delay: 0.2s"></div>
            </div>
          </div>
        </div>
      </div>

      <!-- Input -->
      <div class="bg-white border-t border-amber-200 px-6 py-4">
        <div class="max-w-3xl mx-auto flex gap-3">
          <input
            v-model="inputText"
            @keyup.enter="sendMessage"
            type="text"
            placeholder="问我关于星露谷的任何问题..."
            class="flex-1 px-4 py-3 bg-amber-50 border border-amber-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-amber-400 focus:border-transparent transition-all text-gray-800 placeholder-gray-400"
          />
          <button
            @click="sendMessage"
            :disabled="isLoading || !inputText.trim()"
            class="px-6 py-3 bg-amber-500 hover:bg-amber-600 disabled:bg-gray-300 disabled:cursor-not-allowed text-white rounded-xl font-medium transition-colors flex items-center gap-2"
          >
            <span>发送</span>
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
            </svg>
          </button>
        </div>
      </div>
    </main>

    <!-- Login Modal -->
    <div v-if="showLogin" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showLogin = false">
      <div class="bg-white rounded-2xl p-8 w-full max-w-md shadow-xl">
        <h2 class="text-2xl font-bold text-amber-800 mb-6 text-center">
          {{ isRegister ? '注册账号' : '欢迎回来' }}
        </h2>

        <div class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">用户名</label>
            <input
              v-model="loginUsername"
              type="text"
              class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-400"
              placeholder="输入用户名"
            />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">密码</label>
            <input
              v-model="loginPassword"
              type="password"
              class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-400"
              placeholder="输入密码"
              @keyup.enter="handleLogin"
            />
          </div>

          <div v-if="loginError" class="text-red-500 text-sm">{{ loginError }}</div>

          <button
            @click="handleLogin"
            class="w-full py-2.5 bg-amber-500 hover:bg-amber-600 text-white rounded-lg font-medium transition-colors"
          >
            {{ isRegister ? '注册' : '登录' }}
          </button>

          <div class="text-center text-sm text-gray-500">
            {{ isRegister ? '已有账号？' : '还没有账号？' }}
            <button
              @click="isRegister = !isRegister; loginError = ''"
              class="text-amber-600 hover:text-amber-700 font-medium"
            >
              {{ isRegister ? '去登录' : '去注册' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-4px); }
}
.animate-bounce {
  animation: bounce 0.6s infinite;
}
</style>
