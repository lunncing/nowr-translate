# NoWr-Translate v1 项目回顾

> 日期：2026-08-18
> 项目路径：`D:\hermes\workspace\projects\nowr-translate-v1\`
> 活跃源码：`D:\NoWr-Translate-v1-Windows\NoWr-Translate-v1-Source\`
> 最终版本：V4.4（user-only prompt + 空连接响应修复）
> 最终 Codex 复审：**PASS**

---

## 一、项目背景

用户的 NoWr-Translate 是一个 Windows 本地 AI 划词翻译器，支持 OpenAI 兼容接口，使用 PySide6 构建。用户有两个本地模型：

- **Hy-MT2-30B**：通过 `/v1/chat/completions` 调用，使用 system/user messages；
- **MiLMMT-46-12B**：通过 `/v1/completions` 调用，使用 raw prompt。

原始程序固定调用 `/v1/chat/completions`，导致 MiLMMT 出现空返回和段落串联问题。

## 二、问题时间线与修复版本

| 版本 | 问题 | 根因 | 修复 | 验证 | 状态 |
|---|---|---|---|---|---|
| V1 | MiLMMT 空返回、段落串联 | 程序固定调用 `/chat/completions`，MiLMMT 的 chat template 把 message content 拼接，与官方 raw completion 路径不一致 | 增加 `api_mode` 配置项，支持 `completions` 和 `chat_completions` 双模式 | py_compile + 自检 + HTTP + 构建 + EXE + Codex PASS | CLOSED |
| V2 返修 | Codex 发现 Completions 模式下单词本词典提示词被静默忽略 | `build_completion_payload()` 不读取 `config["prompt"]`，Alt+C 的词典提示词丢失 | 单词本请求临时切换到 Chat 模式（复制配置，不写回） | 同上 | CLOSED |
| V4 | 自定义提示词在 Completions 模式下不生效 | `build_completion_payload()` 只发送固定 raw 模板，从不读取用户提示词；Chat 配置中字面量 `\n` 未转换为真实换行 | **用户决定改为 user-only prompt policy**：默认提示词为空；Chat/Completions 共用 `build_user_prompt()`；支持 `{text}`/`{target_language}` 占位符和字面换行归一化 | 同上 | CLOSED |
| V4.3 | 连接测试仍使用内置探测句子 | `CONNECTION_PROBE_CHAT` 和 `CONNECTION_PROBE_COMPLETIONS` 是程序内置的模型提示词文本 | `connection_probe_text()` 改为 `build_user_prompt(config, "")`，移除所有内置探测常量 | 同上 | CLOSED |
| V4.4 | 连接测试返回合法 JSON 但 `choices[0].text` 为空，程序误报"接口响应格式不兼容" | 连接测试用空选中文本，MiLMMT 返回 `finish_reason=stop`、空文本；普通翻译的严格空结果校验被错误用于连接测试 | 增加仅连接测试使用的 `allow_empty_response=True`；普通翻译仍严格拒绝空结果；成功提示区分"HTTP 已建立、模型未生成文本" | 同上 + 候选 EXE 自检 | CLOSED |

## 三、关键设计决策

### 1. 双 API 模式

```
chat_completions（默认）→ {api_base}/chat/completions
  - messages: [{"role": "user", "content": build_user_prompt(config, text)}]
  - temperature/top_p 来自配置

completions → {api_base}/completions
  - prompt: build_user_prompt(config, text)
  - temperature: 0.0, top_k: 1, max_tokens: 512
