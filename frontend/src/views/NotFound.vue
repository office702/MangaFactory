<template>
  <div class="page-shell">
    <div class="empty-state">
      <div class="empty-hero">
        404 · 页面不存在
      </div>
      <p class="empty-hint">
        地址可能已变更。
      </p>
      <button
        class="secondary-action"
        @click="$router.push('/cases')"
      >
        返回病例列表
      </button>
    </div>
  </div>
</template>

<script>
export default { name: 'NotFound' };
</script>
