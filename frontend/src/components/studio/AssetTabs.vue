<template>
  <div class="tab-switch">
    <button
      :class="{ active: active === 'assets' }"
      @click="go('/assets')"
    >
      资产圣经
    </button>
    <button
      :class="{ active: active === 'library' }"
      @click="go('/assets/library')"
    >
      素材库
    </button>
  </div>
</template>

<script>
export default {
  name: 'AssetTabs',
  props: { active: { type: String, default: 'assets' } },
  methods: {
    go(p) {
      if (this.$route.path !== p) this.$router.push(p);
    },
  },
};
</script>
