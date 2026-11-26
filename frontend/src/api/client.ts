import type { ApiError } from '../types/detection'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

export class RequestError extends Error {
  code: string
  status: number
  requestId?: string

  constructor(message: string, code: string, status: number, requestId?: string) {
    super(message)
    this.code = code
    this.status = status
    this.requestId = requestId
  }
}

interface RequestOptions {
  retries?: number
  headers?: Record<string, string>
}

/** 类型化 fetch 封装：5xx 自动重试（最多 3 次），4xx 不重试。 */
export async function request<T>(path: string, init: RequestInit, options: RequestOptions = {}): Promise<T> {
  const retries = options.retries ?? 3
  let lastError: unknown

  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const response = await fetch(`${BASE_URL}${path}`, {
        ...init,
        headers: { ...(init.headers ?? {}), ...(options.headers ?? {}) }
      })

      if (response.ok) {
        return (await response.json()) as T
      }

      let payload: ApiError | null = null
      try {
        payload = (await response.json()) as ApiError
      } catch {
        // 响应不是 JSON，走通用错误
      }
      const message = payload?.error?.message ?? `请求失败（${response.status}）`
      const error = new RequestError(message, payload?.error?.code ?? 'HTTP_ERROR', response.status, payload?.request_id)

      if (response.status < 500) {
        throw error // 4xx 不重试
      }
      lastError = error
    } catch (err) {
      if (err instanceof RequestError && err.status < 500) throw err
      if (err instanceof TypeError) {
        throw new RequestError('网络异常，请检查网络连接', 'NETWORK_ERROR', 0)
      }
      lastError = err
    }

    if (attempt < retries) {
      await new Promise((resolve) => setTimeout(resolve, 300 * 2 ** attempt))
    }
  }

  throw lastError instanceof RequestError
    ? lastError
    : new RequestError('服务器暂时不可用，请稍后重试', 'SERVER_ERROR', 500)
}

export function mapErrorToMessage(err: unknown): string {
  if (err instanceof RequestError) return err.message
  return '发生未知错误，请重试'
}
