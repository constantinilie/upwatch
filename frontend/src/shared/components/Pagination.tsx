import { Button } from './Button'
import styles from './Pagination.module.css'

interface PaginationProps {
  page: number
  pageCount: number
  total: number
  onPageChange: (page: number) => void
}

/** Previous / next buttons under a list; hidden when everything fits on one page. */
export function Pagination({ page, pageCount, total, onPageChange }: PaginationProps) {
  if (pageCount <= 1) return null
  return (
    <nav className={styles.pagination} aria-label="Paginare">
      <Button variant="secondary" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
        « Înapoi
      </Button>
      <span className={styles.info} aria-live="polite">
        Pagina {page} din {pageCount} ({total} rezultate)
      </span>
      <Button
        variant="secondary"
        disabled={page >= pageCount}
        onClick={() => onPageChange(page + 1)}
      >
        Înainte »
      </Button>
    </nav>
  )
}
