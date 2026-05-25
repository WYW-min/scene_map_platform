<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { CrownOutlined, LoginOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons-vue'
import { fetchLoginOptions, loginUrl, redirectToLogin, type LoginRoleOption } from '../api/auth'

const route = useRoute()
const loading = ref(true)
const roles = ref<LoginRoleOption[]>([])
const provider = ref('mock')

const nextPath = computed(() => {
  const raw = typeof route.query.next === 'string' ? route.query.next : '/information'
  return raw.startsWith('/') && !raw.startsWith('//') ? raw : '/information'
})

const subtitle = computed(() => {
  if (provider.value === 'mock') return '选择模拟身份进入系统'
  return '使用统一认证中心登录'
})

onMounted(async () => {
  try {
    const data = await fetchLoginOptions()
    provider.value = data.provider
    roles.value = data.roles
    if (data.provider === 'unified') {
      startLogin('')
    }
  } finally {
    loading.value = false
  }
})

function iconName(roleCode: string) {
  if (roleCode === 'admin') return CrownOutlined
  if (roleCode === 'operator') return TeamOutlined
  return UserOutlined
}

function startLogin(roleCode: string) {
  redirectToLogin(roleCode, nextPath.value)
}
</script>

<template>
  <section class="login-page">
    <div class="login-panel">
      <div class="login-brand-row">
        <div class="login-brand-mark">场</div>
        <div>
          <h1>场景地图平台</h1>
          <p>{{ subtitle }}</p>
        </div>
      </div>

      <a-spin :spinning="loading">
        <div class="login-role-grid">
          <button
            v-for="role in roles"
            :key="role.role_code"
            class="login-role-card"
            type="button"
            @click="startLogin(role.role_code)"
          >
            <component :is="iconName(role.role_code)" class="login-role-icon" />
            <span class="login-role-name">{{ role.role_name }}</span>
            <span class="login-role-desc">{{ role.description }}</span>
            <span class="login-role-action">
              <LoginOutlined />
              登录
            </span>
          </button>
        </div>
      </a-spin>

      <a-button
        v-if="!loading && roles.length === 0"
        type="primary"
        class="login-unified-button"
        :href="loginUrl('', nextPath)"
      >
        <template #icon><LoginOutlined /></template>
        统一认证登录
      </a-button>

    </div>
  </section>
</template>
