/** Every client-side URL in one place, so links and redirects cannot drift from the router. */
export const paths = {
  login: '/login',
  register: '/register',
  monitors: '/monitors',
  newMonitor: '/monitors/new',
  monitor: (id: number) => `/monitors/${id}`,
  editMonitor: (id: number) => `/monitors/${id}/edit`,
  plans: '/plans',
  credits: '/credits',
  alerts: '/alerts',
} as const

/** Route patterns that take parameters (used only by the router). */
export const routePatterns = {
  monitor: '/monitors/:id',
  editMonitor: '/monitors/:id/edit',
} as const
