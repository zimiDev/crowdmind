// Decides when a poller must give up: the resource is gone (404, e.g. a task
// lost in a backend restart) or too many requests failed in a row.
export const createPollGuard = (maxFailures = 5) => {
  let failures = 0
  return {
    ok () { failures = 0 },
    failed (error) {
      failures += 1
      return error?.response?.status === 404 || failures >= maxFailures
    }
  }
}

// setTimeout-chained poller: a run never overlaps the previous one (in-flight
// guard). A task that returns false (or throws) doubles the delay, up to maxInterval.
export const createPoller = (task, interval, { immediate = false, maxInterval = 10000 } = {}) => {
  let timer = null
  let stopped = false
  let delay = interval
  const run = async () => {
    let ok = false
    try { ok = (await task()) !== false } catch (error) { console.warn('Poll failed:', error) }
    if (stopped) return
    delay = ok ? interval : Math.min(delay * 2, Math.max(interval, maxInterval))
    timer = setTimeout(run, delay)
  }
  if (immediate) run()
  else timer = setTimeout(run, delay)
  return {
    stop () {
      stopped = true
      clearTimeout(timer)
    }
  }
}
