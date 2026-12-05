import { useEffect, useState, type FormEvent } from 'react'
import './App.css'
import { apiFetch } from './api'
import { LoginPage, useAuth } from './Auth'

type DeviceStatus = 'online' | 'offline'
type DeviceType = 'router' | 'switch' | 'server'

type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

type DeviceFilters = {
  search: string
  status: DeviceStatus | ''
  deviceType: DeviceType | ''
}

type DeviceCreate = Pick<Device, 'name' | 'device_type' | 'ip_address'>

type DeviceTypeAnalytics = {
  device_type: DeviceType
  online_count: number
  offline_count: number
  total_count: number
}

type DeviceAlertCount = {
  device_id: string
  name: string
  device_type: DeviceType
  status: DeviceStatus
  alert_count: number
}

type LatestDeviceAlert = {
  id: number
  device_id: string
  name: string
  device_type: DeviceType
  status: DeviceStatus
  message: string
  timestamp: string
}

type DeviceAnalytics = {
  total_devices: number
  online_count: number
  offline_count: number
  devices_by_type: DeviceTypeAnalytics[]
  total_alerts: number
  alert_counts_per_device: DeviceAlertCount[]
  repeated_alert_device_count: number
  repeated_alert_devices: DeviceAlertCount[]
  latest_alerts: LatestDeviceAlert[]
}

function isDeviceType(value: string): value is DeviceType {
  return value === 'router' || value === 'switch' || value === 'server'
}

function isDeviceStatus(value: string): value is DeviceStatus {
  return value === 'online' || value === 'offline'
}

