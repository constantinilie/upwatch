/** One page of a list endpoint: {count, page, num_pages, results} (same shape on every paginated API). */
export interface Page<T> {
  count: number
  page: number
  num_pages: number
  results: T[]
}

/** Reads ?page=N from the URL; anything missing or invalid means the first page. */
export function parsePageNumber(value: string | null): number {
  const page = Number(value)
  return Number.isInteger(page) && page > 0 ? page : 1
}
