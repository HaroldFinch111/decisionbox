<script setup lang="ts">
defineProps<{ title: string; subtitle?: string; headingId?: string }>()
</script>

<template>
  <section class="section-card" :aria-labelledby="headingId">
    <header class="section-card__head">
      <div class="section-card__titles">
        <h2 :id="headingId" class="section-card__title">{{ title }}</h2>
        <p v-if="subtitle" class="section-card__subtitle">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.action" class="section-card__action"><slot name="action" /></div>
    </header>
    <slot />
  </section>
</template>

<style scoped>
.section-card {
  min-width: 0;
  padding: 22px 24px;
  /* 与登录卡同一材质：半透明白、亮白描边与蓝紫色柔和投影。 */
  border: 1px solid var(--glass-card-edge);
  border-radius: var(--radius-card);
  background: var(--glass-card);
  box-shadow: var(--glass-card-shadow);
}
.section-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 15px;
  margin-bottom: 16px;
}
.section-card__titles {
  min-width: 0;
}
.section-card__title {
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.25px;
}
.section-card__subtitle {
  margin-top: 4px;
  color: var(--color-subtle);
  font-size: 12px;
}
.section-card__action {
  flex-shrink: 0;
}
@media (max-width: 690px) {
  .section-card {
    padding: 20px;
  }
}
</style>
