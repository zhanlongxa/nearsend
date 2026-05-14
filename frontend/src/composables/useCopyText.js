async function readTextRecord(item) {
  let text = item.textPreview || ''

  try {
    const response = await fetch(item.fileUrl)
    if (response.ok) {
      text = await response.text()
    }
  } catch {
    // Keep preview text when the full file cannot be loaded.
  }

  return text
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
