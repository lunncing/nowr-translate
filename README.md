# NoWr-Translate v1

面向 Windows 的本地 AI 划词翻译器，支持 OpenAI 兼容接口、托盘驻留、多模型配置、可自定义翻译/退出快捷键和可导出的单词本。

## 从源码运行

要求：Windows 10/11、Python 3.10+。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python nowr_translate.py
```

程序运行后会在源码/可执行文件同目录创建 `config.json`、`WordBook/` 和 `exports/`。这些目录可能包含API凭据和个人词汇，已被 `.gitignore` 排除，切勿提交。

## 构建

```powershell
.\build.ps1
```

构建脚本使用PyInstaller生成 `dist\NoWr-Translate.exe`。仓库只保存源码，不提交EXE或构建目录。

## 多模型配置

“模型连接”卡片顶部提供配置方案选择器。选择框可以完整显示 `Hy-MT2-Desktop`、`Hy-MT2-Laptop` 等较长名称，每个方案独立保存：

- API 地址、API Key、模型名称、API 模式和目标语言
- 用户提示词
- Temperature 和 Top-P
- “开启思考”开关（默认开启，按方案独立保存）

可以新增、重命名、删除和切换配置。切换时当前方案会自动保存，不需要重复输入不同服务的地址。

## 划词翻译与快捷键

- 自定义翻译快捷键，默认 `Alt+D`
- 可自定义单词本快捷键，默认 `Alt+C`；用于将当前英文选词翻译为简体中文并加入单词本
- `Ctrl+Alt+M`：恢复主窗口
- 可自定义退出程序快捷键，默认 `Alt+Esc`；主界面会显示当前组合
- `Esc`：关闭翻译浮窗

程序通过 Windows 全局热键注册消费 Alt 组合键。没有选中文本时只在鼠标附近短暂闪烁红色提示，不调用系统通知或声音。

取词使用 Acrobat 的复制能力读取 Unicode 文本。纯扫描 PDF 需要先在 Acrobat 执行“扫描和 OCR → 识别文本”。

## 翻译浮窗

- 每次出现时固定在主屏幕可用区域的右下角，自动避开任务栏。
- 鼠标点击浮窗之外的文章、桌面或其他窗口时，浮窗自动关闭；点击浮窗内部及模型下拉列表不会误关闭。坐标判断使用 Qt 的 DPI 感知全局坐标，适配高缩放屏幕。
- 可以拖动顶部标题栏改变当前浮窗位置。
- 可以拖动四边或四角改变大小；宽高会保存，新浮窗仍重新停靠到右下角。
- 浮窗内可以选择模型配置，并显示当前实际模型名称和配置方案。
- 切换模型后自动对当前原文重新翻译；进行中的旧请求不会覆盖新模型结果。
- 原文与译文分别提供 9–24 pt 字号选择，使用微软雅黑 UI、完整 Hinting 与抗锯齿渲染。
- 两个字号选择框宽 96 px，可完整显示 `10 pt`、`12 pt`、`24 pt` 等两位数字，不再省略为 `1...pt`。
- 原文框采用紧凑高度，译文框获得更大的可视空间并使用完整边框、圆角和内边距。

取词不再固定等待单一延迟：复制后每 30 ms 检查一次剪贴板，成功时立即继续，最晚约 390 ms 停止。该轮询每次最多一个、次数有上限，并与 20 ms 全局输入监听共用主线程定时器。

## 开机自启动

启用“开机后自动在后台运行”并保存设置后，程序会创建当前用户的 Windows 登录任务。登录 Windows 时使用 `--autostart` 参数启动，不显示主界面，只在任务栏通知区域保留托盘图标；手动双击 EXE 时仍正常显示主界面。

## 单词本

单词本保存在程序根目录的 `WordBook` 文件夹中。每个 CSV 最多存储 500 个不同单词，超出后依次创建：

- `WordBook/wordbook_001.csv`
- `WordBook/wordbook_002.csv`
- `WordBook/wordbook_003.csv`

CSV 使用 UTF-8 BOM，Excel 可直接打开。字段包括：

- 英文单词
- 简体中文翻译
- 添加次数
- 首次添加时间
- 最近添加时间

同一单词每加入一次，计数增加 1。例如在两篇文献中合计加入三次 `acetone`，其计数为 3；重复加入不会额外占用一个“不同单词”名额。

已有单词再次加入时不会调用模型，也不会覆盖当前译文，只增加计数并更新最近添加时间。这样手工修正过的专业译名会永久保留，除非再次在单词本中主动编辑。

单词本界面支持：

- 同时搜索英文和中文
- 编辑英文原文与简体中文翻译；修改为已有单词时自动合并计数
- 按 A-Z、数字与其他首字符筛选
- 按今天、最近 7 天、最近 30 天和今年筛选
- 按最近/最早添加、首字母、计数升降序排序
- 复制和批量删除当前选择
- 将当前筛选结果导出为 PDF、XLSX 或 CSV，默认 PDF

## 数据位置

应用产生的数据默认全部放在程序根目录：

- `config.json`：模型方案和应用设置
- `WordBook/`：分片 CSV 单词本
- `exports/`：默认导出目录
- `assets/`：应用图标资源

首次运行 v1 时会只读旧版根目录 `wordbook.csv`、`wordbook.json`，或 `%APPDATA%\NoWr-Translate` / `%APPDATA%\LingoLens` 中的旧数据，并迁移到 `WordBook`；之后不再向 AppData 写入应用数据。

## 管理员启动

正式版 EXE 默认请求管理员权限，以提高全局快捷键与 Acrobat 取词在不同权限级别窗口中的可靠性。通过 `build.ps1` 构建时也会写入 UAC 管理员清单。

## API 模式

“模型连接”卡片中的 `API 模式` 下拉框按模型配置独立保存，切换配置时自动加载和保存。旧版 `config.json` 没有该字段，或字段值无效时，都会按 `Chat Completions` 处理，不会丢失其他配置。

“提示词与采样参数”中的“开启思考”开关同样按模型配置独立保存。旧配置缺少该字段时按开启处理；该开关只控制请求参数，不会改变用户提示词或插入模型控制文本。

两种模式都遵守同一条用户唯一提示词策略：程序不内置任何默认翻译提示词、system 提示词、强化要求、词典提示词或官方翻译模板。默认提示词为空，实际发送内容完全来自用户在“提示词与采样参数”中填写的内容。Chat Completions 与 Completions 的差别只在于 HTTP 传输形状。

### Chat Completions（/chat/completions）

- 请求地址为 `{api_base}/chat/completions`。
- “开启思考”保持默认或开启时，请求不会增加任何思考控制字段；载荷包含一条 `role: "user"` 消息，其 `content` 即 `build_user_prompt(config, text)` 的输出，另有 `model`、配置的 `temperature`/`top_p` 和 `stream: false`，继续跟随模型与服务默认行为。
- 关闭“开启思考”时，在上述载荷顶层增加 `reasoning_effort: "none"` 和 `chat_template_kwargs: {"enable_thinking": false}`，用于兼容不同的 OpenAI-compatible 服务实现。
- 服务端可能忽略或拒绝其不支持的扩展参数；软件只能按配置发送参数，不能保证后端实际关闭思考。
- 不创建 `system` 消息，也不创建第二条强化消息。
- 返回结果读取 `choices[0].message.content`。

### Completions（/completions）

- 请求地址为 `{api_base}/completions`，不会调用 `/chat/completions`。
- 载荷只包含 `model`、`prompt`、`temperature: 0.0`、`top_k: 1`、`max_tokens: 512` 和 `stream: false`，没有 `messages`、`system` 或停止序列；“开启思考”无论开启还是关闭都不影响该六字段载荷。
- `prompt` 与 Chat Completions 模式那一条 user 消息使用完全相同的 `build_user_prompt(config, text)` 结果；提示词留空时，`prompt` 就是当前选中文本本身。
- 程序不会自动生成 `Translate this from ...` 官方模板或任何其他提示文本。
- 返回结果读取 `choices[0].text`。

### 用户提示词规则

- 新配置或缺少 `prompt` 字段的旧配置，提示词编辑器均为空白；已有的用户提示词内容不会被程序改写或删除。
- 用户负责填写完整提示词。可用 `{text}` 插入当前选中文本，`{target_language}` 插入目标语言；留空则只发送原文。
- 用户提示词中的字面 `\r\n`、`\n`、`\r` 会转换为真实换行；选中文本本身不会被转义解码。
- 非空提示词若没有 `{text}`，程序会在真实换行后附加当前选中文本，避免原文被静默丢弃。
- `Alt+C` 加入单词本时使用同一份用户提示词，只复制当前配置发起请求；程序不注入词典提示词，也不修改保存的配置。

连接测试只验证 HTTP 传输链路：它使用当前用户提示词并传入空选中文本，程序不内置任何探测语句。当用户提示词没有可插入的源文本时，模型可能只返回空文本，此时仍视为连接成功，成功弹窗会显示“HTTP 请求成功；模型未生成文本（连接已建立）”；要验证实际提示词质量，请选中一句真实文本后翻译。普通翻译仍把空译文视为响应格式错误，只有连接测试放宽这一判断。成功弹窗仍会显示当前 API 模式实际使用的 `/chat/completions` 或 `/completions` 地址。

## 本地模型示例

Ollama：

- API 地址：`http://127.0.0.1:11434/v1`
- 模型：例如 `qwen2.5:7b`
- API Key：通常留空

