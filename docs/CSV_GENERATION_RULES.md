# CSV 生成规则

本文档记录 `python src/main.py from-c <source.c>` 从 C 源码生成 `input/*.csv` 的规则，后续优化和测试应以这些规则为基准。

GitHub 下载者应先用自己的 code/flowchart 参考对初始化 `style/STYLE_PROFILE.md`。Profile 记录用户案例中观察到的偏好；确认具有长期复用价值的语义规则再沉淀到本文档。单次案例特有内容只能修改对应输出组 CSV，不能直接扩大为全局规则。

## 输出 CSV

`from-c` 会生成：

- `source_tags.csv`: 确定性预处理层生成的逐行复合标记，供 Agent 判断源码结构。
- `macros.csv`: `#define` 宏定义。
- `structs.csv`: `typedef struct` 的结构体信息。
- `functions.csv`: 函数概要、引数、戻り値、初始位置。
- `flows.csv`: 每个函数内部的流程节点。

其中 `source_tags.csv` 是预处理层输出，不是 `build` 的必需输入；另外四份 CSV 是语义层输出和规则层输入。

## source_tags.csv

可单独运行预处理：

```bash
python src/main.py preprocess <source.c> --output <group>/source_tags.csv
```

`from-c` 也会在生成其他 CSV 前自动执行同一预处理。文件每一行严格对应一行源码，字段如下：

| 字段 | 说明 |
| --- | --- |
| `line_no` | 原始源码行号。 |
| `tags` | 使用 `|` 分隔的复合标签。 |
| `context` | `global`、`struct:<name>` 或 `function:<name>`。 |
| `function` | 当前所属函数；不在函数内时为空。 |
| `brace_depth` | 进入当前行之前的花括号深度。 |
| `code` | 去除注释后的代码。 |
| `comment` | 从该行分离出的注释。 |
| `defined_names` | 当前行定义的宏、函数、变量等名称。 |
| `called_functions` | 当前行调用的函数名称。 |
| `assignment_targets` | 当前行被赋值的对象。 |
| `raw` | 未改写的原始行。 |

主要标签包括：

- 文件与声明：`コメント`、`プリプロセッサ`、`インクルード`、`マクロ定義`、`型定義`、`構造体定義`、`構造体メンバ定義`、`関数プロトタイプ`、`関数定義行`。
- 数据处理：`変数定義`、`配列定義`、`初期化`、`代入処理`、`関数呼び出し`、`インクリメント・デクリメント`。
- 控制结构：`条件分岐`、`else`、`switch`、`case`、`forループ`、`whileループ`、`doループ`、`return`、`break`、`continue`、`goto`。
- 结构辅助：`ブロック開始`、`ブロック終了`、`空行`、`その他処理`。

标签可以复合，不能为了只保留一个“主标签”而丢失同一行的其他事实。例如：

```c
int a = 1;
```

至少应得到：

```text
変数定義|初期化|代入処理
```

预处理层只做低成本、确定性的语法和上下文标记，不直接决定流程图节点的合并、文案或视觉样式。Agent 应优先读取 `source_tags.csv` 定位相关代码，再按本文件后续语义规则生成 `macros.csv`、`structs.csv`、`functions.csv` 和 `flows.csv`。

## macros.csv

解析 `#define NAME VALUE /* comment */`。

- `name`: 宏名。
- `value`: 宏值。
- `meaning`: 行尾注释；没有注释时使用当前宏分组。
- `section`: 当前注释分组。

## structs.csv

解析 `typedef struct { ... } ST_NAME;`。

- 每个成员变量输出一行。
- 注释掉的成员不输出。
- `struct`: 结构体名。
- `role`: 根据结构体名推断用途。
- `member_type`: 成员型。
- `member_name`: 成员名。
- `member_role`: 根据变量名推断用途。

## functions.csv

解析函数定义和函数前的块注释。

- `function`: 函数名。
- `title`: 默认等于函数名。
- `brief`: `@brief` 内容；缺失时用函数名生成默认说明。
- `param`: `@param` 或函数签名中的引数，一行一个，格式为 `型 名称<TAB>説明`。
- `retval`: `@retval` 内容。
- `x`, `y`: 初始位置。启用概要页时，布局会根据函数宽度自动重排；默认配置仅生成外部信息页和各函数独立页。

