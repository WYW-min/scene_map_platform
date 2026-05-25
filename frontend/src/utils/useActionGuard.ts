import { ref } from 'vue'

type ActionGuardOptions = {
  cooldownMs?: number
  onBlocked?: (key: string) => void
}

const DEFAULT_COOLDOWN_MS = 400

export function useActionGuard(defaultOptions: ActionGuardOptions = {}) {
  const runningKeys = ref<Set<string>>(new Set())

  function has(key: string) {
    return runningKeys.value.has(key)
  }

  function lock(key: string) {
    runningKeys.value = new Set(runningKeys.value).add(key)
  }

  function unlock(key: string) {
    const next = new Set(runningKeys.value)
    next.delete(key)
    runningKeys.value = next
  }

  async function runOnce<T>(
    key: string,
    action: () => T | Promise<T>,
    options: ActionGuardOptions = {},
  ): Promise<T | undefined> {
    if (has(key)) {
      options.onBlocked?.(key) ?? defaultOptions.onBlocked?.(key)
      return undefined
    }

    lock(key)
    try {
      return await action()
    } finally {
      const cooldownMs = options.cooldownMs ?? defaultOptions.cooldownMs ?? DEFAULT_COOLDOWN_MS
      if (cooldownMs <= 0) {
        unlock(key)
        return
      }
      window.setTimeout(() => unlock(key), cooldownMs)
    }
  }

  return {
    runningKeys,
    isRunning: has,
    runOnce,
  }
}
