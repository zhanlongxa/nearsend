export function uploadFile(file, keyword, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/upload')
    xhr.timeout = 10 * 60 * 1000

    xhr.upload.onprogress = event => {
      if (event.lengthComputable) {
        onProgress(event.loaded, event.total)
      }
    }

    xhr.onload = () => {
      let data = {}
      try {
        data = JSON.parse(xhr.responseText || '{}')
      } catch {
        reject(new Error(`${file.name} 响应解析失败`))
        return
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data)
      } else {
        reject(new Error(data.error || `${file.name} 上传失败`))
      }
    }

    xhr.onerror = () => reject(new Error(`${file.name} 网络错误`))
    xhr.ontimeout = () => reject(new Error(`${file.name} 上传超时，请重试`))
    xhr.onabort = () => reject(new Error(`${file.name} 上传已取消`))

    const formData = new FormData()
    formData.append('files', file)
    formData.append('keyword', keyword)
    xhr.send(formData)
  })
}
