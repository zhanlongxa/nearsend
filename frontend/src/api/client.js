export async function requestJson(url, options = {}) {
  const response = await fetch(url, options)
  const data = await readJson(response)

  if (!response.ok) {
    throw new Error(data.error || data.message || '请求失败')
  }

  return data
}

async function readJson(response) {
  const text = await response.text()
  if (!text) return {}

  try {
    return JSON.parse(text)
  } catch {
    throw new Error('服务响应格式错误，请检查服务是否正常运行')
  }
}
