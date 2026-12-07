import { defineStore } from 'pinia'
import { authApi, userApi } from '@/api'
import { tokenStorage } from '@/api/request'

const decodeClaims = (token) => {
  try {
    return JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
  } catch {
    return {}
  }
}
const DAY = 24 * 3600 * 1000

let refreshTimer = null

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: tokenStorage.get(),
    user: null,
  }),

  getters: {
    isLoggedIn: (state) => Boolean(state.token),
    isDemo: (state) => Boolean(state.user?.is_demo),
    displayName: (state) => state.user?.display_name || '同学',
  },

  actions: {
    _accept(data) {
      this.token = data.access_token
      tokenStorage.set(data.access_token)
      if (data.user) this.user = data.user
      this.scheduleRefresh()
    },

    /** remember：30 天内免登录（默认不勾选） */
    async login(identifier, password, remember = false) {
      this._accept(await authApi.login(identifier, password, remember))
    },

    async register(payload) {
      this._accept(await authApi.register(payload))
    },

    async loginDemo() {
      this._accept(await authApi.demo())
    },

    async fetchMe() {
      this.user = await userApi.me()
      this.scheduleRefresh()
      return this.user
    },

    async updateProfile(payload) {
      this.user = await userApi.update(payload)
      return this.user
    },

    async uploadAvatar(file) {
      this.user = await userApi.uploadAvatar(file)
      return this.user
    },

    async deleteAvatar() {
      this.user = await userApi.deleteAvatar()
      return this.user
    },

    /** 改密码 / 退出其他设备：后端会换发新凭证，当前设备保持登录。 */
    async changePassword(payload) {
      this._accept(await userApi.changePassword(payload))
    },
    async logoutOthers() {
      this._accept(await userApi.logoutAll())
    },
    async changeEmail(payload) {
      this.user = await userApi.changeEmail(payload)
    },
    async changePhone(payload) {
      this.user = await userApi.changePhone(payload)
    },
    /** 用验证码验证当前邮箱（先 authApi.sendEmailCode(email, 'bind')）。 */
    async verifyEmail(code) {
      this.user = await userApi.verifyEmail(code)
    },

    /**
     * 在凭证到期前自动续期，长时间挂着页面也不会突然掉线。
     * 勾选了"30 天内免登录"的凭证（rem）：签发超过一天就续一次，30 天从最近一次打开算起。
     */
    scheduleRefresh() {
      clearTimeout(refreshTimer)
      const claims = this.token ? decodeClaims(this.token) : {}
      const exp = claims.exp ? claims.exp * 1000 : null
      if (!exp) return
      const left = exp - Date.now()
      if (left <= 0) return
      const remember = Boolean(claims.rem)
      const delay = remember && left < 29 * DAY ? 5000 : left * 0.8
      refreshTimer = setTimeout(async () => {
        try {
          const data = await authApi.refresh(remember)
          this.token = data.access_token
          tokenStorage.set(data.access_token)
          this.scheduleRefresh()
        } catch {
          /* 续期失败时等下一次请求触发 401 再处理 */
        }
      }, Math.min(delay, 2 ** 31 - 1))
    },

    logout() {
      clearTimeout(refreshTimer)
      tokenStorage.clear()
      this.token = ''
      this.user = null
      // 清空其他模块的缓存，避免切换账号后看到上一个人的数据；进行中的番茄一并丢弃
      for (const store of this._p._s.values()) {
        if (store.$id === 'focus') store.abandon()
        else if (!['auth', 'ui'].includes(store.$id)) store.$reset?.()
      }
    },
  },
})
