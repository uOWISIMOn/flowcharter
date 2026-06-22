# Flowcharter

Flowcharter 是一个把源码转换为可编辑 draw.io 流程图的工具。

它采用三段式架构：确定性预处理层先为每行代码添加复合标记，LLM / Code Agent 再理解业务语义并生成结构化 CSV，最后由规则层把 CSV 转换为 draw.io XML。这样可以减少 Agent 重复识别语法所需的算力，同时让最终图形保持稳定、可复现、可审查。

## GitHub 下载后的四步上手

这个仓库不是一套假定所有人审美相同的固定模板，而是一个**需要用你的案例初始化风格的 Agent 工作区**。可以交给 Codex、Claude、Gemini、Copilot 或其他能够读写本地文件并运行命令的 AI Agent。`AGENTS.md` 是统一契约，仓库也提供了 Claude、Gemini 和 GitHub Copilot 的入口指引。

### 1. 放入一对你认可的资料

在 `sample/` 中放入至少一对 code 和 flowchart。推荐同目录、同主文件名：

```text
sample/user_style/my_device.c
sample/user_style/my_device.drawio
```

参考流程图必须是你希望 Agent 学习的风格。更详细的命名方式见 [`sample/README.md`](sample/README.md)。

### 2. 让 AI Agent 初始化这个文件夹

在 AI Agent 中打开仓库目录，然后直接发送：

```text
你负责初始化这里的 Flowcharter Agent。请完整阅读 AGENTS.md，
按照 prompts/INITIALIZE_STYLE.md 分析 sample 中的 code/flowchart 参考对，
把我的风格沉淀到 style profile、CSV 生成规则、配置和必要的生成代码中。
不要覆盖参考文件；请生成候选结果、完成校验，并在真正完成后标记 initialized。
```

完整版可复制提示词见 [`prompts/INITIALIZE_STYLE.md`](prompts/INITIALIZE_STYLE.md)。Agent 会在保持当前 code→标签→CSV→drawio 框架的前提下，根据你的案例调整规则。

### 3. 确认初始化完成

```bash
python src/main.py agent-status --require-ready
```

看到 `agent ready: yes` 才表示：至少存在一对可发现的参考资料，且 Agent 已完成规则修改和验证。初次下载时 profile 有意保持 `pending`。

### 4. 放入新代码并要求生成

例如加入 `sample/new_device.c`，然后发送：

```text
请按照 AGENTS.md 和已经初始化的 style/STYLE_PROFILE.md，
把 sample/new_device.c 生成流程图。请审阅中间 CSV，完成校验，
并把全部结果放到 output/new_device/。
```

完整版提示词见 [`prompts/GENERATE_FLOWCHART.md`](prompts/GENERATE_FLOWCHART.md)。最终文件位于：

```text
output/new_device/result.drawio
```

此后如果你提供新的参考对并要求重新学习，Agent 会继续修订 profile 和长期规则，而不是只调整一次输出。

## 核心工作流

```text
C 源码 + 你的表达习惯 + 参考流程图
                  │
                  ▼
          确定性代码预处理层
  逐行识别注释、定义、调用、赋值、分支、循环等
                  │
                  ▼
       source_tags.csv（允许一行多个标记）
                  │
                  ▼
        LLM / Code Agent 语义层
  理解代码、决定信息粒度、生成或修订 CSV
                  │
                  ▼
  语义层输出：input/*.csv（或指定分组目录）
                  │
                  ▼
           Flowcharter 规则层
  校验数据、计算布局、创建节点和连线、写入 XML
                  │
                  ▼
  规则层输出：output/<分组>/result.drawio
             output/<分组>/debug_layout.csv
```

这三层有意分开：

- **代码预处理层**负责低成本、可重复的语法识别，为每行提供复合标签、函数上下文、定义名称、调用函数和赋值目标。
- **LLM / Code Agent 层**负责处理“这段代码在做什么”“哪些语句应该合并”“节点应该怎样描述”等带语义和个人偏好的问题。
- **规则层**负责节点尺寸、分支方向、间距、连线和 XML 结构，保证同一份 CSV 与配置可以稳定生成同一种图。
- **CSV 是两层之间的契约**。它可以人工检查、用 Git 比较，也可以在不重新分析源码的情况下直接修改。

