# 问题日志

| # | 日期 | 现象 | 原因 | 解决 | 状态 |
|---:|---|---|---|---|---|
| 1 | 2026-08-18 | MiLMMT 在 NoWr-Translate 中出现空返回、上一段串入下一段；同一模型直连 `/completion` 正常。 | 程序固定调用 `/v1/chat/completions`，使用 system/user messages；MiLMMT 的 chat template 会把 message content 直接拼接，和官方 raw completion 调用路径不一致。 | 增加按配置选择 `completions` 或 `chat_completions` 的请求模式；Completions 使用官方 raw translation prompt，保留 Hy-MT2 的 Chat 模式能力；单词本请求临时保留 Chat 词典提示词；完成静态、自检、HTTP、构建和候选 EXE 验证。 | CLOSED |
| 2 | 2026-08-18 | 实际运行中自定义系统提示词看似没有生效。 | 当前活动配置是 `MiLMMT-46-12B-Local` + `api_mode=completions`；旧版 `build_completion_payload()` 只发送固定 raw 模板，不读取 `config["prompt"]`。另发现 Chat 配置中的部分提示词含字面量 `\\n`，旧版未转换为真实换行。 | 按用户确认改为 user-only prompt policy：默认提示词为空；Chat/Completions 共用用户提示词构建结果；支持 `{text}`/`{target_language}` 与字面换行归一化；移除官方模板、system/强化/词典/连接探针等内置模型提示词；完成自检、HTTP、构建和候选 EXE 验证。 | CLOSED |
| 3 | 2026-08-18 | 用户依次更换提示词 A/B/C/D/E 后，主观上认为后续结果仍像 B，怀疑内部固定提示词或缓存。 | 当前 V4.3 代码每次请求重新读取配置并构建 prompt；本地 HTTP 轮换测试实际捕获 A/B/C/D/E 五个不同 payload，未发现进程内 prompt cache。现场仍有旧版 `NoWr-Translate-v1.exe`、旧 API-mode 候选 EXE 与新版 user-only EXE 并存，实际运行的 EXE 路径尚需确认；模型输出相似也不能替代 HTTP 请求证据。 | 已完成代码级根因排查；新版 EXE 已生成。待用户确认实际启动路径并用真实服务日志/请求抓包核对 A-E payload。 | OPEN |
| 4 | 2026-08-18 | 连接测试返回合法 JSON，但 `choices[0].text` 为空，程序误报“接口响应格式不兼容”。 | 连接测试使用用户提示词和空选中文本；MiLMMT 返回 `finish_reason=stop`、`completion_tokens=1`、空文本。普通翻译的严格空结果校验被错误用于连接测试。 | 增加仅连接测试使用的 `allow_empty_response=True`；普通翻译仍严格拒绝空结果；成功提示区分“HTTP 已建立、模型未生成文本”。 | CLOSED |