function isDevice(value: unknown): value is Device {
  if (typeof value !== 'object' || value === null) return false

  const device = value as Record<string, unknown>
  return (
    typeof device.device_id === 'string' &&
    typeof device.name === 'string' &&
    (device.device_type === 'router' ||
      device.device_type === 'switch' ||
      device.device_type === 'server') &&
    typeof device.ip_address === 'string' &&
    (device.status === 'online' || device.status === 'offline')
  )
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isDeviceAlertCount(value: unknown): value is DeviceAlertCount {
  if (!isRecord(value)) return false
  return (
    typeof value.device_id === 'string' &&
    typeof value.name === 'string' &&
    typeof value.device_type === 'string' &&
    isDeviceType(value.device_type) &&
    typeof value.status === 'string' &&
    isDeviceStatus(value.status) &&
    typeof value.alert_count === 'number'
  )
}

function isDeviceAnalytics(value: unknown): value is DeviceAnalytics {
  if (!isRecord(value)) return false
  const isTypeAnalytics = (item: unknown): item is DeviceTypeAnalytics =>
    isRecord(item) &&
    typeof item.device_type === 'string' &&
    isDeviceType(item.device_type) &&
    typeof item.online_count === 'number' &&
    typeof item.offline_count === 'number' &&
    typeof item.total_count === 'number'
  const isLatestAlert = (item: unknown): item is LatestDeviceAlert =>
    isRecord(item) &&
    typeof item.id === 'number' &&
    typeof item.device_id === 'string' &&
    typeof item.name === 'string' &&
    typeof item.device_type === 'string' &&
    isDeviceType(item.device_type) &&
    typeof item.status === 'string' &&
    isDeviceStatus(item.status) &&
    typeof item.message === 'string' &&
    typeof item.timestamp === 'string'

  return (
    typeof value.total_devices === 'number' &&
    typeof value.online_count === 'number' &&
    typeof value.offline_count === 'number' &&
    Array.isArray(value.devices_by_type) &&
    value.devices_by_type.every(isTypeAnalytics) &&
    typeof value.total_alerts === 'number' &&
    Array.isArray(value.alert_counts_per_device) &&
    value.alert_counts_per_device.every(isDeviceAlertCount) &&
    typeof value.repeated_alert_device_count === 'number' &&
    Array.isArray(value.repeated_alert_devices) &&
    value.repeated_alert_devices.every(isDeviceAlertCount) &&
    Array.isArray(value.latest_alerts) &&
    value.latest_alerts.every(isLatestAlert)
  )
}

async function fetchDevices(url: string, signal: AbortSignal): Promise<Device[]> {
  const response = await apiFetch(url, { signal })
  if (!response.ok) {
    throw new Error(`The device API returned HTTP ${response.status}.`)
  }

  const result: unknown = await response.json()
  if (!Array.isArray(result) || !result.every(isDevice)) {
    throw new Error('The device API returned an unexpected response.')
  }
  return result
}

async function fetchDeviceAnalytics(signal: AbortSignal): Promise<DeviceAnalytics> {
  const response = await apiFetch('/analytics/devices', { signal })
  if (!response.ok) {
    throw new Error(`The analytics API returned HTTP ${response.status}.`)
  }
  const result: unknown = await response.json()
  if (!isDeviceAnalytics(result)) {
    throw new Error('The analytics API returned an unexpected response.')
  }
  return result
}

async function getApiError(response: Response): Promise<string> {
  if (response.status === 409) {
    return 'A device with this ID already exists.'
  }

  try {
    const body: unknown = await response.json()
    if (typeof body === 'object' && body !== null && 'detail' in body) {
      const { detail } = body
      if (typeof detail === 'string') return detail
      if (Array.isArray(detail)) {
        const messages = detail
          .map((item) =>
            typeof item === 'object' &&
            item !== null &&
            'msg' in item &&
            typeof item.msg === 'string'
              ? item.msg
              : null,
          )
          .filter((message): message is string => message !== null)
        if (messages.length > 0) return messages.join(' ')
      }
    }
  } catch {
    return `The device API returned HTTP ${response.status}.`
  }

  return `The device API returned HTTP ${response.status}.`
}

function Dashboard() {
  const { user, logout } = useAuth()
  const [devices, setDevices] = useState<Device[]>([])
  const [allDevices, setAllDevices] = useState<Device[]>([])
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [analyticsLoading, setAnalyticsLoading] = useState(true)
  const [analyticsError, setAnalyticsError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<DeviceFilters['status']>('')
  const [deviceType, setDeviceType] = useState<DeviceFilters['deviceType']>('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [showAddForm, setShowAddForm] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [deviceName, setDeviceName] = useState('')
  const [deviceIpAddress, setDeviceIpAddress] = useState('')
  const [newDeviceType, setNewDeviceType] = useState<DeviceType>('router')

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setIsRefreshing(true)
      setError(null)
      const query = new URLSearchParams()
      if (search.trim()) query.set('search', search.trim())
      if (status) query.set('status', status)
      if (deviceType) query.set('device_type', deviceType)
      const queryString = query.toString()

      try {
        const allDevicesPromise = fetchDevices('/devices', controller.signal)
        const filteredDevicesPromise = queryString
          ? fetchDevices(`/devices?${queryString}`, controller.signal)
          : allDevicesPromise
        const [allResults, filteredResults] = await Promise.all([
          allDevicesPromise,
          filteredDevicesPromise,
        ])
        setAllDevices(allResults)
        setDevices(filteredResults)
      } catch (reason) {
        if (reason instanceof DOMException && reason.name === 'AbortError') return
        setError(
          reason instanceof Error
            ? reason.message
            : 'An unexpected error occurred while loading devices.',
        )
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
          setIsRefreshing(false)
        }
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [search, status, deviceType, refreshKey])

  useEffect(() => {
    const controller = new AbortController()

    async function loadAnalytics() {
      setAnalyticsLoading(true)
      setAnalyticsError(null)
      try {
        const result = await fetchDeviceAnalytics(controller.signal)
        setAnalytics(result)
      } catch (reason) {
        if (reason instanceof DOMException && reason.name === 'AbortError') return
        setAnalyticsError(
          reason instanceof Error
            ? reason.message
            : 'An unexpected error occurred while loading analytics.',
        )
      } finally {
        if (!controller.signal.aborted) setAnalyticsLoading(false)
      }
    }

    void loadAnalytics()
    return () => controller.abort()
  }, [refreshKey])

  const onlineCount = allDevices.filter(
    (device) => device.status === 'online',
  ).length
  const offlineCount = allDevices.length - onlineCount
  const hasActiveFilters = Boolean(search.trim() || status || deviceType)

  async function handleAddDevice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setSuccessMessage(null)

    const name = deviceName.trim()
    const ipAddress = deviceIpAddress.trim()
    const ipv4Pattern =
      /^(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$/
    if (!name) {
      setFormError('Device name is required.')
      return
    }
    if (!ipv4Pattern.test(ipAddress)) {
      setFormError('Enter a valid IPv4 address.')
      return
    }

    const payload: DeviceCreate = {
      name,
      device_type: newDeviceType,
      ip_address: ipAddress,
    }
    setIsSubmitting(true)
    try {
      const response = await apiFetch('/devices', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!response.ok) {
        setFormError(await getApiError(response))
        return
      }

      setSuccessMessage(`${name} was added to the inventory.`)
      setDeviceName('')
      setDeviceIpAddress('')
      setNewDeviceType('router')
      setShowAddForm(false)
      setRefreshKey((key) => key + 1)
    } catch (reason) {
      setFormError(
        reason instanceof Error
          ? `Unable to reach the device API: ${reason.message}`
          : 'Unable to reach the device API.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  function clearFilters() {
    setSearch('')
    setStatus('')
    setDeviceType('')
  }

  async function handleStatusChange(device: Device) {
    const nextStatus = device.status === 'online' ? 'offline' : 'online'
    setFormError(null)
    const response = await apiFetch(`/devices/${device.device_id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: nextStatus }),
    })
    if (response.status === 401) {
      logout()
      return
    }
    if (response.status === 403) {
      setFormError('You do not have permission to change device status.')
      return
    }
    if (!response.ok) {
      setFormError(await getApiError(response))
      return
    }
    setSuccessMessage(`${device.name} is now ${nextStatus}.`)
    setRefreshKey((key) => key + 1)
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="NetPulse home">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" fill="none">
              <path
                d="M4 17h6l3-8 5.2 15 3.1-9H28"
                stroke="currentColor"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="2.5"
              />
            </svg>
          </span>
          <span>NetPulse</span>
        </a>
        <span className="topbar-label">
          <span className="live-dot" aria-hidden="true" />
          Network operations
        </span>
        {user && (
          <div className="user-menu">
            <span>{user.username} · {user.role}</span>
            <button className="secondary-button" type="button" onClick={logout}>Logout</button>
          </div>
        )}
      </header>

      <main className="dashboard">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">OVERVIEW</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">
              Monitor the status of devices connected to your network.
            </p>
          </div>
          <div className="heading-actions">
            {user?.role === 'admin' && <button
              className="primary-button"
              type="button"
              onClick={() => {
                setFormError(null)
                setSuccessMessage(null)
                setShowAddForm((visible) => !visible)
              }}
              aria-expanded={showAddForm}
              aria-controls="add-device-form"
            >
              {showAddForm ? 'Cancel' : 'Add Device'}
            </button>}
            <span className="api-indicator">
              <span className="live-dot" aria-hidden="true" />
              Live API data
            </span>
          </div>
        </section>

        {successMessage && (
          <p className="feedback-message success-message" role="status">
            {successMessage}
          </p>
        )}

        {showAddForm && (
          <section className="add-device-card" aria-labelledby="add-device-title">
            <div className="form-heading">
              <div>
                <h2 id="add-device-title">Add a network device</h2>
                <p>Enter the device name, type, and IPv4 address.</p>
              </div>
            </div>
            <form
              id="add-device-form"
              className="device-form"
              onSubmit={handleAddDevice}
            >
              <label>
                Device name
                <input
                  autoComplete="off"
                  maxLength={100}
                  name="name"
                  onChange={(event) => setDeviceName(event.target.value)}
                  placeholder="Chennai-Edge-Router"
                  required
                  value={deviceName}
                />
              </label>
              <label>
                Device type
                <select
                  name="device_type"
                  onChange={(event) =>
                    isDeviceType(event.target.value) &&
                    setNewDeviceType(event.target.value)
                  }
                  value={newDeviceType}
                >
                  <option value="router">Router</option>
                  <option value="switch">Switch</option>
                  <option value="server">Server</option>
                </select>
              </label>
              <label>
                IP address
                <input
                  autoComplete="off"
                  inputMode="decimal"
                  name="ip_address"
                  onChange={(event) => setDeviceIpAddress(event.target.value)}
                  placeholder="192.168.80.10"
                  required
                  value={deviceIpAddress}
                />
              </label>
              {formError && (
                <p className="feedback-message error-message" role="alert">
                  {formError}
                </p>
              )}
              <div className="form-actions">
                <button
                  className="primary-button"
                  disabled={isSubmitting}
                  type="submit"
                >
                  {isSubmitting ? 'Adding device…' : 'Register device'}
                </button>
                <button
                  className="secondary-button"
                  disabled={isSubmitting}
                  onClick={() => {
                    setShowAddForm(false)
                    setFormError(null)
                  }}
                  type="button"
                >
                  Cancel
                </button>
              </div>
            </form>
          </section>
        )}

        {loading && (
          <p className="state-message" role="status" aria-live="polite">
            Loading device inventory…
          </p>
        )}

        {error && (
          <p className="state-message error-message" role="alert">
            Unable to load devices: {error}
          </p>
        )}

        {!loading && !error && (
          <>
            <section className="metrics" aria-label="Device summary">
              <article className="metric-card">
                <span className="metric-icon total-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none">
                    <rect
                      x="4"
                      y="4"
                      width="16"
                      height="6"
                      rx="1.5"
                      stroke="currentColor"
                      strokeWidth="1.7"
                    />
                    <rect
                      x="4"
                      y="14"
                      width="16"
                      height="6"
                      rx="1.5"
                      stroke="currentColor"
                      strokeWidth="1.7"
                    />
                    <path
                      d="M7 7h.01M7 17h.01M10 7h7M10 17h7"
                      stroke="currentColor"
                      strokeLinecap="round"
                      strokeWidth="1.7"
                    />
                  </svg>
                </span>
                <div className="metric-copy">
                  <p>Total devices</p>
                  <strong>{devices.length}</strong>
                </div>
                <span className="metric-caption">In inventory</span>
              </article>

              <article className="metric-card">
                <span className="metric-icon online-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none">
                    <circle
                      cx="12"
                      cy="12"
                      r="9"
                      stroke="currentColor"
                      strokeWidth="1.7"
                    />
                    <path
                      d="m7.5 12.5 3 3 6-7"
                      stroke="currentColor"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth="2"
                    />
                  </svg>
                </span>
                <div className="metric-copy">
                  <p>Online devices</p>
                  <strong>{onlineCount}</strong>
                </div>
                <span className="metric-caption">Operational</span>
              </article>

              <article className="metric-card">
                <span className="metric-icon offline-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none">
                    <circle
                      cx="12"
                      cy="12"
                      r="9"
                      stroke="currentColor"
                      strokeWidth="1.7"
                    />
                    <path
                      d="m9 9 6 6m0-6-6 6"
                      stroke="currentColor"
                      strokeLinecap="round"
                      strokeWidth="2"
                    />
                  </svg>
                </span>
                <div className="metric-copy">
                  <p>Offline devices</p>
                  <strong>{offlineCount}</strong>
                </div>
                <span className="metric-caption">Needs attention</span>
              </article>
            </section>

            <section className="analytics-grid" aria-label="Device and alert analytics">
              <article className="analytics-card" aria-labelledby="device-analytics-title">
                <div className="analytics-heading">
                  <div>
                    <p className="eyebrow">HEALTH BY CATEGORY</p>
                    <h2 id="device-analytics-title">Device Analytics</h2>
                  </div>
                  <span className="analytics-total">
                    {analytics?.total_devices ?? 0} devices
                  </span>
                </div>
                {analyticsLoading && (
                  <p className="analytics-state" role="status">
                    Loading device analytics…
                  </p>
                )}
                {analyticsError && (
                  <p className="analytics-state error-message" role="alert">
                    Unable to load device analytics: {analyticsError}
                  </p>
                )}
                {!analyticsLoading && !analyticsError && analytics && (
                  <>
                    {analytics.total_devices === 0 && (
                      <p className="analytics-empty">No device data is available yet.</p>
                    )}
                    <div className="device-distribution">
                      {analytics.devices_by_type.map((item) => {
                        const onlineWidth =
                          item.total_count > 0
                            ? (item.online_count / item.total_count) * 100
                            : 0
                        const offlineWidth =
                          item.total_count > 0
                            ? (item.offline_count / item.total_count) * 100
                            : 0
                        return (
                          <div className="distribution-row" key={item.device_type}>
                            <div className="distribution-label">
                              <span>{item.device_type}</span>
                              <strong>{item.total_count}</strong>
                            </div>
                            <div
                              className="stacked-bar"
                              role="img"
                              aria-label={`${item.device_type}: ${item.online_count} online, ${item.offline_count} offline`}
                            >
                              <span
                                className="bar-online"
                                style={{ width: `${onlineWidth}%` }}
                              />
                              <span
                                className="bar-offline"
                                style={{ width: `${offlineWidth}%` }}
                              />
                            </div>
                            <div className="distribution-legend">
                              <span>
                                <i className="legend-dot online-dot" />
                                Online {item.online_count}
                              </span>
                              <span>
                                <i className="legend-dot offline-dot" />
                                Offline {item.offline_count}
                              </span>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </>
                )}
              </article>

              <article className="analytics-card" aria-labelledby="alert-analytics-title">
                <div className="analytics-heading">
                  <div>
                    <p className="eyebrow">RECENT EVENTS</p>
                    <h2 id="alert-analytics-title">Alert Analytics</h2>
                  </div>
                </div>
                {analyticsLoading && (
                  <p className="analytics-state" role="status">
                    Loading alert analytics…
                  </p>
                )}
                {analyticsError && (
                  <p className="analytics-state error-message" role="alert">
                    Unable to load alert analytics: {analyticsError}
                  </p>
                )}
                {!analyticsLoading && !analyticsError && analytics && (
                  <>
                    <div className="alert-summary">
                      <div>
                        <span>Total alerts</span>
                        <strong>{analytics.total_alerts}</strong>
                      </div>
                      <div>
                        <span>Repeated-alert devices</span>
                        <strong>{analytics.repeated_alert_device_count}</strong>
                      </div>
                    </div>
                    <h3 className="analytics-subtitle">Repeated-alert devices</h3>
                    {analytics.repeated_alert_devices.length > 0 ? (
                      <div className="repeated-alert-list">
                        {analytics.repeated_alert_devices.map((item) => (
                          <div className="repeated-alert-row" key={item.device_id}>
                            <span>
                              <strong>{item.name}</strong>
                              <small>{item.device_id}</small>
                            </span>
                            <span className="alert-count-badge">
                              {item.alert_count} alerts
                            </span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="analytics-empty">
                        No device has generated more than one alert.
                      </p>
                    )}
                    <h3 className="analytics-subtitle">Latest alerts</h3>
                    {analytics.latest_alerts.length > 0 ? (
                      <div className="latest-alert-list">
                        {analytics.latest_alerts.map((alert) => (
                          <article className="latest-alert" key={alert.id}>
                            <div>
                              <strong>{alert.name}</strong>
                              <span>{alert.message}</span>
                            </div>
                            <time dateTime={alert.timestamp}>
                              {new Date(alert.timestamp).toLocaleString()}
                            </time>
                          </article>
                        ))}
                      </div>
                    ) : (
                      <p className="analytics-empty">No alerts have been recorded.</p>
                    )}
                  </>
                )}
              </article>
            </section>

            <section className="inventory-card" aria-labelledby="inventory-title">
              <div className="inventory-heading">
                <div>
                  <h2 id="inventory-title">All devices</h2>
                  <p>Current network device inventory</p>
                </div>
                <span className="device-count">
                  {devices.length} {devices.length === 1 ? 'result' : 'results'}
                  {hasActiveFilters ? ` of ${allDevices.length}` : ''}
                </span>
              </div>
              <form
                className="inventory-controls"
                onSubmit={(event) => event.preventDefault()}
              >
                <label className="search-field">
                  <span className="visually-hidden">Search devices</span>
                  <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <circle
                      cx="10.8"
                      cy="10.8"
                      r="6.8"
                      stroke="currentColor"
                      strokeWidth="1.8"
                    />
                    <path
                      d="m16 16 4 4"
                      stroke="currentColor"
                      strokeLinecap="round"
                      strokeWidth="1.8"
                    />
                  </svg>
                  <input
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search name or IP address"
                    type="search"
                    value={search}
                  />
                </label>
                <label className="filter-field">
                  <span>Status</span>
                  <select
                    aria-label="Filter by status"
                    onChange={(event) =>
                      isDeviceStatus(event.target.value)
                        ? setStatus(event.target.value)
                        : setStatus('')
                    }
                    value={status}
                  >
                    <option value="">All statuses</option>
                    <option value="online">Online</option>
                    <option value="offline">Offline</option>
                  </select>
                </label>
                <label className="filter-field">
                  <span>Device type</span>
                  <select
                    aria-label="Filter by device type"
                    onChange={(event) =>
                      isDeviceType(event.target.value)
                        ? setDeviceType(event.target.value)
                        : setDeviceType('')
                    }
                    value={deviceType}
                  >
                    <option value="">All types</option>
                    <option value="router">Router</option>
                    <option value="switch">Switch</option>
                    <option value="server">Server</option>
                  </select>
                </label>
                <button
                  className="secondary-button clear-button"
                  disabled={!hasActiveFilters}
                  onClick={clearFilters}
                  type="button"
                >
                  Clear Filters
                </button>
              </form>
              {isRefreshing && !loading && (
                <p className="refreshing-message" role="status">
                  Updating inventory…
                </p>
              )}
              {error && (
                <p className="feedback-message error-message" role="alert">
                  Unable to refresh devices: {error}
                </p>
              )}
              <div className="table-scroll">
                <table>
                  <caption className="visually-hidden">
                    Network device inventory with ID, name, type, IP address,
                    and status
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Device ID</th>
                      <th scope="col">Device name</th>
                      <th scope="col">Type</th>
                      <th scope="col">IP address</th>
                      <th scope="col">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {devices.map((device) => (
                      <tr key={device.device_id}>
                        <td className="device-id">{device.device_id}</td>
                        <td className="device-name">{device.name}</td>
                        <td className="type-label">{device.device_type}</td>
                        <td className="ip-address">{device.ip_address}</td>
                        <td>
                          <span className={`status-badge ${device.status}`}>
                            <span className="status-dot" aria-hidden="true" />
                            {device.status}
                          </span>
                          {user?.role === 'admin' && (
                            <button
                              className="secondary-button status-action"
                              type="button"
                              onClick={() => void handleStatusChange(device)}
                            >
                              Set {device.status === 'online' ? 'offline' : 'online'}
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                    {devices.length === 0 && (
                      <tr>
                        <td className="empty-state" colSpan={5}>
                          <strong>
                            {hasActiveFilters ? 'No matching devices' : 'No devices yet'}
                          </strong>
                          <span>
                            {hasActiveFilters
                              ? 'Try another search or clear the selected filters.'
                              : 'Devices registered with the NetPulse API will appear here.'}
                          </span>
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </main>
      <footer className="footer">
        <span>NetPulse Network Monitoring</span>
        <span>Inventory synced from FastAPI</span>
      </footer>
    </div>
  )
}

function App() {
  const { user } = useAuth()
  return user ? <Dashboard /> : <LoginPage />
}

export default App
