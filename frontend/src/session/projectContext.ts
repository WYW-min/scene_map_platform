import { computed, ref } from 'vue'
import { fetchProjectOptions, type ProjectOption } from '../api/projects'

const STORAGE_KEY = 'scene-map-current-project-id'

export const projectOptions = ref<ProjectOption[]>([])
export const currentProjectId = ref<number | undefined>(undefined)
export const projectContextLoading = ref(false)

let projectContextLoaded = false
let projectContextLoadingPromise: Promise<void> | null = null

export const currentProject = computed(() =>
  projectOptions.value.find((project) => project.id === currentProjectId.value),
)

export const hasCurrentProject = computed(() => Boolean(currentProject.value))

function readStoredProjectId(): number | undefined {
  const raw = window.localStorage.getItem(STORAGE_KEY)
  if (!raw) return undefined
  const value = Number(raw)
  return Number.isFinite(value) ? value : undefined
}

export function setCurrentProjectId(projectId?: number): void {
  currentProjectId.value = projectId
  if (projectId) {
    window.localStorage.setItem(STORAGE_KEY, String(projectId))
  } else {
    window.localStorage.removeItem(STORAGE_KEY)
  }
}

export async function loadProjectContext(force = false): Promise<void> {
  if (projectContextLoaded && !force) return
  if (projectContextLoadingPromise && !force) return projectContextLoadingPromise
  projectContextLoadingPromise = loadProjectContextOptions()
  try {
    await projectContextLoadingPromise
  } finally {
    projectContextLoadingPromise = null
  }
}

export async function refreshProjectContext(preferredProjectId?: number): Promise<void> {
  await loadProjectContextOptions(preferredProjectId)
}

async function loadProjectContextOptions(preferredProjectId?: number): Promise<void> {
  projectContextLoading.value = true
  try {
    const options = await fetchProjectOptions()
    projectOptions.value = options
    const selectedId = preferredProjectId ?? currentProjectId.value ?? readStoredProjectId()
    const selectedExists = options.some((project) => project.id === selectedId)
    setCurrentProjectId(selectedExists ? selectedId : options[0]?.id)
    projectContextLoaded = true
  } finally {
    projectContextLoading.value = false
  }
}

export function clearProjectContextForTest(): void {
  projectOptions.value = []
  currentProjectId.value = undefined
  projectContextLoaded = false
  window.localStorage.removeItem(STORAGE_KEY)
}