兼容提示：如果 Ollama 地址填写为 `http://127.0.0.1:11434`（没有 `/v1`），两种 API 模式都会自动补全为 `http://127.0.0.1:11434/v1` 后再追加 `/chat/completions` 或 `/completions`。

LM Studio：

- API 地址：`http://127.0.0.1:1234/v1`
- 模型：填写当前加载的模型标识
- API Key：通常留空
- 其 OpenAI-compatible `/v1/chat/completions` 是否真正执行“开启思考”开关，取决于 LM Studio 版本与当前模型模板；本软件只能发送上述参数，无法保证服务端关闭思考，不支持的版本也可能忽略或拒绝扩展参数。

MiLMMT（OpenAI Completions）：

- API 地址：例如 `http://<server-ip>:12349/v1`
- API 模式：`Completions（/completions）`
- 模型：填写 MiLMMT 模型标识
- 说明：与 Chat Completions 使用同一份用户填写的提示词；留空时只发送选中原文，程序不会自动生成官方三行模板。

## 提示词生效方式

- 软件构建的默认提示词为空；所有模型提示词只能来自用户输入。
- 提示词按模型配置独立保存，切换配置时同步切换；缺失字段归一化为空字符串，已有非空用户提示词保持不变。
- Chat Completions 将用户提示词作为唯一 `user` 消息发送；Completions 将同一结果作为唯一 `prompt` 发送，两种模式都不添加 system 提示词或官方模板。
- `{target_language}` 会在发送前替换为当前目标语言；`{text}` 会替换为当前选中文本。
- 单词本请求不添加任何隐藏词典提示词，直接沿用当前用户提示词；普通翻译与单词本都不合成内置指令。

## 许可证

本版本中 NoWr 自有的程序和文档采用 [MIT + No Capture License（MITNC-1.1）](LICENSE)。其中 NC 指 No Capture，并非禁止商用。具体授权范围及例外以许可全文为准。此前按 MIT 发布的版本保留原许可。

分发源码或可执行文件时请随附完整 `LICENSE`。PySide6、Qt、Shiboken、PyInstaller 和其他第三方组件的许可与再分发要求不变。
