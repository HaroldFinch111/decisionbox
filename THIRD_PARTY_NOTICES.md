# 第三方来源与许可

本项目参考 [SRTP-FPGA-AGENT/fpga-tutor-web-v2](https://github.com/SRTP-FPGA-AGENT/fpga-tutor-web-v2)，固定版本 `58b7d0cc3491998b4d1d8a1155340c4c4661f6af`。

Copyright (c) 2026 YaomoHuanyue

上游采用 **MIT + NO CLAUDE License，LicenseRef-MITNC-1.0**。该许可包含附加排除条款，使用、分发和转授权需要遵守完整文本。完整许可保存在 [docs/上游许可证全文.txt](C:/Users/nosta/Desktop/决策箱/docs/上游许可证全文.txt)、`reuse-kit/upstream/LICENSE` 与 `frontend/public/UPSTREAM-LICENSE.txt`，生产构建会一同包含许可文件。

## 直接迁移与修改

| 目标文件 | 上游路径 | 调整 |
| --- | --- | --- |
| `frontend/src/shared/ui/ConfirmDialog.vue` | `frontend/src/shared/ui/ConfirmDialog.vue` | 保留原生 dialog 与焦点管理，移除教学场景注释，统一格式 |
| `frontend/src/shared/ui/EmptyState.vue` | 同相对路径 | 保留通用空状态，统一格式 |
| `frontend/src/shared/ui/SectionCard.vue` | 同相对路径 | 保留组件作为可复用基础，调整注释，当前业务页面主要使用新布局 |
| `frontend/src/shared/ui/StatusBadge.vue` | 同相对路径 | 保留组件作为可复用基础，统一格式 |
| `frontend/src/shared/api/http.ts` | 同相对路径 | 接入本机请求头、移除教学登录文案，保留信封解包、超时、上传进度和安全错误显示 |
| `frontend/src/shared/format/time.ts` | 同相对路径 | 沿用中文相对时间格式，统一格式 |

前端其余业务页面、样式和决策领域接口在本地新建。后端借鉴任务 accept/claim/recover、执行代次隔离、严格引用校验、版本冲突与显式人工确认的设计，未直接复制上游教学服务。

## 第三方依赖

Vue、Vue Router、Vite、Lucide、FastAPI、Uvicorn、httpx、pypdf、defusedxml 等依赖各自适用其原始许可。确切依赖版本记录在前后端锁文件中，不能用上游项目许可替代依赖自己的许可。

## 设计技能与配色检查

用户提供的 Apple Design Skill 保留在 `.agents/skills/apple-design/`，包含设计参考与 `scripts/contrast.mjs` 配色检查工具。技能代码及其原创文本采用 MIT License，Copyright (c) 2026 Peilin Wu，完整许可与来源说明分别保存在该目录的 `LICENSE` 和 `NOTICE.md`。其中 Apple HIG 文本的权利说明单独列于 `NOTICE.md`，不包含在技能的 MIT 授权范围内。

## v0.3 新增实现

`backend/agent_store.py`、`agent_runner.py`、`agent_model.py` 和 `agent_api.py` 在本地新建，延续上游 tutor 服务的请求幂等、事务领取与上下文边界设计，参考 ai_runs 的重启隔离和 agents/profile 的严格输出校验。模型无权写验证状态或确认草案。新聊天界面使用原有 HTTP 封装，新增界面组件和样式未复制上游教学页面。