`functions.csv` 数据类型必须继续保留，用于函数分页、流程归属和未来的函数详情设计。默认配置当前不执行函数详情绘制，也不为详情表格预留动态高度；待提供新的参考案例后，再根据案例重新制定详情结构和样式。`config/layout_legacy.yaml` 仅用于回看此前的详情框和概要页。

## flows.csv 节点类型

基础节点：

- `start`: 関数開始。
- `process`: 普通处理、变量定义、计算式。
- `predefined_process`: 定義済み処理。所有函数调用，包括库函数和外部函数，都应使用此类型。
- `if_return`: 条件成立时执行右侧返回处理，条件不成立时继续主流程。
- `if_check`: 普通 if 分岐。
- `if_yes_process`, `if_no_process`: 普通 if 的分支处理。
- `if_yes_predefined_process`, `if_no_predefined_process`: 普通 if 分支中的函数调用处理。
- `for_start`, `for_end`: for 循环开始/结束。
- `while_start`, `while_end`: while 循环开始/结束。
- `end`: 関数終了。

### main 函数的阶段结构

`from-c` 会在 `main` 流程中插入 `type=title` 的结构标记，并用 `宣言`、`初期化`、`主要操作`、`終了操作` 区分阶段。这些标记只供布局引擎分组、分栏和计算间距使用：

- 标记保留在 `flows.csv` 和 `debug_layout.csv` 中。
- `result.drawio` 不显示阶段标题文字或标题节点。
- 标记在布局中的宽高均为 `0`，不占用 `title_gap`；分栏入口连接器与首个可见节点只保留正常连接间距。
- 构建时不得提前删除标记，否则会丢失按阶段组织流程的结构。

`終了操作` 从首个“进程结束准备”节点开始，而不是固定从 `end` 节点或主循环之后开始。判定顺序如下：

1. 首次出现关闭、停止、断开、释放或清理资源的函数调用时，在该节点之前插入 `終了操作` 标记。函数名包括 `close`、`stop`、`shutdown`、`disconnect`、`release`、`free`、`destroy`、`deinit`、`cleanup` 及这些词作为前缀或后缀的命名。
2. 节点说明明确包含“接続を終了”“接続終了”“リソースを解放”“後始末”“クリーンアップ”等含义时，也视为终了准备。
3. 如果没有上述清理节点，则从显式 `return` 开始进入 `終了操作`；没有 `return` 时才在 `end` 前建立标记。
4. 一旦进入 `終了操作`，后续复位、剩余资源释放、`return` 和 `end` 都保持在该阶段，不再切回其他阶段。

例如 LCD 的以下节点是终了处理的起点：

```text
i2c_closeを実行し
BMP180とのI2C接続を終了する
i2c接続終了
```

因此 `終了操作` 结构标记应插入在 `i2c_close` 节点之前，后续 `gpio_write`、`pigpio_stop` 和 `return` 同属终了处理。阶段标题本身仍不显示在 `.drawio` 中。

## 函数调用规则

任意语句中如果检测到函数调用，应标记为 `predefined_process`，例如：

- `printf(...)`
- `sprintf(...)`
- `i2c_write_byte_data(...)`
- `time_sleep(...)`
- `lcd_write(...)`
- 用户自定义函数调用

调用框体文本应包含：

1. 调用的函数名。
2. 简短日语说明该函数做了什么。
3. 如果有返回值赋值，说明结果保存到哪个变量。

函数用途说明必须在 CSV 生成阶段尽量具体化，禁止使用“必要な処理を行う”等无信息量的占位文本。生成优先级如下：

1. 调用仓库内定义的函数时，优先使用该函数注释中的 `@brief`。
2. 标准库或已知外部函数使用专用模板，例如 `snprintf` 表示“文字列を整形して指定バッファに格納する”。
3. 其他外部函数根据函数名中的动词、对象和调用参数推断用途，同时兼容 snake_case 与 CamelCase，例如 `ReadProducts` 推断为“商品データを読み込む”。
4. 无法完整推断时也应保留已识别的对象和函数名，不得退化为统一的空泛描述。

