import { requestJson } from './client'

export async function submitText({ text, keyword }) {
  return requestJson('/generate_text_qr', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, keyword }),
  })
}
