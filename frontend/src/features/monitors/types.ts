export type MonitorStatus = 'pending' | 'up' | 'down' | 'paused'
export type MonitorType = 'http' | 'keyword' | 'ssl'
export type HttpMethod = 'GET' | 'HEAD' | 'POST'
export type MonitorSort = 'name' | 'status' | 'last_checked'

/** One bar of the dashboard: a check from the monitor's last 40, oldest first. */
export interface RecentCheck {
  checked_at: string
  is_up: boolean
  response_time_ms: number | null
}

/** Response of GET /monitors/ and GET /monitors/<id>/ (MonitorSummary in the API). */
export interface MonitorSummary {
  id: number
  name: string
  url: string
  type: MonitorType
  keyword: string
  http_method: HttpMethod
  interval_sec: number
  status: MonitorStatus
  is_paused: boolean
  last_checked_at: string | null
  incident_count: number
  estimated_monthly_credits: number
  /** Ids of the alert channels that get this monitor's alerts. */
  alert_channel_ids: number[]
  /** Only filled in the list (GET /monitors/): the last 40 checks, oldest first. */
  recent_checks: RecentCheck[]
  /** Average response time of the successful checks among recent_checks. */
  avg_response_ms: number | null
}

/** Body of POST /monitors/ and PUT /monitors/<id>/. */
export interface MonitorInput {
  name: string
  url: string
  monitor_type: MonitorType
  keyword: string
  http_method: HttpMethod
  interval_sec: number
  /** Omitted on create = all of the client's channels; omitted on update = unchanged. */
  alert_channel_ids?: number[]
}

/** Response of POST / PUT: the full monitor, including its configuration. */
export interface Monitor extends MonitorInput {
  id: number
  expected_status_code: number
  timeout_sec: number
  is_active: boolean
  status: MonitorStatus
  incident_count: number
  last_checked_at: string | null
  created_at: string
  updated_at: string
}

/** List filters; they live in the URL (see MonitorListPage). */
export interface MonitorFilters {
  status?: MonitorStatus
  search?: string
  sort?: MonitorSort
  page?: number
}

export type IncidentStatus = 'ongoing' | 'resolved'

/** One check of a monitor (CheckResult in the API). */
export interface CheckResult {
  id: number
  checked_at: string
  is_up: boolean
  status_code: number | null
  response_time_ms: number | null
  error_message: string
}

export interface Incident {
  id: number
  status: IncidentStatus
  cause: string
  started_at: string
  resolved_at: string | null
  duration_sec: number | null
}

/** Response of GET /monitors/<id>/history/: uptime and checks are null / empty before the first check. */
export interface MonitorHistory {
  uptime_24h: number | null
  avg_response_ms_24h: number | null
  checks: CheckResult[]
  incidents: Incident[]
}
