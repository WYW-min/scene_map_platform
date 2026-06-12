<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { CrownOutlined, LoginOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons-vue'
import { fetchLoginOptions, redirectToLogin, type LoginRoleOption } from '../api/auth'

const route = useRoute()
const loading = ref(true)
const roles = ref<LoginRoleOption[]>([])

const nextPath = computed(() => {
  const raw = typeof route.query.next === 'string' ? route.query.next : '/information'
  return raw.startsWith('/') && !raw.startsWith('//') ? raw : '/information'
})

onMounted(async () => {
  try {
    const data = await fetchLoginOptions()
    if (data.provider === 'unified') {
      redirectToLogin('', nextPath.value)
      return
    }
    roles.value = data.roles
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
  <section class="mock-login-page">
    <div class="mock-login-panel">
      <div class="mock-login-head">
        <div class="mock-login-mark">场</div>
        <div>
          <h1>模拟认证</h1>
          <p>请选择一个本地模拟身份进入系统</p>
        </div>
      </div>

      <a-spin :spinning="loading">
        <div v-if="roles.length" class="mock-login-role-grid">
          <button
            v-for="role in roles"
            :key="role.role_code"
            class="mock-login-role-card"
            type="button"
            @click="startLogin(role.role_code)"
          >
            <component :is="iconName(role.role_code)" class="mock-login-role-icon" />
            <span class="mock-login-role-name">{{ role.role_name }}</span>
            <span class="mock-login-role-desc">{{ role.description }}</span>
            <span class="mock-login-role-action">
              <LoginOutlined />
              登录
            </span>
          </button>
        </div>
        <div v-else-if="!loading" class="mock-login-empty">暂无可用模拟身份</div>
      </a-spin>
    </div>
  </section>
</template>