LLM 并不是本项目的运行时依赖。推荐在 Codex 等 Code Agent 中与项目协作，由 Agent 读取源码、维护 CSV 和规则；仓库自带的 `from-c` 命令则提供一个不依赖 LLM 的启发式转换基线。

## 输入、输出及所在层

| 所在层 | 文件组 | 默认位置 | 作用 |
| --- | --- | --- | --- |
| 源码层 | 参考对与新 C 源码 | `sample/` | 用户提供的只读风格资料及等待转换的新代码 |
| 确定性预处理层输出 | 逐行源码标记 | `input/source_tags.csv` | 供 Agent 使用的复合语法标签和上下文，不是规则层必需输入 |
| LLM / Code Agent 语义层输出 | 宏定义 | `input/macros.csv` | 宏定义、常量值及其含义 |
| LLM / Code Agent 语义层输出 | 结构体 | `input/structs.csv` | 结构体、成员和职责说明 |
| LLM / Code Agent 语义层输出 | 函数信息 | `input/functions.csv` | 函数简介、参数、返回值和初始位置 |
| LLM / Code Agent 语义层输出 | 流程节点 | `input/flows.csv` | 节点所属函数、类型、条件和分支文本 |
| 规则配置层 | 默认布局与样式 | `config/layout.yaml` | 页面、节点、字体、颜色和间距；默认不绘制函数详情 |
| 规则配置层 | 旧版布局与样式 | `config/layout_legacy.yaml` | 保留原函数详情框和概要页的兼容配置 |
| Flowcharter 规则层输出 | 最终流程图 | `output/result.drawio` | 可在 draw.io / diagrams.net 中继续编辑的原生 XML 图 |
| Flowcharter 规则层输出 | 布局调试数据 | `output/debug_layout.csv` | 主要对象的页面、坐标、尺寸及来源 |

`source_tags.csv` 是预处理层的输出、Agent 的输入；其余四份 `input/*.csv` 是 **LLM / Code Agent 层的输出**，同时也是 **Flowcharter 规则层的输入**。`result.drawio` 和 `debug_layout.csv` 才是规则层的最终输出。

### 逐行预处理标记

`source_tags.csv` 每行对应一行源码，主要字段包括：

- `tags`：用 `|` 分隔的复合标签，如 `変数定義|初期化|代入処理`。
- `context` / `function`：该行位于全局、结构体还是某个函数中。
- `code` / `comment`：分离后的代码和注释。
- `defined_names`：该行定义的宏、类型、函数或变量。
- `called_functions`：该行调用的函数。
- `assignment_targets`：该行被赋值的对象。
- `brace_depth`：进入该行前的花括号层级。

常用标签包括 `コメント`、`マクロ定義`、`構造体定義`、`関数定義行`、`変数定義`、`配列定義`、`初期化`、`代入処理`、`関数呼び出し`、`条件分岐`、`forループ`、`whileループ` 和 `return`。同一行可以同时属于多个类别，例如 `int a = 1;` 会标记为 `変数定義|初期化|代入処理`。

### 输出分组

默认命令只维护一组当前数据：中间 CSV 放在 `input/`，最终文件放在 `output/`。需要同时保存多个源码、项目或版本的结果时，建议使用 `output/<分组名>/`，让一组转换的 CSV、流程图和调试数据放在一起：

```text
output/
├── sensor_v0.2.0/
│   ├── macros.csv            LLM / Code Agent 层输出
│   ├── source_tags.csv       预处理层输出 / Agent 输入
│   ├── structs.csv           LLM / Code Agent 层输出
│   ├── functions.csv         LLM / Code Agent 层输出
│   ├── flows.csv             LLM / Code Agent 层输出
│   ├── result.drawio         规则层最终输出
│   └── debug_layout.csv      规则层调试输出
└── LCD_v0.1.0/
    └── ...
```

分组名建议使用源码名、模块名或版本号。通过 `--input` 指定该组 CSV 所在目录，通过 `--output` 指定同组的 `.drawio` 文件：

```bash
python src/main.py from-c sample/sensor_v0.2.0.c \
  --input output/sensor_v0.2.0 \
  --output output/sensor_v0.2.0/result.drawio
```

`debug_layout.csv` 会自动写到 `result.drawio` 所在的同一分组目录。

### `.drawio` 内部的页面分组

一个 `result.drawio` 文件内部还会按内容分为多个页面：

