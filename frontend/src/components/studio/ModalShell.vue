<template>
  <div class="mf-modal-portal">
  <div
    v-if="open"
    class="modal modal-open mf-modal"
    :class="{ 'theme-dark-modal': dark }"
    :data-theme="dark ? 'dark' : 'light'"
    @mousedown.self="$emit('close')"
  >
    <div
      class="modal-box form-modal-box"
      :style="{ maxWidth: width, width: '96vw' }"
    >
      <div class="mf-modal-head">
        <h3 class="font-bold text-lg">
          {{ title }}
        </h3>
        <button
          class="btn btn-ghost btn-sm"
          @click="$emit('close')"
        >
          关闭
        </button>
      </div>
      <slot />
    </div>
  </div>
  </div>
</template>

<script>
export default {
  name: 'ModalShell',
  props: {
    open: { type: Boolean, default: false },
    title: { type: String, default: '' },
    width: { type: String, default: '720px' },
  },
  computed: {
    dark() {
      return this.$store.getters['ui/theme'] === 'dark';
    },
  },
  mounted() {
    // 挂到 body 上，避免被侧边导航栏 / 画布的层叠上下文遮挡
    document.body.appendChild(this.$el);
    this.onKey = (e) => {
      if (e.key === 'Escape' && this.open) this.$emit('close');
    };
    window.addEventListener('keydown', this.onKey);
  },
  beforeDestroy() {
    window.removeEventListener('keydown', this.onKey);
    if (this.$el.parentNode) this.$el.parentNode.removeChild(this.$el);
  },
};
</script>

<style scoped>
.mf-modal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
  gap: 1rem;
}
.mf-modal {
  z-index: 3000;
}
.form-modal-box {
  border-radius: 20px;
  max-height: 92vh;
}
</style>
