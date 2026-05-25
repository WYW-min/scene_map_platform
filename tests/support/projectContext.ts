import { type Page } from '../playwright'

const PROJECT_CONTEXT_STORAGE_KEY = 'scene-map-current-project-id'

export async function switchCurrentProject(page: Page, projectId: number, path: string) {
  await page.evaluate(
    ([key, value]) => window.localStorage.setItem(key, value),
    [PROJECT_CONTEXT_STORAGE_KEY, String(projectId)],
  )
  await page.goto(path, { waitUntil: 'domcontentloaded' })
}
