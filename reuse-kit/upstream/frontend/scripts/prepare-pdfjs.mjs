// 报告预览所需的字体和解码资源随前端部署，不依赖 CDN 或第三方文档服务。
import { cp, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

for (const directory of ['cmaps', 'standard_fonts', 'wasm']) {
  const destination = fileURLToPath(new URL(`../public/pdfjs/${directory}/`, import.meta.url))
  await mkdir(destination, { recursive: true, mode: 0o755 })
  await cp(
    fileURLToPath(new URL(`../node_modules/pdfjs-dist/${directory}/`, import.meta.url)),
    destination,
    { recursive: true },
  )
}
