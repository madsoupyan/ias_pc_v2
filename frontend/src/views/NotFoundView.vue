<template>
  <div class="not-found">
    <section class="not-found__card">
      <p class="not-found__eyebrow">Integrated Automation System</p>
      <div class="not-found__code">404</div>
      <h1>Page not found</h1>
      <p class="not-found__copy">The page you requested does not exist.</p>
      <router-link class="btn btn--primary" to="/dashboard">
        <i class="bi-arrow-left" aria-hidden="true" />
        Back to dashboard
      </router-link>
    </section>
  </div>
</template>

<script setup>
</script>

<style scoped>
.not-found {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--app-bg);
  background-image: radial-gradient(circle, var(--app-bg-dot) 1px, transparent 1px);
  background-size: 20px 20px;
}

.not-found__card {
  width: min(100%, 420px);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 36px 32px;
  box-sizing: border-box;
  background: linear-gradient(145deg, var(--surface-overlay), var(--surface-overlay-alt));
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px var(--shadow);
  text-align: center;
}

.not-found__eyebrow {
  margin: 0;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.not-found__code {
  color: var(--positive);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 64px;
  font-weight: 700;
  line-height: 1;
}

.not-found h1 {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 20px;
  font-weight: 700;
}

.not-found__copy {
  margin: 0 0 10px;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
}
</style>
