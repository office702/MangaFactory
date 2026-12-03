# 画面工坊前端

Vue 2 + Vuex + Vue Router + Tailwind/DaisyUI，界面改编自 AI Story（CC BY-NC-SA 4.0，见 LICENSE.md）。

```powershell
npm install
npm run build   # 输出到 frontend/dist，由 Django（127.0.0.1:8100）直接提供
npm run dev     # 开发：http://localhost:3000，/api 与 /media 代理到 127.0.0.1:8100
```

新增 Tailwind 类名后需重新生成 `src/output.css`：`npx tailwindcss -i src/input.css -o src/output.css`。
