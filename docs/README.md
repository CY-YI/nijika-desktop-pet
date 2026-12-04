# 文档索引与维护规则

本目录是文档入口和维护约定的唯一索引。根目录保留现有文档，以免破坏历史链接；新增文档优先放入 `docs/`，并在本页登记。

## 按任务找文档

### 安装、使用与接入

- [项目总览与当前状态](../README.md)
- [安装与运行](../INSTALL.md)
- [MAGPIE Agent 接入](../AGENT_SETUP.md)
- [朋友试用说明](../FRIEND_TRIAL_GUIDE.md)
- [通知协议](../NOTIFICATION_PROTOCOL.md)

### 开发与接口

- [源码开发指南](../DEVELOPMENT.md)
- [架构说明](../ARCHITECTURE.md)
- [接口清单](../INTERFACES.md)
- [皮肤格式](../SKIN_FORMAT.md)
- [第三方声明](../THIRD_PARTY_NOTICES.md)

### 需求、计划与变更

- [需求与决策记录](../REQUIREMENTS.md)
- [当前待办](../TODO.md)
- [变更记录](../CHANGELOG.md)
- [部署与回退记录](../ROLLBACK.md)

### 发布与验收

- [发布检查单](../PUBLISHING.md)
- [公开发布边界](../PUBLIC_RELEASE.md)
- [干净 Windows 安装方案](../CLEAN_WINDOWS_INSTALL_PLAN.md)

### 语音包

- [语音目录说明](../assets/voice/README.md)
- [GPT-SoVITS 日语语音包](../assets/voice/nijika/gpt-sovits/README.md)
- [语音通道清单](../assets/voice/nijika/gpt-sovits/voice-channel.json)

## 权威信息分工

| 文档 | 只记录什么 | 不再重复什么 |
| --- | --- | --- |
| `README.md` | 产品定位、当前入口、最近一次整体状态 | 逐文件实现细节 |
| `CHANGELOG.md` | 已完成的用户可见变化 | 未定的候选方案 |
| `TODO.md` | 正在进行或明确待办的事项 | 已完成的历史流水 |
| `REQUIREMENTS.md` | 需求取舍、验收口径、Won't-have | 部署命令 |
| `ROLLBACK.md` | 正式部署点、备份路径、恢复步骤 | 日常开发备份 |
| `PUBLISHING.md` | 发布构建、签名、附件和验收证据 | 源码架构说明 |
| `INTERFACES.md` | 模块/API/数据结构契约 | 产品背景 |
| `docs/README.md` | 文档入口、维护规则、Git 边界 | 具体功能说明 |

更新规则：

1. 功能完成后先更新 `CHANGELOG.md`，再更新 `TODO.md` 的勾选状态。
2. 影响安装、数据或回退方式的改动，必须同步 `ROLLBACK.md`。
3. 新增长期文档时，在本页对应分类登记；过期文档不直接删除，先在下节说明归档位置。
4. 任何“当前状态”描述只写在 `README.md` 顶部或对应文档的最新日期段，历史段保留日期，不追改成现在时。
5. 提交前运行 `git diff --check`，并确认没有把本机路径、数据库、语料或日志写进公开文档。

## 本地目录与公开仓库边界

以下内容只属于本机开发环境，已在 `.gitignore` 中排除，不应上传公开仓库：

| 路径 | 性质 | 处理方式 |
| --- | --- | --- |
| `.venv/` | 本机 Python 环境 | 可重建，保留本机 |
| `build/` | PyInstaller 中间产物 | 可重建，清理 |
| `dist/`、`dist-next/` | 本机构建和候选 | 只保留当前验证候选，其余清理 |
| `dist-release/` | 旧发布包 | 只保留最近一个 GitHub Release 参考 |
| `backups/` | 回退快照 | 按 `ROLLBACK.md` 保留，不上传 |
| `diagnostics/` | 验收证据和截图 | 按需保留，不上传 |
| `assets/voice/**/*.wav`、`*.mp3` | 个人使用语音 | **只保留本机，不上传** |
| `*.sqlite3`、`voice-state.json`、`voice-preview.json` | 运行数据 | 不上传 |
| `challenge-cup-notice.pdf`、`ppt-build-*` | 与桌宠无关的材料 | 已移出仓库到本机归档 |

语音素材的授权边界见 [第三方声明](../THIRD_PARTY_NOTICES.md) 和 [语音目录说明](../assets/voice/README.md)。公开仓库只提交语音清单、台词说明和播放代码；复现语音需要使用者自行准备有权使用的音频。

## 本机归档

2026-12-05 清理时，与桌宠无关的挑战杯通知、PPT 构建目录、旧文档预览 ZIP 和已经取消的 Kalie 试音样例被移到仓库外的本机归档目录：

`_workspace-archive\提示功能作用的桌宠-20261205`

归档不属于 Git 仓库，也不参与构建。确认不再需要后可由用户自行删除。

## 公开仓库提交前检查

1. `git status --short` 中没有 `.venv`、`build`、`dist*`、`backups`、`diagnostics`、数据库或音频。
2. `git diff --cached --stat` 只包含源码、测试、清单和文档。
3. `git diff --cached --check` 通过。
4. `python -m unittest discover -s tests` 通过；没有本机语音包时，音频完整性测试应显示为跳过。
5. 涉及角色、图标、截图或语音时，重新阅读 [公开发布边界](../PUBLIC_RELEASE.md) 和 [第三方声明](../THIRD_PARTY_NOTICES.md)。
