import { reactive } from 'vue'

export type FieldErrors = Record<string, string>
export const FORM_ERROR_SUMMARY = '请修正红字提示项'

export function createFieldErrors() {
  return reactive<FieldErrors>({})
}

export function replaceFieldErrors(target: FieldErrors, next: FieldErrors) {
  clearFieldErrors(target)
  Object.assign(target, next)
}

export function clearFieldErrors(target: FieldErrors, keys?: string[]) {
  const targetKeys = keys ?? Object.keys(target)
  targetKeys.forEach((key) => {
    delete target[key]
  })
}

export function clearFieldError(target: FieldErrors, key: string) {
  delete target[key]
}

export function hasFieldErrors(errors: FieldErrors) {
  return Object.values(errors).some(Boolean)
}
