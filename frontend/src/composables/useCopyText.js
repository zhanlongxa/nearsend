async function readTextRecord(item) {
  const response = await fetch(item.fileUrl)
  if (!response.ok) {
    throw new Error('全文加载失败，请重试')
  }
  return response.text()
}

export function splitTextLines(text) {
  return text.split(/\r?\n/)
}

export async function loadTextRecord(item) {
  return readTextRecord(item)
}

async function writeClipboard(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text)
    return
  }

  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', '')
  textarea.style.position = 'fixed'
  textarea.style.left = '-9999px'
  document.body.appendChild(textarea)
  textarea.select()

  try {
    if (!document.execCommand('copy')) {
      throw new Error('Copy failed')
    }
  } finally {
    document.body.removeChild(textarea)
  }
}

export async function copyTextValue(text) {
  await writeClipboard(text)
}
