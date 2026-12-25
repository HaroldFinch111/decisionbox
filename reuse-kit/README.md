# 决策箱本地复用材料

这里已提取参考工程中依赖范围较小的前端组件和工具函数，方便后续迁移开发。

**当前交付是源码材料与校验工具，完整决策箱应用尚未实现。**

## 来源与许可

- 来源为 [fpga-tutor-web-v2](https://github.com/SRTP-FPGA-AGENT/fpga-tutor-web-v2)。
- 固定版本为 `58b7d0cc3491998b4d1d8a1155340c4c4661f6af`。
- 上游版权为 `Copyright (c) 2026 YaomoHuanyue`。
- 完整许可证保存在 `upstream/LICENSE`，属于 `LicenseRef-MITNC-1.0`，含 NO CLAUDE 附加限制。
- `upstream/` 中的 24 个前端文件和 1 个许可证文件均按字节保留，校验值见 `manifest.json`。
- 实际复制或分发这些源码时，应保留完整许可与版权声明，并继续满足附加条款。第三方依赖各自适用其许可证。

## 已提取内容

| 分组 | 内容 | 后续用途 |
| --- | --- | --- |
| 基础组件 | SectionCard、ConfirmDialog、EmptyState、LoadState、PrimaryButton | 审阅面板、空状态、重试、经验确认 |
| 状态展示 | StatusBadge、StatusBar | 候选状态与审阅进度 |
| 文件交互 | FileCard、FileDropOverlay、fileKinds | 导入文件、上传状态和拖入交互 |
| 原文预览 | PdfViewer、prepare-pdfjs.mjs | 私有 PDF 逐页查看 |
| 请求层 | http、useAsync | 响应解析、中文错误、上传进度、过期请求隔离 |
| 通用工具 | url、time、usePopover | 外链协议校验、时间显示、键盘与焦点交互 |
| 样式 | theme.css、components.css | 初始主题变量与响应式面板样式 |
| 上游测试 | 5 个 `.spec.ts` | 后续接入 Vitest 后继续验证 |

## 为什么没有整包复制附件草稿

`shared/files/attachments.ts` 同时导入了 `features/auth/session`。直接复制会把教学身份、账号会话等依赖一起引入。后续应将下载和鉴权能力改为注入参数，再迁入 `useAttachmentDraft`。当前已提取不依赖教学账号的文件卡片、类型函数与拖入组件。

后端附件解析、任务执行、模型网关和画像模块仍放在完整参考快照中。它们涉及数据库、存储、Linux 隔离和教学业务，已在源码索引中标出改造入口。

## 依赖与接入说明

本轮未安装 npm 依赖，没有新增 `node_modules`，也没有执行上游构建脚本。

未来接入 Vue 应用时，所需包在原版本中的声明如下。

| 包 | 上游声明 | 用途 |
| --- | --- | --- |
| vue | `^3.5.18` | 单文件组件与响应式工具 |
| vue-router | `^4.5.1` | usePopover 换页时关闭 |
| @lucide/vue | `^1.47.0` | 图标 |
| pdfjs-dist | `6.3.289` | PDF 与 worker |
| vitest | `^5.0.5` | 保存的上游测试 |

这些声明记录来源版本，安装前仍应确认可用版本、依赖安全与许可证。Vue 单文件组件需要 Vite、Vue 插件和 TypeScript 等构建工具，当前目录没有应用入口或完整构建配置。

接入时需要完成以下工作。

1. 将选定文件放入新工程的相同相对路径，保留许可说明。
2. 在新应用入口导入 `shared/styles/theme.css` 和 `shared/styles/components.css`，按需要覆盖品牌变量。
3. 将 `http.ts` 的 `/api` 前缀、响应信封和 token 方案与新后端统一。上传函数目前要求 token，不能直接当成匿名上传入口。
4. 使用 PDF 组件时运行 `prepare-pdfjs.mjs`，将字体、CMap 和 wasm 随应用部署。`public/pdfjs` 是生成资源，提取时没有复制依赖包内容。
5. PDF 当前只绘制页面图像。引用跳页、可选文字层与逐字高亮还需要实现，原错误提示中的“学生”文案也应调整。
6. `fileKinds` 只判断展示类型，后端仍须验证文件真实格式。

## 已执行的离线验证

在工作区根目录运行以下命令。

```powershell
python scripts/inspect_reference.py
python -B -m unittest discover -s scripts -p test_inspect_reference.py -v
node --test reuse-kit/tests/pure-modules.test.mjs
```

本轮使用 Python 3.13.12 和 Node.js 24.16.0。Node 原生 TypeScript 类型擦除用于加载三个纯函数模块，12 项冒烟测试全部通过。该结果不覆盖 Vue 组件、HTTP 上传、PDF 渲染、模型质量或后端运行。

提取与索引脚本另有 5 项单元测试全部通过，覆盖字节保留、整批提取前拒绝覆盖用户修改、实际源码行号、缺失标记报错与类型导入提取。

`inspect_reference.py` 不联网。它检查参考版本、文件哈希、选定文件的静态相对导入以及 Python 源文件语法，并更新本地清单与源码索引。静态导入检查不替代 TypeScript 编译。

首次提取或补齐缺失文件可以使用 `python scripts/inspect_reference.py --extract`。如目标已有修改，脚本会保留修改并停止提取。后续正式改造应复制到新应用目录，便于继续与原始材料核对。
