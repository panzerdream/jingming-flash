import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

const API_BASE = '/api'

export const useUserStore = defineStore('user', () => {
  const token = ref(localStorage.getItem('token') || '')
  const user = ref(null)
  const conversations = ref([])
  const currentConvId = ref(null)

  const isLoggedIn = computed(() => !!token.value)

  async function fetchMe() {
    if (!token.value) return
    try {
      const res = await fetch(`${API_BASE}/auth/me`, {
        headers: { Authorization: `Bearer ${token.value}` },
      })
      if (res.ok) {
        user.value = await res.json()
      } else {
        logout()
      }
    } catch {
      logout()
    }
  }

  async function login(username, password) {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '登录失败')
    token.value = data.access_token
    localStorage.setItem('token', data.access_token)
    await fetchMe()
    await fetchConversations()
  }

  async function register(username, password) {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '注册失败')
    await login(username, password)
  }

  function logout() {
    token.value = ''
    user.value = null
    conversations.value = []
    currentConvId.value = null
    localStorage.removeItem('token')
  }

  async function fetchConversations() {
    if (!token.value) return
    const res = await fetch(`${API_BASE}/conversations`, {
      headers: { Authorization: `Bearer ${token.value}` },
    })
    if (res.ok) {
      conversations.value = await res.json()
    }
  }

  async function createConversation(title = '新对话') {
    const res = await fetch(`${API_BASE}/conversations`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token.value}`,
      },
      body: JSON.stringify({ title }),
    })
    if (res.ok) {
      const conv = await res.json()
      conversations.value.unshift(conv)
      currentConvId.value = conv.id
      return conv
    }
  }

  async function deleteConversation(id) {
    const res = await fetch(`${API_BASE}/conversations/${id}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token.value}` },
    })
    if (res.ok) {
      conversations.value = conversations.value.filter(c => c.id !== id)
      if (currentConvId.value === id) {
        currentConvId.value = conversations.value[0]?.id || null
      }
    }
  }

  async function loadConversation(id) {
    if (!token.value) return null
    const res = await fetch(`${API_BASE}/conversations/${id}`, {
      headers: { Authorization: `Bearer ${token.value}` },
    })
    if (res.ok) {
      return await res.json()
    }
    return null
  }

  function setCurrentConv(id) {
    currentConvId.value = id
  }

  return {
    token,
    user,
    conversations,
    currentConvId,
    isLoggedIn,
    fetchMe,
    login,
    register,
    logout,
    fetchConversations,
    createConversation,
    deleteConversation,
    loadConversation,
    setCurrentConv,
  }
})
