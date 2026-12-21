import { requestJson } from './client.js'

export function pairDevice(token) {
  return requestJson('/api/pair', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
  })
}

export async function restoreSession() {
  const parameters = new URLSearchParams(window.location.hash.slice(1))
  const token = parameters.get('pair')
  if (token) {
    // Fragments are not sent to the HTTP server. Remove the credential from
    // browser history before exchanging it for an HttpOnly session cookie.
    window.history.replaceState(null, '', window.location.pathname + window.location.search)
    await pairDevice(token)
    return true
  }
  const data = await requestJson('/api/session')
  return data.paired === true
}
