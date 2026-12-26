<template>
  <div class="error-banner" role="alert">
    <span class="error-banner-message">{{ message }}</span>
    <button v-if="retry" type="button" class="error-banner-btn" @click="$emit('retry')">{{ $t('common.retry') }}</button>
    <router-link v-if="home" to="/" class="error-banner-btn">{{ $t('common.backHome') }}</router-link>
  </div>
</template>

<script setup>
defineProps({
  message: String,
  retry: { type: Boolean, default: true },
  home: Boolean
})
defineEmits(['retry'])
</script>

<style scoped>
.error-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 10px 16px;
  background: var(--surface);
  border-bottom: 1px solid var(--error);
  color: var(--text);
  font-size: 13px;
  flex-shrink: 0;
}

.error-banner-message {
  flex: 1;
  min-width: 180px;
  overflow-wrap: anywhere;
}

.error-banner-btn {
  padding: 6px 14px;
  font-size: 12px;
  font-weight: 600;
  background: var(--surface-2);
  color: var(--text);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  cursor: pointer;
  text-decoration: none;
}
</style>
