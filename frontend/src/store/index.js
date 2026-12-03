import Vue from 'vue';
import Vuex from 'vuex';

import ui from './modules/ui';
import studio from './modules/studio';

Vue.use(Vuex);

export default new Vuex.Store({
  modules: {
    ui,
    studio,
  },
});
