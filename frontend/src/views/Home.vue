<template>
  <div class="home-container">
    <!-- Top navigation bar -->
    <nav class="navbar">
      <div class="nav-brand"><img src="../assets/logo/socimorrow-logo-dark.svg" alt="SociMorrow" class="brand-logo" /></div>
      <div class="nav-links">
        <a href="/demo/" class="sandbox-link">Interactive demo</a>
        <LanguageSwitcher />
      </div>
    </nav>

    <main class="main-content">
      <!-- Upper half: hero area -->
      <section class="hero-section">
        <div class="hero-left">
          <div class="tag-row">
            <span class="orange-tag">{{ $t('home.tagline') }}</span>
          </div>
          
          <h1 class="main-title">
            {{ $t('home.heroTitle1') }}<br>
            <span class="gradient-text">{{ $t('home.heroTitle2') }}</span>
          </h1>
          
          <div class="hero-desc">
            <p>
              {{ $t('home.heroDesc') }}
            </p>
            <p class="slogan-text">
              {{ $t('home.slogan') }}<span class="blinking-cursor">_</span>
            </p>
          </div>
           
          <div class="decoration-square"></div>
        </div>
        
        <div class="hero-right">
          <!-- Logo area -->
          <div class="logo-container">
            <img src="../assets/logo/socimorrow-logo-dark.svg" alt="SociMorrow Logo" class="hero-logo" />
          </div>
          
          <button class="scroll-down-btn" :aria-label="$t('home.scrollDown')" @click="scrollToBottom">
            ↓
          </button>
        </div>
      </section>

      <!-- Lower half: two-column layout -->
      <section class="dashboard-section">
        <!-- Left column: status and steps -->
        <div class="left-panel">
          <div class="panel-header">
            <span class="status-dot">■</span> {{ $t('home.systemStatus') }}
          </div>
          
          <h2 class="section-title">{{ $t('home.systemReady') }}</h2>
          <p class="section-desc">
            {{ $t('home.systemReadyDesc') }}
          </p>
          
          <!-- Metric cards -->
          <div class="metrics-row">
            <div class="metric-card">
              <div class="metric-value">{{ $t('home.metricLlm') }}</div>
              <div class="metric-label">{{ $t('home.metricLlmDesc') }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-value">{{ $t('home.metricPlatforms') }}</div>
              <div class="metric-label">{{ $t('home.metricPlatformsDesc') }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-value">{{ $t('home.metricChat') }}</div>
              <div class="metric-label">{{ $t('home.metricChatDesc') }}</div>
            </div>
          </div>

          <!-- Simulation workflow steps (new section) -->
          <div class="steps-container">
            <div class="steps-header">
               <span class="diamond-icon">◇</span> {{ $t('home.workflowSequence') }}
            </div>
            <div class="workflow-list">
              <div class="workflow-item">
                <span class="step-num">01</span>
                <div class="step-info">
                  <div class="step-title">{{ $t('home.step01Title') }}</div>
                  <div class="step-desc">{{ $t('home.step01Desc') }}</div>
                </div>
              </div>
              <div class="workflow-item">
                <span class="step-num">02</span>
                <div class="step-info">
                  <div class="step-title">{{ $t('home.step02Title') }}</div>
                  <div class="step-desc">{{ $t('home.step02Desc') }}</div>
                </div>
              </div>
              <div class="workflow-item">
                <span class="step-num">03</span>
                <div class="step-info">
                  <div class="step-title">{{ $t('home.step03Title') }}</div>
                  <div class="step-desc">{{ $t('home.step03Desc') }}</div>
                </div>
              </div>
              <div class="workflow-item">
                <span class="step-num">04</span>
                <div class="step-info">
                  <div class="step-title">{{ $t('home.step04Title') }}</div>
                  <div class="step-desc">{{ $t('home.step04Desc') }}</div>
                </div>
              </div>
              <div class="workflow-item">
                <span class="step-num">05</span>
                <div class="step-info">
                  <div class="step-title">{{ $t('home.step05Title') }}</div>
                  <div class="step-desc">{{ $t('home.step05Desc') }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Right column: interactive console -->
        <div class="right-panel">
          <div class="console-box">
            <!-- Upload area -->
            <div class="console-section">
              <div class="console-header">
                <span class="console-label">{{ $t('home.realitySeed') }}</span>
                <span class="console-meta">{{ $t('home.supportedFormats') }}</span>
              </div>
              
              <div 
                class="upload-zone"
                :class="{ 'drag-over': isDragOver, 'has-files': files.length > 0 }"
                @dragover.prevent="handleDragOver"
                @dragleave.prevent="handleDragLeave"
                @drop.prevent="handleDrop"
                @click="triggerFileInput"
                role="button"
                tabindex="0"
                :aria-label="$t('home.uploadLabel')"
                @keydown.enter.self.prevent="triggerFileInput"
                @keydown.space.self.prevent="triggerFileInput"
              >
                <input
                  ref="fileInput"
                  type="file"
                  multiple
                  accept=".pdf,.md,.txt"
                  @change="handleFileSelect"
                  style="display: none"
                  :disabled="loading"
                />
                
                <div v-if="files.length === 0" class="upload-placeholder">
                  <div class="upload-icon">↑</div>
                  <div class="upload-title">{{ $t('home.dragToUpload') }}</div>
                  <div class="upload-hint">{{ $t('home.orBrowse') }}</div>
                </div>
                
                <div v-else class="file-list">
                  <div v-for="(file, index) in files" :key="index" class="file-item">
                    <span class="file-icon">📄</span>
                    <span class="file-name">{{ file.name }}</span>
                    <button @click.stop="removeFile(index)" class="remove-btn" :aria-label="$t('home.removeFile', { name: file.name })">×</button>
                  </div>
                </div>
              </div>

              <ul v-if="rejected.length" class="rejected-list" role="alert">
                <li v-for="(item, index) in rejected" :key="index">{{ $t(item.reason, { name: item.name }) }}</li>
              </ul>

              <p class="guide-text">{{ $t('home.uploadGuide') }}</p>
              <button type="button" class="example-btn" @click="loadExample" :disabled="loading">
                {{ $t('home.tryExample') }}
              </button>
            </div>

            <!-- Divider -->
            <div class="console-divider">
              <span>{{ $t('home.inputParams') }}</span>
            </div>

            <!-- Input area -->
            <div class="console-section">
              <div class="console-header">
                <span class="console-label">{{ $t('home.simulationPrompt') }}</span>
              </div>
              <div class="input-wrapper">
                <textarea
                  ref="promptInput"
                  v-model="formData.simulationRequirement"
                  class="code-input"
                  :aria-label="$t('home.simulationPrompt')"
                  :placeholder="$t('home.promptPlaceholder')"
                  rows="6"
                  :disabled="loading"
                ></textarea>
              </div>

              <p class="guide-text">{{ $t('home.promptGuide') }}</p>

              <div class="chip-list">
                <button
                  v-for="key in exampleQuestionKeys"
                  :key="key"
                  type="button"
                  class="question-chip"
                  :disabled="loading"
                  @click="useQuestion($t(key))"
                >
                  {{ $t(key) }}
                </button>
              </div>

              <div v-if="showWarning" class="prompt-warning" role="alert">
                <p>{{ $t('home.unclearWarning') }}</p>
                <div class="warning-actions">
                  <button type="button" class="warning-btn" @click="editQuestion">
                    {{ $t('home.editQuestion') }}
                  </button>
                  <button type="button" class="warning-btn" @click="launch" :disabled="!canSubmit || loading">
                    {{ $t('home.startAnyway') }}
                  </button>
                </div>
              </div>
            </div>

            <!-- Launch button -->
            <div class="console-section btn-section">
              <button 
                class="start-engine-btn"
                @click="startSimulation"
                :disabled="!canSubmit || loading"
              >
                <span v-if="!loading">{{ $t('home.startEngine') }}</span>
                <span v-else>{{ $t('home.initializing') }}</span>
                <span class="btn-arrow">→</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- History project database -->
      <HistoryDatabase />
    </main>
  </div>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import HistoryDatabase from '../components/HistoryDatabase.vue'
import LanguageSwitcher from '../components/LanguageSwitcher.vue'
import { setPendingUpload } from '../store/pendingUpload'

const router = useRouter()
const { t } = useI18n()

// Built-in sample for first-time users
const EXAMPLE_FILE_NAME = 'bus-fare-example.txt'
const EXAMPLE_DOCUMENT = `City Council Announces Bus Fare Increase

The Riverton City Council announced on Monday that public bus fares will rise from $1.50 to $2.50 starting next month. Mayor Laura Chen said the increase is needed to fund new electric buses and longer evening service.

The Riverton Students Union criticized the decision, saying many students depend on buses and cannot afford the higher fare. Union president Omar Haddad called for a discounted student pass.

Local business owner Maria Lopez, who runs a cafe near the central station, worries fewer people will come downtown. Meanwhile, the environmental group Green Riverton welcomed the investment in electric buses but asked the council to protect low-income riders.

Transit Authority director James Patel said a reduced-fare program for seniors and low-income residents is being considered.
`

const exampleQuestionKeys = [
  'home.exampleQuestion1',
  'home.exampleQuestion2',
  'home.exampleQuestion3',
  'home.exampleQuestion4'
]

// Rough check: does the text read like a prediction question?
const PREDICTION_WORDS = /\b(predict|forecast|react|reaction|response|respond|opinion|public|will|how|what|which|who|impact|effect|sentiment|debate|spread)/i
const looksUnclear = (text) => {
  const trimmed = text.trim()
  return trimmed.split(/\s+/).length < 6 || !PREDICTION_WORDS.test(trimmed)
}

// Form data
const formData = ref({
  simulationRequirement: ''
})

// File list
const files = ref([])
const rejected = ref([])
const MAX_FILE_BYTES = 20 * 1024 * 1024 // backend default (MAX_FILE_SIZE_MB)

// State
const loading = ref(false)
const error = ref('')
const isDragOver = ref(false)

// File input ref
const fileInput = ref(null)
const promptInput = ref(null)

// Unclear-question warning, shown after a short pause in typing
const showWarning = ref(false)
let warningTimer = null

watch(() => formData.value.simulationRequirement, (text) => {
  clearTimeout(warningTimer)
  if (!text.trim() || !looksUnclear(text)) {
    showWarning.value = false
    return
  }
  warningTimer = setTimeout(() => {
    showWarning.value = true
  }, 600)
})

onBeforeUnmount(() => clearTimeout(warningTimer))

// Computed: whether the form can be submitted
const canSubmit = computed(() => {
  return formData.value.simulationRequirement.trim() !== '' && files.value.length > 0
})

// Trigger file selection
const triggerFileInput = () => {
  if (!loading.value) {
    fileInput.value?.click()
  }
}

// Handle file selection
const handleFileSelect = (event) => {
  const selectedFiles = Array.from(event.target.files)
  addFiles(selectedFiles)
  // Let the same file be picked again after it was removed
  event.target.value = ''
}

// Handle drag and drop
const handleDragOver = (e) => {
  if (!loading.value) {
    isDragOver.value = true
  }
}

const handleDragLeave = (e) => {
  isDragOver.value = false
}

const handleDrop = (e) => {
  isDragOver.value = false
  if (loading.value) return
  
  const droppedFiles = Array.from(e.dataTransfer.files)
  addFiles(droppedFiles)
}

// Add files
const addFiles = (newFiles) => {
  rejected.value = []
  for (const file of newFiles) {
    const ext = file.name.split('.').pop().toLowerCase()
    let reason = null
    if (!['pdf', 'md', 'txt'].includes(ext)) reason = 'home.rejectedType'
    else if (file.size > MAX_FILE_BYTES) reason = 'home.rejectedSize'
    else if (files.value.some(f => f.name === file.name && f.size === file.size && f.lastModified === file.lastModified)) reason = 'home.rejectedDuplicate'
    if (reason) rejected.value.push({ name: file.name, reason })
    else files.value.push(file)
  }
}

// Remove a file
const removeFile = (index) => {
  files.value.splice(index, 1)
  rejected.value = []
}

// Fill in the sample document and its matching question
const loadExample = () => {
  if (loading.value) return
  const sample = new File([EXAMPLE_DOCUMENT], EXAMPLE_FILE_NAME, { type: 'text/plain' })
  files.value = files.value.filter(file => file.name !== EXAMPLE_FILE_NAME)
  addFiles([sample])
  formData.value.simulationRequirement = t('home.examplePrompt')
}

const useQuestion = (question) => {
  formData.value.simulationRequirement = question
}

const editQuestion = () => {
  promptInput.value?.focus()
}

// Scroll to the bottom
const scrollToBottom = () => {
  window.scrollTo({
    top: document.body.scrollHeight,
    behavior: 'smooth'
  })
}

// Start button: warn first if the question looks unclear
const startSimulation = () => {
  if (!canSubmit.value || loading.value) return
  if (looksUnclear(formData.value.simulationRequirement)) {
    clearTimeout(warningTimer)
    showWarning.value = true
    return
  }
  launch()
}

// Start simulation - navigate immediately; API calls happen on the Process page
const launch = () => {
  if (!canSubmit.value || loading.value) return
  
  // Store the data pending upload
  setPendingUpload(files.value, formData.value.simulationRequirement)

  // Navigate to the Process page immediately (a special marker indicates a new project)
  router.push({
    name: 'Process',
    params: { projectId: 'new' }
  })
}
</script>

<style scoped>
.rejected-list {
  list-style: none;
  margin-top: 8px;
  font-size: 0.8rem;
  color: var(--error);
  overflow-wrap: anywhere;
}

.sandbox-link { color: #73dec8; text-decoration: none; font-size: 13px; font-weight: 600; margin-right: 12px; }
.sandbox-link:hover { text-decoration: underline; }

.home-container {
  min-height: 100vh;
  background: var(--bg);
  font-family: var(--font-sans);
  color: var(--text);
}

/* Top navigation */
.navbar {
  height: 60px;
  background: var(--bg);
  color: var(--on-accent);
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 40px;
}

.nav-brand {
  font-family: var(--font-sans);
  font-weight: 800;
  letter-spacing: 0;
  font-size: 1.2rem;
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 16px;
}

/* Main content area */
.main-content {
  max-width: 1400px;
  margin: 0 auto;
  padding: 60px 40px;
}

/* Hero area */
.hero-section {
  display: flex;
  justify-content: space-between;
  margin-bottom: 80px;
  position: relative;
}

.hero-left {
  flex: 1;
  padding-right: 60px;
}

.tag-row {
  display: flex;
  align-items: center;
  gap: 15px;
  margin-bottom: 25px;
  font-family: var(--font-sans);
  font-size: 0.8rem;
}

.orange-tag {
  /* Darker than --accent: white 12px text needs 4.5:1 contrast */
  background: #C93600;
  color: var(--on-accent);
  padding: 4px 10px;
  font-weight: 700;
  letter-spacing: 0;
  font-size: 0.75rem;
}

.version-text {
  color: var(--text-3);
  font-weight: 500;
  letter-spacing: 0;
}

.main-title {
  font-size: 4.5rem;
  line-height: 1.2;
  font-weight: 500;
  margin: 0 0 40px 0;
  letter-spacing: -2px;
  color: var(--text);
}

.gradient-text {
  color: var(--text);
}

.hero-desc {
  font-size: 1.05rem;
  line-height: 1.8;
  color: var(--text-2);
  max-width: 640px;
  margin-bottom: 50px;
  font-weight: 400;
  text-align: justify;
}

.hero-desc p {
  margin-bottom: 1.5rem;
}

.highlight-bold {
  color: var(--text);
  font-weight: 700;
}

.highlight-orange {
  color: var(--accent);
  font-weight: 700;
  font-family: var(--font-sans);
}

.highlight-code {
  background: rgba(255, 255, 255, 0.05);
  padding: 2px 6px;
  border-radius: 6px;
  font-family: var(--font-mono);
  font-size: 0.9em;
  color: var(--text);
  font-weight: 600;
}

.slogan-text {
  font-size: 1.2rem;
  font-weight: 520;
  color: var(--text);
  letter-spacing: 0;
  border-left: 3px solid var(--accent);
  padding-left: 15px;
  margin-top: 20px;
}

.blinking-cursor {
  color: var(--accent);
  animation: blink 1s step-end infinite;
  font-weight: 700;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

.decoration-square {
  width: 16px;
  height: 16px;
  background: var(--accent);
}

.hero-right {
  flex: 0.8;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  align-items: flex-end;
}

.logo-container {
  width: 100%;
  display: flex;
  justify-content: flex-end;
  padding-right: 40px;
}

.hero-logo {
  max-width: 500px; /* adjust logo size */
  width: 100%;
}

.scroll-down-btn {
  width: 40px;
  height: 40px;
  border: 1px solid var(--border);
  background: transparent;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: var(--accent);
  font-size: 1.2rem;
  transition: all 0.2s;
  border-radius: var(--radius);
}

.scroll-down-btn:hover {
  border-color: var(--accent);
}

/* Dashboard two-column layout */
.dashboard-section {
  display: flex;
  gap: 60px;
  border-top: 1px solid var(--border);
  padding-top: 60px;
  align-items: flex-start;
}

.dashboard-section .left-panel,
.dashboard-section .right-panel {
  display: flex;
  flex-direction: column;
}

/* Left panel */
.left-panel {
  flex: 0.8;
}

.panel-header {
  font-family: var(--font-sans);
  font-size: 0.8rem;
  color: var(--text-3);
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 20px;
}

.status-dot {
  color: var(--accent);
  font-size: 0.8rem;
}

.section-title {
  font-size: 2rem;
  font-weight: 520;
  margin: 0 0 15px 0;
}

.section-desc {
  color: var(--text-2);
  margin-bottom: 25px;
  line-height: 1.6;
}

.metrics-row {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  margin-bottom: 15px;
}

.metric-card {
  border: 1px solid var(--border);
  padding: 16px 18px;
  flex: 1;
  min-width: 140px;
  border-radius: var(--radius);
}

.metric-value {
  font-family: var(--font-sans);
  font-size: 1.15rem;
  font-weight: 600;
  margin-bottom: 5px;
}

.metric-label {
  font-size: 0.85rem;
  color: var(--text-3);
}

/* Simulation workflow steps */
.steps-container {
  border: 1px solid var(--border);
  padding: 30px;
  position: relative;
  border-radius: var(--radius);
}

.steps-header {
  font-family: var(--font-sans);
  font-size: 0.8rem;
  color: var(--text-3);
  margin-bottom: 25px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.diamond-icon {
  font-size: 1.2rem;
  line-height: 1;
}

.workflow-list {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.workflow-item {
  display: flex;
  align-items: flex-start;
  gap: 20px;
}

.step-num {
  font-family: var(--font-mono);
  font-weight: 700;
  color: var(--text);
  opacity: 0.3;
}

.step-info {
  flex: 1;
}

.step-title {
  font-weight: 520;
  font-size: 1rem;
  margin-bottom: 4px;
}

.step-desc {
  font-size: 0.85rem;
  color: var(--text-2);
}

/* Right interactive console */
.right-panel {
  flex: 1.2;
}

.console-box {
  border: 1px solid var(--border-strong); /* outer solid line */
  padding: 8px; /* padding creates a double border look */
  border-radius: var(--radius);
}

.console-section {
  padding: 20px;
}

.console-section.btn-section {
  padding-top: 0;
}

.console-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 15px;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  color: var(--text-2);
}

.upload-zone {
  border: 1px dashed var(--border-strong);
  height: 200px;
  overflow-y: auto;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.3s;
  background: var(--surface-2);
  border-radius: var(--radius);
}

.upload-zone.has-files {
  align-items: flex-start;
}

.upload-zone:hover {
  background: var(--surface-2);
  border-color: var(--border-strong);
}

.upload-placeholder {
  text-align: center;
}

.upload-icon {
  width: 40px;
  height: 40px;
  border: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 15px;
  color: var(--text-3);
  border-radius: var(--radius);
}

.upload-title {
  font-weight: 500;
  font-size: 0.9rem;
  margin-bottom: 5px;
}

.upload-hint {
  font-family: var(--font-sans);
  font-size: 0.75rem;
  color: var(--text-3);
}

.file-list {
  width: 100%;
  padding: 15px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.file-item {
  display: flex;
  align-items: center;
  background: var(--surface);
  padding: 8px 12px;
  border: 1px solid var(--border);
  font-family: var(--font-sans);
  font-size: 0.85rem;
  border-radius: var(--radius);
}

.file-name {
  flex: 1;
  margin: 0 10px;
}

.remove-btn {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 1.2rem;
  color: var(--text-3);
  border-radius: var(--radius);
}

.guide-text {
  margin: 10px 0 0;
  font-size: 0.8rem;
  line-height: 1.5;
  color: var(--text-2);
}

.example-btn,
.question-chip,
.warning-btn {
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  font-family: var(--font-sans);
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
  border-radius: var(--radius);
}

.example-btn {
  margin-top: 12px;
  padding: 8px 14px;
  border-color: var(--border-strong);
  font-weight: 700;
}

.example-btn:hover:not(:disabled),
.question-chip:hover:not(:disabled),
.warning-btn:hover:not(:disabled) {
  border-color: var(--accent);
  color: var(--accent);
}

.example-btn:disabled,
.question-chip:disabled,
.warning-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.question-chip {
  padding: 6px 10px;
  text-align: left;
  line-height: 1.4;
  background: var(--surface-2);
  border-radius: var(--radius);
}

.prompt-warning {
  margin-top: 12px;
  padding: 12px 15px;
  border: 1px solid var(--accent);
  border-left-width: 3px;
  font-size: 0.85rem;
  line-height: 1.5;
  border-radius: var(--radius);
}

.prompt-warning p {
  margin: 0 0 10px;
}

.warning-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.warning-btn {
  padding: 6px 12px;
}

.console-divider {
  display: flex;
  align-items: center;
  margin: 10px 0;
}

.console-divider::before,
.console-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--surface-2);
}

.console-divider span {
  padding: 0 15px;
  font-family: var(--font-mono);
  font-size: 0.7rem;
  color: var(--text-3);
  letter-spacing: 0;
}

.input-wrapper {
  position: relative;
  border: 1px solid var(--border);
  background: var(--surface-2);
  border-radius: var(--radius);
}

.code-input {
  width: 100%;
  border: none;
  background: transparent;
  padding: 20px;
  font-family: var(--font-mono);
  font-size: 0.9rem;
  line-height: 1.6;
  resize: vertical;
  outline: none;
  min-height: 150px;
}

.model-badge {
  position: absolute;
  bottom: 10px;
  right: 15px;
  font-family: var(--font-sans);
  font-size: 0.7rem;
  color: var(--text-3);
}

.start-engine-btn {
  width: 100%;
  background: var(--accent);
  color: var(--on-accent);
  border: none;
  padding: 20px;
  font-family: var(--font-sans);
  font-weight: 700;
  font-size: 1.1rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: pointer;
  transition: all 0.3s ease;
  letter-spacing: 0;
  position: relative;
  overflow: hidden;
  border-radius: var(--radius);
}

/* Clickable state (not disabled) */
.start-engine-btn:not(:disabled) {
  background: var(--accent);
  border: 1px solid var(--border-strong);
  animation: pulse-border 2s infinite;
}

.start-engine-btn:hover:not(:disabled) {
  background: var(--accent);
  border-color: var(--accent);
  transform: translateY(-2px);
}

.start-engine-btn:active:not(:disabled) {
  transform: translateY(0);
}

.start-engine-btn:disabled {
  background: var(--surface-3);
  color: var(--text-3);
  cursor: not-allowed;
  transform: none;
  border: 1px solid var(--border);
}

/* Guide animation: subtle border pulse */
@keyframes pulse-border {
  0% { box-shadow: 0 0 0 0 rgba(255, 69, 0, 0.4); }
  70% { box-shadow: 0 0 0 6px rgba(255, 69, 0, 0); }
  100% { box-shadow: 0 0 0 0 rgba(255, 69, 0, 0); }
}

/* Responsive */
@media (max-width: 1024px) {
  .dashboard-section {
    flex-direction: column;
  }
  
  .hero-section {
    flex-direction: column;
  }
  
  .hero-left {
    padding-right: 0;
    margin-bottom: 40px;
  }
  
  .hero-logo {
    max-width: 200px;
    margin-bottom: 20px;
  }
}
</style>

<style>
/* English locale adjustments (unscoped to target html[lang]) */
html[lang="en"] .main-title {
  font-size: 3rem;
  font-family: var(--font-sans);
  letter-spacing: -1px;
}

html[lang="en"] .hero-desc {
  text-align: left;
  font-family: var(--font-sans);
  letter-spacing: 0;
}

html[lang="en"] .slogan-text {
  font-family: var(--font-sans);
  letter-spacing: 0;
}

html[lang="en"] .tag-row {
  font-family: var(--font-sans);
}

html[lang="en"] .navbar .nav-links {
  font-family: var(--font-sans);
}

/* Left pane: system status + workflow */
html[lang="en"] .status-section {
  font-family: var(--font-sans);
}

html[lang="en"] .status-section .status-ready {
  font-size: 1.6rem;
}

html[lang="en"] .status-section .metric-value {
  font-family: var(--font-sans);
  font-size: 1.4rem;
}

html[lang="en"] .workflow-list .step-title {
  font-family: var(--font-sans);
}

html[lang="en"] .workflow-list .step-desc {
  font-family: var(--font-sans) !important;
  font-size: 0.85rem !important;
  line-height: 1.5 !important;
}

html[lang="en"] .workflow-list {
  font-family: var(--font-sans);
}
</style>