- **外部信息页**：集中放置宏定义表和结构体定义表。
- **函数页**：`functions.csv` 中的每个函数各占一页，默认只显示该函数流程。

默认配置不生成总览页，也不绘制函数详情；`functions.csv` 仍用于函数分页和流程归属。历史配置 `config/layout_legacy.yaml` 可以回看此前包含总览页和函数详情框的效果。

因此，“输出分组”有两级：文件系统用 `output/<分组名>/` 隔离不同转换任务，单个 `.drawio` 内再按外部信息和函数拆分页面。

常用流程节点包括 `start`、`process`、`predefined_process`、`if_check`、`if_return`、`for_start`、`for_end`、`while_start`、`while_end` 和 `end`。更完整的转换约定见 [`docs/CSV_GENERATION_RULES.md`](docs/CSV_GENERATION_RULES.md)。

## 命令行基线

项目需要 Python 3.10 或更高版本，没有必须安装的第三方依赖。

以下命令是确定性工具和启发式转换基线，通常由 AI Agent 在初始化或生成任务中调用。`from-c` 能生成候选 CSV，但不能替代 Agent 对源码语义和用户风格的审阅。

查看 Agent 初始化状态与自动发现或登记的参考对：

```bash
python src/main.py agent-status
```

只执行逐行标记，不生成流程图：

```bash
python src/main.py preprocess sample/sensor_v0.2.0.c \
  --output output/sensor_v0.2.0/source_tags.csv
```

直接把样例 C 文件转换成 CSV，并生成流程图；`from-c` 会自动先执行预处理：

```bash
python src/main.py from-c sample/sensor_v0.2.0.c
```

只生成 CSV，留给自己或 Code Agent 修改：

```bash
python src/main.py from-c sample/sensor_v0.2.0.c --no-build
```

修改 CSV 或布局配置后，先校验再生成：

```bash
python src/main.py validate
python src/main.py build
```

默认配置不生成“概要”页，第一页为“外部情報”，后续每个函数各占一页。`functions.csv` 仍作为函数分页、流程归属和后续详情设计的数据类型保留，但当前生成步骤不会绘制函数详情框，也不会为详情表格预留动态高度。未来提供新的参考案例后，再据此重新设计并启用函数详情。

需要恢复此前的函数详情框和“概要”页时使用旧版配置：

```bash
python src/main.py build \
  --config config/layout_legacy.yaml \
  --input input \
  --output output/result_legacy.drawio
```

也可以指定其他目录和输出文件：

```bash
python src/main.py build \
  --config config/layout.yaml \
  --input input \
  --output output/result.drawio
```

## 用 Code Agent 塑造自己的转换方式

最有效的协作方式不是只说“帮我生成流程图”，而是把你的判断标准逐步告诉 Agent。每轮反馈都可以沉淀到 CSV、布局配置或生成器代码中，最终形成一套属于你的 code-to-flowchart 风格。

对于较大的源码，先运行 `preprocess`，让 Agent 优先按 `context`、`tags`、`called_functions` 和 `assignment_targets` 筛选 `source_tags.csv`，只在需要理解具体语义时回看对应的 `raw` 行。这样无需让模型反复从整份源码重新识别基础语法。

### 1. 先定义语义粒度

告诉 Agent 你希望图中保留什么、合并什么。例如：

- 变量定义是否单独成节点，还是合并成“初始化”。
- 函数调用显示原始代码，还是显示“函数名 + 用途 + 返回值去向”。
- 连续赋值、日志输出和错误清理是否合并。
- `if` 的异常分支是否固定放在右侧，正常流程是否向下。
- 循环体按每条语句展开，还是只保留业务步骤。
- 宏、结构体和外部函数应显示在哪个页面。
- 节点文本使用中文、日文、英文，还是保留代码原文。

首次转换时可以直接这样说：

```text
请分析 sample/xxx.c，并为 Flowcharter 生成 input 下的四个 CSV。

转换要求：
1. 不要逐行翻译代码，连续的变量初始化合并为一个 process。
2. 外部函数调用使用 predefined_process，写清函数用途和返回值保存位置。
3. 错误判断使用 if_return，异常分支向右，正常流程向下。
4. 循环只保留初始化、判断、核心业务和结束四个层次。
5. 节点说明使用中文，变量名和函数名保留原文。

生成后运行 validate 和 build，并根据报错修正 CSV。
```