示例：

```text
get_temperature_pressureを実行し
温度と気圧を算出する
結果を st_result に格納する
```

当函数名未知时，根据命名模式推断：

- `get_` / `read_`: 取得する。
- `set_` / `config_`: 設定する。
- `write_` / `put_`: 書き込む。
- `init_` / `_init`: 初期化する。
- `open_` / `start_`: 開始する。
- `close_` / `stop_`: 終了する。
- `calc` / `calculate`: 計算する。

## 注释处理规则

注释用于帮助理解相邻代码，不是独立的处理步骤：

- 纯 `// ...`、单行 `/* ... */` 和跨行 `/* ... */` 注释不得生成 `process` 节点。
- 与代码位于同一行的尾部注释可以补充到该代码节点的说明中。
- 跨行注释应在语句解析前整体剥离，同时保留原始行号，避免其中的自然语言被误判为 C 语句。
- `else /* DO NOTHING */` 只表示 NO 分支无处理，不生成注释框或 NO 处理框。

## if 条件中的函数调用

如果 `else` 只有 `DO NOTHING`（包括大小写和空白差异），`flows.csv` 不生成 NO 处理节点，只保留判断节点和 YES 处理节点。绘图时 NO 连线从判断框右侧绕过 YES 处理，并汇入 YES 最后一条处理下方、通往后续节点的主线中点；不得把 NO 线直接连接到后续节点顶部。

例如：

```c
if ((s4_pi = pigpio_start(NULL, NULL)) < 0) {
```

应拆成两个节点：

1. `predefined_process`: 执行 `pigpio_start` 并保存返回值。
2. `if_return`: 判断 `s4_pi < 0`。

这样判断框内只放判断条件，函数调用由定義済み処理框表示。

## 循环规则

`for (...) { ... }`：

- 生成 `for_start`。
- 在块结束位置生成 `for_end`。

`while (...) { ... }`：

- 生成 `while_start`。
- 在块结束位置生成 `while_end`。

循环结束框在 draw.io 中旋转 180 度，接线方向与普通节点相反。

## 结构体配列初始化规则

多行数组或结构体数组初始化必须合并成一个 `process` 节点，不得把每个 `{...}` 元素误拆成处理节点。

示例：

```c
ST_INIT_FLOW st_init_flow[] = {
    /* 01 */{FUNCTION_SET_0, WAIT_TIME_SHORT},
    /* END */{END_OF_ARRAY, 0}
};
```

应生成一个节点：

```text
ST_INIT_FLOW型の構造体配列
st_init_flow を定義する
初期化内容
{
/* 01 */{FUNCTION_SET_0, WAIT_TIME_SHORT},
/* END */{END_OF_ARRAY, 0}
};
```

要求保留 `{}` 和 `,` 的原始结构，并且每个元素单独换行。

## 变量定义规则

变量定义使用普通 `process`，不使用 `predefined_process`。

包括：

- `char ch_line[16];`
- `unsigned int count;`
- `S4 s4_pi;`
- `U1 u1_cnt = 0;`
- `ST_RESULT st_result;`
- `ST_INIT_FLOW st_init_flow[] = { ... };`

`char`、`short`、`int`、`long`、`float`、`double`、`bool` 等 C 基础型，以及它们的 `signed`、`unsigned`、`const`、`volatile` 等组合，都必须优先识别为变量或配列定义，不能回退成“一般处理”。

变量定义文本应写明型、变量名和分类：

- 普通变量使用 `変数`，普通数组使用 `配列`。
- 类型为已解析的 `typedef struct`、`struct ...`、`union ...` 或 `ST_` 系列结构体时，单个变量使用 `構造体変数`，数组使用 `構造体配列`。

## 计算式规则

算术赋值使用普通 `process`。

- 保留算式。
- `*` 转为 `×`。
- `/` 转为 `÷`。
- C cast 如 `(S8)` 可省略。

## return 规则

`return x;` 输出普通 return 框：

```text
xを返す
return x
```

如果 return 前有函数调用清理处理，如 `i2c_close()`、`pigpio_stop()`，函数调用和它的说明应合并成同一个 `predefined_process` 框。
