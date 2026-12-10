# 网页版与桌面版

桌面实现保留于 src/，现有 Windows 包位于 dist/StarboundCodex.exe。
网页版位于 web/，复用 data/ 与 assets/；构建命令：

```shell
python scripts/build_web.py
node --test web/logic.test.mjs
python -m http.server 8765 --directory build/pages
```

GitHub Pages 使用 .github/workflows/pages.yml 自动构建部署。仓库 Settings → Pages 的 Source 应选 GitHub Actions。

浏览器版将库存、已掌握标记与主题保存到当前网站的 localStorage，支持 JSON 导入导出；不会自动访问或同步 Windows 用户目录库存。
网页复用料理原图、材料变种、品质和颜色条件；多槽位通过联合分配判断库存，特殊未知槽位显示不足。
原生 Qt 动画与浏览器排版不完全相同，移动端采用响应式布局。

图鉴数据及图片来源：木木星布谷地攻略与本地菜谱工作簿。
