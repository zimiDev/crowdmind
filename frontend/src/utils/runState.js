// What step 3 should do for a simulation in the given runner status.
// Only a simulation that never ran is started automatically.
export const resumeAction = (runnerStatus) => {
  if (runnerStatus === 'idle') return 'start'
  if (['starting', 'running', 'stopping'].includes(runnerStatus)) return 'poll'
  return 'show'
}
