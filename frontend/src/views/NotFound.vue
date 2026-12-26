<template>
  <div class="not-found">
    <nav class="navbar">
      <router-link to="/" :aria-label="$t('common.backHome')"><img src="../assets/logo/socimorrow-logo-dark.svg" alt="SociMorrow" class="brand-logo" /></router-link>
      <LanguageSwitcher />
    </nav>
    <main class="content">
      <p class="code">404</p>
      <h1>{{ $t('notFound.title') }}</h1>
      <p class="desc">{{ $t('notFound.desc') }}</p>
      <router-link to="/" class="home-btn">{{ $t('common.backHome') }}</router-link>
    </main>
  </div>
</template>

<script setup>
import LanguageSwitcher from '../components/LanguageSwitcher.vue'
</script>

<style scoped>
.not-found { min-height: 100vh; background: var(--bg); color: var(--text); }
.navbar { height: 60px; display: flex; justify-content: space-between; align-items: center; padding: 0 24px; border-bottom: 1px solid var(--border); }
.content { max-width: 640px; margin: 0 auto; padding: 80px 24px; }
.code { font-family: var(--font-mono); color: var(--accent); font-weight: 700; margin-bottom: 12px; }
h1 { font-size: 2rem; font-weight: 500; margin-bottom: 16px; }
.desc { color: var(--text-2); margin-bottom: 32px; }
.home-btn { display: inline-block; padding: 12px 24px; border: 1px solid var(--border-strong); border-radius: var(--radius); color: var(--text); text-decoration: none; font-weight: 600; font-size: 14px; }
.home-btn:hover { background: var(--surface-2); }
</style>