### 2. 再定义视觉风格

可以提供一张截图、一个参考 `.drawio` 文件，或者直接描述视觉规则：

```text
请让生成结果接近 sample/参考图.drawio 的风格：
- 页面从左到右排列函数，每个函数单独一页；
- 主流程纵向，错误返回分支放在右侧；
- process 宽 180、高 70，节点间距 32；
- 判断节点使用白底黑线，外部函数使用浅灰底；
- 字体使用 Arial，正文 12，标题 16；
- 连线保持正交，回流使用虚线。

优先修改 config/layout.yaml；只有现有配置无法表达时才修改 src 下的生成器。
```

视觉反馈越具体，Agent 越容易把一次修改变成长期规则。相比“图有点乱”，更适合说：“`if_return` 的右分支与下一个主流程节点重叠，请把右移距离增加 80，并保持所有函数一致。”

### 3. 把反馈沉淀为规则

不同类型的要求应放在不同位置：

| 想改变的内容 | 应修改的位置 |
| --- | --- |
| 某次转换的节点文字、顺序或类型 | `input/*.csv` |
| 长期的源码理解、合并和命名规则 | `docs/CSV_GENERATION_RULES.md`，必要时修改 `src/c_source_to_csv.py` |
| 字体、颜色、尺寸、间距和页面参数 | `config/layout.yaml`；旧版风格见 `config/layout_legacy.yaml` |
| 新节点形状、新连线逻辑或新布局算法 | `src/` 下对应生成模块 |
| 定位重叠、越界或来源错误 | `output/debug_layout.csv` |

建议每轮都要求 Agent：先说明准备修改哪一层，再执行 `validate` 和 `build`，最后总结哪些偏好已经成为可复用规则。

### 4. 用结果继续校准

在 draw.io 中打开 `output/result.drawio` 后，可以把截图或具体问题继续交给 Agent：

```text
这次结果的语义基本正确，但请继续调整：
1. main 函数的前三个初始化节点合并为一个节点；
2. 所有资源释放动作统一命名为“释放资源”；
3. return 分支再向右移动 60；
4. 不要只修改本次 CSV，把第 1、2 条写入长期生成规则。

修改后重新校验并生成 result.drawio。
```

经过几轮这样的交流，Code Agent 学到的不是一个临时模板，而是这套仓库中可追踪、可复用的转换规范。换一份源码时，只需说明它与既有规则的差异即可。

## GitHub 发布前检查

- 确认 `sample/` 中没有不适合公开的源码、姓名、设备信息或参考图；模板自带样例不会被当作下载者风格自动初始化。
- `sample/`、`input/`、`output/` 的实际内容默认被 Git 忽略；只保留 sample 说明、空的配对示例和 input 目录骨架。不要使用 `git add -f` 强行提交用户资料。
- 作为公共模板发布时，让 `style/STYLE_PROFILE.md` 保持 `status: pending`。
- `output/` 已被 Git 忽略，不需要上传生成物。
- 根据你的开源方式自行选择并添加许可证；仓库不会擅自替你决定许可证。
- 推送前运行 `python src/main.py agent-status`、`python src/main.py validate` 和 `python src/main.py build`。

## 项目结构

```text
AGENTS.md              任意 AI Agent 接管仓库时必须遵循的工作契约
config/layout.yaml      默认风格：不绘制函数详情、不生成概要页
config/layout_legacy.yaml 旧版风格：原函数详情框、保留概要页
docs/                   转换规则、规格和开发记录
input/                  预处理标记及 Agent 与规则层之间的 CSV
output/                 生成的 draw.io 和调试数据
prompts/                可直接复制的初始化与生成提示词
sample/                 用户参考对、新代码及配对说明
style/STYLE_PROFILE.md  用户风格状态和初始化结论
src/agent_workspace.py  初始化状态与参考对检查
src/code_preprocessor.py  确定性的 C 源码逐行复合标记器
src/c_source_to_csv.py  内置的启发式 C → CSV 转换器
src/main.py             preprocess / validate / build / from-c 命令入口
src/                    XML、布局、表格、节点和校验模块
```

Flowcharter 的目标不是让 LLM 直接输出一大段难以维护的 XML，而是让 LLM 专注理解代码，让规则层专注稳定绘图。你与 Code Agent 的每一次有效交流，都可以成为下一次转换自动遵循的规则。
