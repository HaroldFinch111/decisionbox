export class ApiError extends Error {
  constructor(
    public readonly status: number,
    /** 后端 `detail` 字符串（字段校验错误列表不保留），仅用于映射提示，不直接展示。 */
    public readonly detail?: string,
    /** `Retry-After` 秒数。 */
    public readonly retryAfter?: number,
  ) {
    super('API request failed')
  }
}

async function readError(response: Response): Promise<ApiError> {
  const header = Number(response.headers.get('Retry-After'))
  const retryAfter = Number.isFinite(header) && header > 0 ? Math.ceil(header) : undefined
  let detail: string | undefined
  try {
    const body = await response.json()
    if (typeof body?.detail === 'string') detail = body.detail
    else if (typeof body?.message === 'string') detail = body.message
  } catch {
    /* 代理错误页等非 JSON 响应只保留状态码。 */
  }
  return new ApiError(response.status, detail, retryAfter)
}

/**
 * 默认解包 envelope 响应，其他格式需要调用方显式声明。
 */
export type ResponseShape = 'envelope' | 'data' | 'raw'

export interface RequestOptions {
  body?: unknown
  token?: string
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  shape?: ResponseShape
  /** 兼容旧写法，等同于 `shape: 'raw'`。 */
  raw?: boolean
  timeoutMs?: number
  /** 页面关闭时仍把请求发完。 */
  keepalive?: boolean
}

function fetchApi(path: string, options: RequestOptions, accept: string) {
  const form = options.body instanceof FormData
  const hasBody = options.body !== undefined
  return fetch(`/api${path}`, {
    method: options.method ?? (hasBody ? 'POST' : 'GET'),
    headers: {
      Accept: accept,
      'X-Decisionbox-Client': 'local-web',
      // 上传表单由浏览器生成带分隔符的 Content-Type。
      ...(hasBody && !form ? { 'Content-Type': 'application/json' } : {}),
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    body: !hasBody ? undefined : form ? (options.body as FormData) : JSON.stringify(options.body),
    signal: AbortSignal.timeout(options.timeoutMs ?? 20_000),
    credentials: 'omit',
    cache: 'no-store',
    keepalive: options.keepalive,
  })
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await fetchApi(path, options, 'application/json')
  if (!response.ok) throw await readError(response)
  const body = await response.json()
  const shape = options.shape ?? (options.raw ? 'raw' : 'envelope')
  if (body === null || typeof body !== 'object') throw new ApiError(502)
  if (shape === 'raw') return body as T
  if (shape === 'data') {
    if (!('data' in body)) throw new ApiError(502)
    return body.data as T
  }
  if (body.code !== 0) throw new ApiError(502)
  // 后端 success() 在没有返回内容时（删除、标记已读等）省略 data，这也是成功。
  return ('data' in body ? body.data : undefined) as T
}

/** 经本机访问检查下载私有文件，返回二进制内容。 */
export async function requestBlob(path: string, options: RequestOptions = {}): Promise<Blob> {
  const response = await fetchApi(path, options, '*/*')
  if (!response.ok) throw await readError(response)
  return response.blob()
}

const statusMessages: Record<number, string> = {
  400: '请求未能完成，请检查填写内容后重试。',
  401: '本机服务访问验证未通过。',
  403: '本机访问被拒绝，请检查运行地址。',
  404: '所需内容不存在或已失效。',
  409: '当前状态不允许此操作，请刷新确认或联系管理员。',
  413: '上传的文件超过允许的大小上限，请压缩或精简后重试。',
  422: '填写内容不符合要求，请检查后重试。',
  429: '操作过于频繁，请稍后重试。',
  503: '服务暂时不可用，请稍后重试或联系管理员。',
}

/**
 * 后端编写的中文说明可直接展示，
 * 其余按状态码给出通用提示。不展示代理页面、堆栈或未知英文内部信息。
 */
export function apiMessage(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError) || error.status === 0)
    return '连接超时或网络不可用，请检查网络后重试。'
  const detail = error.detail?.trim()
  if (detail) {
    if (/[㐀-鿿]/.test(detail) && !/[<>]/.test(detail))
      return detail.replace(/^Value error,\s*/i, '')
  }
  return statusMessages[error.status] ?? fallback
}

export interface UploadOptions {
  token?: string
  /** 已上传字节占总量的比例，0–1。 */
  onProgress?: (ratio: number) => void
  signal?: AbortSignal
  /** 整个上传的超时（毫秒），大文件按网速放宽。 */
  timeoutMs?: number
}

/**
 * 带进度的表单上传（fetch 拿不到上传进度，这里用 XMLHttpRequest）。
 * 响应按默认信封格式解析，错误与 `request` 一样转成 ApiError。
 */
export function uploadForm<T>(path: string, form: FormData, options: UploadOptions): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `/api${path}`)
    xhr.setRequestHeader('Accept', 'application/json')
    xhr.setRequestHeader('X-Decisionbox-Client', 'local-web')
    if (options.token) xhr.setRequestHeader('Authorization', `Bearer ${options.token}`)
    xhr.withCredentials = false
    xhr.timeout = options.timeoutMs ?? 60 * 60_000
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0)
        options.onProgress?.(event.loaded / event.total)
    }
    const onAbort = () => xhr.abort()
    const cleanup = () => options.signal?.removeEventListener('abort', onAbort)
    const fail = () => {
      cleanup()
      reject(new ApiError(0))
    }
    xhr.onerror = fail
    xhr.ontimeout = fail
    xhr.onabort = () => {
      cleanup()
      reject(new DOMException('Upload aborted', 'AbortError'))
    }
    xhr.onload = () => {
      cleanup()
      let body: unknown = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        /* 代理错误页等非 JSON 响应只保留状态码。 */
      }
      if (xhr.status < 200 || xhr.status >= 300) {
        const value = body as { detail?: unknown; message?: unknown } | null
        const detail =
          typeof value?.detail === 'string'
            ? value.detail
            : typeof value?.message === 'string'
              ? value.message
              : undefined
        const header = Number(xhr.getResponseHeader('Retry-After'))
        reject(
          new ApiError(
            xhr.status,
            detail,
            Number.isFinite(header) && header > 0 ? Math.ceil(header) : undefined,
          ),
        )
        return
      }
      const envelope = body as { code?: unknown; data?: unknown } | null
      if (envelope === null || typeof envelope !== 'object' || envelope.code !== 0)
        return reject(new ApiError(502))
      resolve(envelope.data as T)
    }
    if (options.signal) {
      if (options.signal.aborted) return reject(new DOMException('Upload aborted', 'AbortError'))
      options.signal.addEventListener('abort', onAbort, { once: true })
    }
    xhr.send(form)
  })
}
