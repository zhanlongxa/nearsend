import { requestJson } from './client'

export async function listItems() {
  return requestJson('/api/items')
}

export async function deleteItem(itemId) {
  return requestJson(`/api/items/${encodeURIComponent(itemId)}`, { method: 'DELETE' })
}

export async function fetchConfig() {
  return requestJson('/api/config')
}