```

两种模式共用 `build_user_prompt()` 的输出，差别只在 HTTP 传输形状。

### 2. User-only prompt policy（用户核心要求）

- `DEFAULT_PROFILE["prompt"] = ""`（空字符串）
- 程序不注入任何模型提示词文本：
  - 没有 system prompt
  - 没有强化包装（`[必须遵守的翻译要求]`）
  - 没有官方翻译模板（`Translate this from...`）
  - 没有单词本词典提示词
  - 没有连接测试探测句子
- 所有模型提示词只能来自用户在提示词编辑器中的输入
- 支持 `{text}` 和 `{target_language}` 占位符替换
- 用户提示词中的字面量 `\r\n`、`\n`、`\r` 转换为真实换行
- 提示词为空时只发送选中文本
- 已有的用户提示词不被程序改写或删除

### 3. 连接测试空响应处理

- 普通翻译：空结果 → `RuntimeError`（严格模式）
- 连接测试：空结果 → 成功（`allow_empty_response=True`）
- 成功提示：`"HTTP 请求成功；模型未生成文本（连接已建立）"`

## 四、Hermes 工作流实践

### 角色分工

| 角色 | 职责 | 本轮执行 |
|---|---|---|
| Hermes（总指挥） | SPEC、委派、监控、独立验收、送审、汇总 | ✅ 全程执行 |
| DSH（编写） | 全部代码编写与返修 | ✅ V1/V2/V4/V4.3/V4.4 |
| Codex（审查） | 完整代码可见性审查 | ✅ V1→CHANGES_REQUIRED, V2→PASS, V4.3→PASS, V4.4→PASS |

### 隔离开发流程

1. 在 `D:\hermes\worktrees\nowr-translate-api-mode` 隔离 worktree 中开发
2. DSH 只在 worktree 内修改代码，不触碰活跃源码
3. Hermes 独立运行 py_compile、自检、HTTP 测试、构建、EXE 自检
4. Codex 从文件系统完整读取代码审查（不通过粘贴代码到 prompt）
5. Codex PASS 后才同步到活跃源码 `D:\NoWr-Translate-v1-Windows\NoWr-Translate-v1-Source\`

### DSH 监控

- 每 60–90 秒运行 `reasoning-monitor.py`
- 全程 `let_me_total=0`，`EXCESSIVE=False`
- `we_total` 较高是 `anchored-standard` 的正常锚定轨迹
- DSH 多次因 WSL 中 Windows Python 可执行文件挂起而超时（`timeout 900/1500` 到期），但代码均已写入磁盘

### Codex CLI 问题

- Codex CLI（`codex exec`）多次在完成完整分析后外层进程不退出
- 解决方案：确认分析已完成（diff 哈希、git status、文件覆盖均正常）后终止卡住的进程，用 `codex exec resume --last` 恢复同一会话，发送 finalize 指令获取最终 verdict
- `--output-last-message` 参数用于将最终消息写入文件

## 五、教训与经验

### 1. 旧 EXE 并存是高发现场风险

根目录同时存在旧版、API-mode 候选版和 user-only 版三个 EXE。用户可能实际运行的是旧版，导致"提示词不生效"的假象。

**教训**：每次部署新版本时，应明确告知用户当前应启动的 EXE 路径和 SHA-256；旧 EXE 应及时清理或重命名。

### 2. "模型输出相似"不等于"请求被缓存"

用户报告 A→E 提示词轮换后结果相似。代码审查和本地 HTTP 轮换测试确认每次发送的 payload 不同。模型输出相似不能替代 HTTP 请求证据。

**教训**：区分"代码行为"和"用户主观观察"；需要服务器日志或请求抓包才能确认实际 payload。

### 3. 连接测试和普通翻译的空响应语义不同

连接测试用空选中文本发送请求，模型可能返回空完成。这是合法的 HTTP 响应，不应误报为格式错误。

**教训**：同一个解析器在不同调用场景下需要不同的严格程度；`allow_empty_response` 标志是一个干净的最小修复。

### 4. user-only prompt policy 需要彻底执行

初版 V4 移除了 system prompt 和官方模板，但仍保留了连接测试内置探测句子。用户发现后要求继续移除。

**教训**：用户要求"零提示词注入"时，必须检查所有模型提示词路径，包括连接测试、单词本、调试探针等非翻译路径。

### 5. DSH 在 WSL 中运行 Windows 可执行文件容易挂起

DSH 在 WSL 中尝试运行 `python.exe` 或 `where.exe` 等 Windows 程序时经常挂起，导致 `timeout` 到期。

**教训**：DSH 任务 SPEC 中应明确"不要运行 Windows 可执行文件或安装包"；Hermes 在 Windows 侧独立运行所有验证。

### 6. Codex CLI 外层进程可能不退出

Codex 完成完整分析并输出 `PASS` 后，CLI 外层进程可能长时间不退出。

**教训**：确认分析已完成（verdict 已输出、git status 未变、diff 哈希匹配）后可以安全终止；用 `codex exec resume --last --output-last-message` 恢复会话获取干净 verdict。

## 六、最终交付物

| 产物 | 路径 | SHA-256 |
|---|---|---|
| 最终 EXE（V4.4） | `D:\NoWr-Translate-v1-Windows\NoWr-Translate-user-only-prompt-v4.4.exe` | `9eaa42f2a24516ec85bf6b21117981a3d83c40f84a025b8ebd799e3694592145` |
| 归档 EXE | `D:\hermes\workspace\projects\nowr-translate-v1\releases\NoWr-Translate-user-only-prompt-v4.4-candidate.exe` | 同上 |
| 活跃源码 | `D:\NoWr-Translate-v1-Windows\NoWr-Translate-v1-Source\nowr_translate.py` | — |
| 归档源码 | `D:\hermes\workspace\projects\nowr-translate-v1\code\nowr_translate.py` | — |
| 审查记录 | `D:\hermes\workspace\projects\nowr-translate-v1\reviews\` | — |
| 问题日志 | `D:\hermes\workspace\projects\nowr-translate-v1\ISSUES.md` | — |

## 七、待办

- Issue #3（OPEN）：用户用 V4.4 EXE 确认实际启动路径，并用 llama-server 日志核对 A→E 提示词是否真正到达服务器
- 用户手动验收：在新 EXE 中粘贴提示词，用真实选中文本测试翻译质量
