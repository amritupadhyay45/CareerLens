import { isAxiosError } from 'axios'

export function getErrorMessage(
  error: unknown,
  fallback = 'Something went wrong. Please try again.',
): string {
  if (isAxiosError(error)) {
    if (!error.response) {
      return 'Cannot reach the server. Check that the backend is running.'
    }
    const detail: unknown = error.response.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((item: { msg?: string }) => item.msg ?? 'Invalid input')
        .join('; ')
    }
  }
  return fallback
}
