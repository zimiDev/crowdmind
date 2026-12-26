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
