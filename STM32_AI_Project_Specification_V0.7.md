# STM32 AI Project Specification V0.7
## 单一权威规范（Merged & Deduplicated）

| 项目 | 内容 |
|---|---|
| 文档名称 | STM32 AI Project Specification |
| 规范版本 | V0.7 |
| 文档状态 | 权威设计规范（Authoritative） |
| 发布日期 | 2026-12-21 |
| 合并来源 | V0.1 架构、V0.2 项目描述协议、V0.3 运行时架构、V0.4 驱动模板库、V0.5 生成引擎、V0.6 IOC 解析 |
| 首个验证目标 | STM32G431CBT6 / STM32G4 / STM32CubeIDE / C11 |
| 适用对象 | STM32 AI Generator 工具、其输入规格、输出工程与验证流程 |

---

# 0. 文档地位

## 0.1 权威性声明

1. 本文是 `project.yaml`、`.ioc` 解析、硬件交叉校验、驱动模板、生成流程、CLI、报告与验收的**唯一权威定义**。
2. V0.1 至 V0.6 转为**设计档案**，保留历史推理过程；与本文冲突时**一律以本文为准**。
3. 任何实现、模板或测试用例不得引入本文未定义的字段语义；确需扩展时必须先修订本文并提升规范版本。
4. 本文中的示例值（引脚名、外设实例、频率、容量等）均为**格式示意**，不得作为任何真实工程的既成事实。

## 0.2 合并原则

| 原则 | 说明 |
|---|---|
| 保留约束，舍弃重复 | 同一约束在多版本中重复出现时只保留一处，其余章节改为引用 |
| 冲突显式裁决 | 所有历史冲突在附录 A 中给出裁决结论与理由，不留隐含歧义 |
| 单一 Schema | `project.yaml` 只存在一种合法写法，旧写法仅作为受控别名并给出迁移路径 |
| 语义可验证 | 每个约束都必须能被确定性程序检查，不能只靠文字约定 |
| 状态可区分 | 事实、推断、缺失、未执行四类结论必须能被机器区分 |

## 0.3 阅读路径

- 只想写 `project.yaml`：第 4 章 + 附录 B。
- 只想实现解析器：第 5 章 + 第 7 章 HW 规则。
- 只想接模板：第 6 章 + 第 7 章 TPL 规则。
- 想知道为什么：附录 A。

---

# 1. 总则

## 1.1 核心理念

> **CubeMX 解决“硬件怎么配”，Generator 解决“软件怎么组织”，AI 只做受约束的辅助。**

```text
CubeMX .ioc ──→ HAL / LL 初始化代码        （硬件事实）
project.yaml ─→ 软件架构与接口            （软件意图）
Driver Templates ─→ 可追溯的驱动实现       （复用资产）
Generator ────→ 校验、规划、生成、报告     （确定性流水线）
AI ───────────→ 需求整理、解释、审查建议   （辅助，不可绕过校验）
```

Generator 不是 CubeMX 的替代品，也不是“让 AI 直接写固件”的工具，而是把 STM32 工程架构工作**标准化、模板化、可验证化**的确定性工具链。

## 1.2 硬性原则

违反以下任一条即为规范级错误，必须停止生成并报告。

| 编号 | 原则 |
|---|---|
| H1 | CubeMX 独占 MCU、Pin、Clock、GPIO、外设初始化、DMA、NVIC、HAL/LL 与 `Core/`、`Drivers/`、`Middlewares/` 的管理权 |
| H2 | 依赖方向固定为 `Application → Service → Driver → BSP → HAL/LL`，禁止任何反向或跨层回指 |
| H3 | 禁止猜测硬件资源、引脚、外设实例、设备型号、寄存器、协议、时序、DMA/Task/Queue/Event/Timer 参数 |
| H4 | 关键信息缺失、冲突或验证失败时停止生成，不输出“看起来完整”的半成品 |
| H5 | 不覆盖 CubeMX 管理文件，不覆盖用户维护文件，不静默删除任何文件 |
| H6 | 相同输入、相同模板版本、相同生成器版本必须产生相同输出 |
| H7 | 已确认事实、部分推断、未知信息、非法信息必须分别标注，不得混用 |
| H8 | 未执行的编译、测试或硬件验证标记为 `NOT_RUN`，不得标记为 `PASS` |
| H9 | 硬性芯片能力判定只允许使用 `OFFICIAL_VERIFIED` 来源；其他来源只能产生 `WARNING` |
| H10 | 解析与校验阶段对 `.ioc`、`project.yaml`、模板和用户工程均为只读 |
| H11 | AI 不得绕过 Schema、Semantic、Architecture、Runtime、Template、File 校验，不得替代编译器与测试 |
| H12 | 每个生成文件必须可追溯到规格版本、模板 ID/版本、输入哈希与生成器版本 |

## 1.3 事实来源模型

系统只承认四个独立事实来源，任何结论必须标明其来源与可信度。

| 来源 | 能回答 | 不能回答 |
|---|---|---|
| `.ioc`（CubeMX 工程） | 工程已声明了哪些 MCU、引脚、外设模式、时钟、DMA、NVIC | 未配置资源的用途、PCB 实际连接、外部器件型号 |
| MCU Capability DB | 芯片与封装允许什么（引脚复用、外设实例、DMA 请求、时钟约束） | 当前工程实际启用了什么 |
| `project.yaml` | 软件希望对哪些逻辑资源、接口、运行时对象建立依赖 | 真实存在的引脚/时钟/外设配置 |
| `board.yaml`（V0.8 预留） | 板级连接、外部器件、电气约束 | 芯片内部能力 |

推论（必须显式检查，不能默认成立）：

1. `.ioc` 中存在某配置 ≠ 板上存在对应器件。
2. 芯片支持某功能 ≠ 当前封装/引脚可用。
3. `project.yaml` 声明 `debug_uart` ≠ `USART1` 已在 CubeMX 配置成功。
4. 解析器不得把推断结果写成 `CONFIRMED`。

## 1.4 结论语义：严重级别与执行状态正交

历史版本把 `PARTIAL`、`NOT_RUN` 混入严重级别，导致“未执行”与“失败”无法区分。V0.7 起强制拆成两个独立维度。

**严重级别 `severity`**（只描述问题性质）

| 值 | 含义 | 对生成的影响 |
|---|---|---|
| `ERROR` | 声明冲突或约束无法满足 | 阻止受影响模块生成 |
| `WARNING` | 存在风险或数据不完整 | 需用户确认，可继续 |
| `INFO` | 提示信息 | 不影响生成 |

**执行状态 `status`**（只描述检查结果）

| 值 | 含义 |
|---|---|
| `PASS` | 已完整执行且通过 |
| `FAIL` | 已完整执行且失败 |
| `PARTIAL` | 只完成部分验证 |
| `NOT_RUN` | 缺少必要条件，未执行 |

严格模式（`generation.safety.strict_hardware: true`）下，所有 `NOT_RUN` 条目的 `severity` 升级为 `ERROR`，从而形成阻断；默认可按宽松模式继续，但必须在报告中保留 `NOT_RUN` 统计。

铁律：`NOT_RUN` 与 `PARTIAL` 不得折算为 `PASS`；报告中必须单列统计。整体结论由二者共同决定：

```text
存在 status=FAIL 且 severity=ERROR      → BLOCKED
存在 status=NOT_RUN 且 severity=ERROR   → BLOCKED（严格模式）
仅存在 WARNING / INFO                   → PASS_WITH_WARNINGS
全部 PASS                               → PASS
```

## 1.5 术语

| 术语 | 含义 |
|---|---|
| 逻辑资源 | `project.yaml` 中软件使用的名字，如 `debug_uart`、`led_status` |
| 物理资源 | MCU 上的真实引脚与外设实例，如 `PA9`、`USART1` |
| 硬件资源映射 | `.ioc` 经解析得到的 `HardwareResourceMap` |
| 生成器 | `stm32gen`，即确定性工具链本体 |
| 依赖包 | 生成的固件工程，不是生成器自身目录 |
| 受管理文件 | 由 CubeMX 或生成器独占写入的文件 |
| 用户文件 | 允许用户修改、生成器不得覆盖的文件 |

---

# 2. 系统架构

## 2.1 软件分层

```text
┌──────────────────────────────────────┐
│ Application    产品功能 / 状态机 / 业务流程 │
├──────────────────────────────────────┤
│ Service        有业务语义的公共服务        │
├──────────────────────────────────────┤
│ Driver         具体器件或协议驱动          │
├──────────────────────────────────────┤
│ BSP            MCU/板级适配，唯一接触 HAL │
├──────────────────────────────────────┤
│ CubeMX / HAL / LL / MCU Hardware      │
└──────────────────────────────────────┘
```

| 层 | 允许依赖 | 禁止 |
|---|---|---|
| Application | Service、Common、Config | 直接调用 HAL、直接访问 `huart1` 等句柄、依赖 BSP 内部实现 |
| Service | Driver、BSP（只经公开接口）、Common、Config | 依赖 Application、直接操作寄存器 |
| Driver | BSP 抽象接口、Common、Config | 依赖 Service/Application、直接访问 `hspi1` 等全局句柄 |
| BSP | HAL/LL、Common、Config | 依赖 Driver/Service/Application |
| Common | C 标准库、编译器内建 | 依赖 HAL、RTOS 或任何业务模块 |
| Config | 无（纯配置数据） | 承载业务逻辑 |

`Common` 与 `Config` 是受约束的支撑层，不参与业务分层排序，但同样禁止反向依赖业务模块。

## 2.2 运行时模型

```text
Hardware Interrupt / DMA / Timer
        ↓
BSP ISR Handler（只做取数、清标志、投递）
        ↓
Queue / Event
        ↓
Task
        ↓
Service
        ↓
Application
```

强制规则：

| 编号 | 规则 |
|---|---|
| R1 | ISR 不得直接调用 Application 或 Service |
| R2 | ISR 不得执行阻塞操作（`osDelay`、等待队列/信号量/互斥量） |
| R3 | ISR 不得执行 Flash 写入、复杂协议解析、`printf`、`malloc`、长耗时计算 |
| R4 | ISR 与其他上下文共享数据必须经 Queue/Event 或明确的 ISR-safe API 传递 |
| R5 | API 的允许执行上下文由规格显式声明，不得凭函数名推断 |
| R6 | 回调必须声明其执行上下文；`deferred: true` 表示只投递，不执行业务 |
| R7 | Task 可以调用 Service；Service 不得回调 Application |
| R8 | 同一共享总线必须声明互斥策略（`mutex` 或 `external_mutex`） |

## 2.3 端到端流水线

```text
用户需求
   ↓
AI Requirement Analyzer（草案，非权威）
   ↓
project.yaml  ←──────────────────────────────┐
   ↓                                          │
Schema / Semantic Validation                  │
   ↓                                          │
IOC Loader → IOC Parser → HardwareResourceMap │（只读，可缺失则降级）
   ↓                                          │
MCU Capability Lookup                         │
   ↓                                          │
Hardware Cross Validator ─────────────────────┘
   ↓
Layer / Dependency Analyzer
   ↓
Runtime / Context Analyzer
   ↓
Template Resolver（版本锁定 + 参数绑定）
   ↓
Generation Planner（拓扑排序 + 路径冲突检查）
   ↓
staging 生成 → File / Static / Unit Test 验证
   ↓
安全提交（哈希校验 + 回滚能力）
   ↓
Build / Test（工具链可用时）
   ↓
报告（JSON + Markdown）
```

关键点：

1. 硬件校验在架构与生成之前完成，避免“先写代码再发现引脚冲突”。
2. 任一 `ERROR` 阻断其影响范围内的动作；与目标模块无关的 `WARNING` 允许存在但必须写入报告。
3. 生成前置条件：IOC 可读、MCU 型号一致、目标模块硬件校验通过、无阻断级 `ERROR`、关键硬件信息不处于 `UNKNOWN`。

## 2.4 职责矩阵

| 内容 | CubeMX | Generator | AI | 用户 |
|---|---|---|---|---|
| MCU / 封装选择 | 负责 | 只读校验 | 不参与 | 决策 |
| Pin / Clock / 外设初始化 | 负责 | 只读校验 | 不参与 | 决策 |
| DMA / NVIC / HAL / LL | 负责 | 只读校验 | 不参与 | 决策 |
| `Core/`、`Drivers/`、`Middlewares/` | 独占写入 | 禁止写入 | 禁止写入 | 不手改 |
| `project.yaml` | 不参与 | 校验与消费 | 可起草，需确认 | 最终确认 |
| BSP / Driver / Service / Application | 不参与 | 生成骨架 | 受约束辅助 | 可编辑业务 |
| Config（Generated） | 不参与 | 生成 | 不直接写 | 可读 |
| Config（User） | 不参与 | 不覆盖 | 不覆盖 | 维护 |
| 依赖与运行时校验 | 不参与 | 强制执行 | 不可绕过 | 处理结论 |
| 编译 / 静态分析 / 测试 | 不提供 | 调度执行 | 不可替代 | 提供环境 |

---

# 3. 工程目录规范

## 3.1 生成器工具自身目录

```text
stm32-ai-generator/
├── app/
│   ├── main.py
│   ├── cli.py
│   └── application.py
├── core/
│   ├── project/          # Loader、Workspace、Version
│   ├── specification/    # YAML Parser、Schema、Semantic
│   ├── analyzer/         # Layer、Dependency、Runtime、Context
│   ├── template/         # Registry、Version Resolver、Binder、Renderer
│   ├── generator/        # Planner、Code/Config/Project File Generator
│   └── validator/        # File、Rule、Compile、Test、Report
├── hardware/
│   ├── ioc/              # loader / version / lexer / parser / normalizer / models
│   ├── resource/         # pin / peripheral / clock / dma / nvic mapper
│   ├── database/         # capability interface / registry / providers
│   └── validator/        # cross_validator / conflicts / diagnostics
├── ai/
│   ├── requirement_analyzer.py
│   ├── architecture_advisor.py
│   ├── code_reviewer.py
│   └── prompts/
├── schemas/              # project.schema.json、hardware-resource.schema.json
├── templates/            # 驱动与模块模板
├── rules/                # 校验规则定义
├── database/mcu/         # 版本化能力数据
├── tests/                # fixtures / parser / resource / validator / golden
├── examples/
├── docs/
├── pyproject.toml
└── README.md
```

## 3.2 生成的固件工程目录

```text
Project/
├── Core/                  # CubeMX 管理
├── Drivers/               # ST / CubeMX 管理
├── Middlewares/           # CubeMX 管理
├── BSP/                   # 生成器生成，用户可实现
│   ├── GPIO/ UART/ CAN/ SPI/ I2C/ ADC/ TIMER/ DMA/
├── Driver/                # 生成器生成，用户可实现
│   └── W25Q64/
│       ├── generated/     # 生成器独占
│       └── user/          # 用户独占
├── Service/
├── Application/
├── Config/
│   ├── Generated/
│   └── User/
├── Common/
└── project.yaml
```

## 3.3 文件归属

| 归属 | 目录/文件 | 写入方 | 生成器行为 |
|---|---|---|---|
| CubeMX Managed | `Core/`、`Drivers/`、`Middlewares/` | CubeMX | 只读，永不覆盖 |
| Generator Managed | `BSP/`、`Service/`、`Application/`、`*/generated/`、`Config/Generated/` | 生成器 | 可覆盖自身产物，须经 staging |
| User Owned | `*/user/`、`Config/User/`、`Application/` 中用户文件 | 用户 | 只读，按差异报告提示 |
| Tool State | `.stm32gen/`、`*.lock.yaml`、`build/reports/` | 生成器 | 可写，不进入固件构建产物 |

生成文件必须包含可追溯头：

```c
/**
 * @file    bsp_uart.c
 * @brief   BSP UART implementation
 * @generated-by STM32 AI Generator
 * @spec-version 0.7
 * @template    bsp/uart@1.0.0
 * @input-hash  <project.yaml sha256 前 12 位>
 */
```

## 3.4 Config 与 Common

`Config/Generated/` 只能由 `project.yaml` 与模板生成；`Config/User/` 的覆盖必须走显式白名单，且不得绕过硬件映射校验。

`Common/` 建议结构：`Types/`、`Macro/`、`Utils/`、`Buffer/`、`Data/`、`Compiler/`。依赖特定 RTOS 的工具必须放在平台适配层，不得伪装成通用 `Common`。

---

# 4. `project.yaml` 规范

## 4.1 顶层结构

```yaml
spec_version: "0.7"        # 规范版本，必填

project: {}                # 4.2 项目与工具链
hardware: {}               # 4.3 逻辑资源声明
types: []                  # 4.4 公共类型
modules: []                # 4.5 软件模块
scheduler: {}              # 4.7 调度器
tasks: []
queues: []
events: []
semaphores: []
mutexes: []
timers: []
interrupts: []
dma: []
runtime_flows: []
driver_library: {}         # 4.9 驱动模板库
drivers: []
generation: {}             # 4.10 生成策略
```

必填：`spec_version`、`project`。其余段落按需出现，但一旦引用即必须完整定义。

不存在顶层 `dependencies` 段：依赖只写在 `modules[].depends_on`（见附录 A-3）。

## 4.2 `project`

```yaml
project:
  name: DemoController           # 必填，非空，唯一
  version: "0.1.0"               # 项目自身语义版本，不是规范版本
  description: STM32 AI demo project
  mcu:
    family: STM32G4              # 必填
    part_number: STM32G431CBT6   # 必填，完整订货型号
    package: LQFP48              # 可选，提供则必须与 .ioc 一致
  toolchain:
    ide: STM32CubeIDE            # 必填
    language: C                  # 必填
    standard: C11                # 必填
  architecture:
    type: layered                # 固定值
    layers: [Application, Service, Driver, BSP, HAL]
```

| 字段 | 类型 | 必填 | 约束 |
|---|---|---:|---|
| `project.name` | string | 是 | 非空，匹配 `^[A-Za-z_][A-Za-z0-9_]*$` |
| `project.version` | string | 是 | 语义版本 |
| `project.mcu.family` | string | 是 | 与能力库家族键一致 |
| `project.mcu.part_number` | string | 是 | 完整型号，禁止通配 |
| `project.mcu.package` | string | 否 | 提供时必须与 `.ioc` 封装一致 |
| `project.toolchain.standard` | enum | 是 | `C99`、`C11`、`C17` |

## 4.3 `hardware`：逻辑资源声明

硬件资源一律使用**逻辑名称 + CubeMX 物理实例/引脚**的方式声明，上层只依赖逻辑名称。

```yaml
hardware:
  peripherals:
    - name: debug_uart
      type: uart
      cubemx_instance: USART1
      signals:
        tx: PA9
        rx: PA10
      requirements:
        mode: asynchronous
        tx_required: true
        rx_required: true
        clock:
          min_hz: 1000000
        dma_required: false
        nvic_required: false

  gpio:
    - name: led_status
      cubemx_pin: PB5
      mode: output
      initial_level: low
      active_level: high
```

| 字段 | 说明 |
|---|---|
| `name` | 逻辑资源名，项目内唯一，小写下划线 |
| `type` | 标准类型，见附录 B |
| `cubemx_instance` | 外设实例名，必须存在于 `.ioc` 与能力库 |
| `signals` | 可选，`tx/rx/sck/miso/mosi/scl/sda/...` 到物理引脚名的显式映射 |
| `requirements.mode` | 可选，模块期望的模式，必须与实际配置兼容 |
| `requirements.clock.min_hz` | 可选，最低时钟需求 |
| `requirements.dma_required` / `nvic_required` | 可选，声明硬性需求 |
| `gpio.cubemx_pin` | 物理引脚名，如 `PB5`（唯一物理引脚写法） |
| `gpio.mode` | `input`、`output`、`analog`、`alternate_function`、`input_pullup`、`input_pulldown`、`open_drain` |

约束：

1. `cubemx_instance` 与 `cubemx_pin` 必须能被 `.ioc` 证据支持；缺失即 `ERROR`（不在强制硬件模式下降级为 `PARTIAL`）。
2. 同一物理引脚不得被两个互斥功能声明。
3. 外设类型标准化只用于跨系列统一处理，原始实例名与原始类型必须保留在报告中。
4. 未在 `project.yaml` 引用的 IOC 资源标记 `UNREFERENCED`（默认 `INFO`），不得自动删除或禁用。

## 4.4 `types`

```yaml
types:
  - name: bsp_status_t
    kind: enum
    values: [OK, ERROR, BUSY, TIMEOUT]

  - name: bsp_can_frame_t
    kind: struct
    fields:
      - {name: id, type: uint32_t}
      - {name: dlc, type: uint8_t}
      - {name: data, type: "uint8_t[8]"}
```

`kind` 允许：`enum`、`struct`、`union`、`typedef`。生成规则：`enum` 值统一加 `NAME_` 前缀并按声明顺序从 0 递增；禁止隐式改变已发布类型的成员顺序。

## 4.5 `modules`

```yaml
modules:
  - name: bsp_uart
    layer: BSP                        # 必填，大写枚举
    type: peripheral                  # 必填
    enabled: true
    hardware: [debug_uart]            # 逻辑资源名列表
    depends_on: [bsp_gpio]
    files:
      header: bsp_uart.h
      source: bsp_uart.c
    api:
      - name: init
        return: {type: bsp_status_t}
        parameters: []
        context: [startup, task]

      - name: send
        return: {type: bsp_status_t}
        parameters:
          - {name: data, type: "const uint8_t *", direction: input, nullable: false}
          - {name: length, type: uint16_t, direction: input}
        context: [task]
    callback:
      - name: rx_callback
        typedef: BSP_UART_RxCallback
        context: [isr]
        deferred: true
        parameters:
          - {name: data, type: "uint8_t *", direction: output}
          - {name: length, type: uint16_t, direction: input}
```

| 字段 | 必填 | 约束 |
|---|---:|---|
| `name` | 是 | 全局唯一，`^[a-z][a-z0-9_]*$` |
| `layer` | 是 | `BSP`、`Driver`、`Service`、`Application` |
| `type` | 是 | `peripheral`、`device`、`service`、`application`、`middleware` |
| `hardware` | 否 | 逻辑资源名列表；Driver 的总线绑定写在 `drivers[].bus` |
| `depends_on` | 否 | 必须引用存在的模块，且满足分层规则 |
| `files` | 是 | `header`/`source` 文件名，必须符合命名规则 |
| `api[].context` | 是 | 允许上下文列表，取值见附录 B |
| `api[].parameters[].direction` | 否 | `input`、`output`、`inout`，默认 `input` |
| `callback[].context` | 是 | 列表且必须恰好一个元素 |

命名规则（生成器按 `layer` 与模板自动推导，禁止自由发挥）：

| 层 | 函数前缀 | 文件前缀 |
|---|---|---|
| BSP | `BSP_<MODULE>_` | `bsp_` |
| Driver | `DRV_<MODULE>_` | `drv_` |
| Service | `Service_<Module>_` | `service_` |
| Application | `App_<Module>_` | `app_` |

`config` / `common` 不参与该前缀体系。

## 4.6 引用完整性要求

以下引用必须全部可解析，否则 `ERROR`：

1. `modules[].depends_on` → `modules[].name`
2. `modules[].hardware[]` → `hardware.peripherals[].name` / `hardware.gpio[].name`
3. `api[].return.type`、`parameters[].type`、`callback[].typedef` → `types` 或受支持的基础类型
4. `queues[].item_type` → `types`
5. `tasks[].trigger.source` → `queues[].name` / `events[].name` / `timers[].name`
6. `queues[].source/destination` → `modules[].name` / `tasks[].name`
7. `dma[].peripheral` → `hardware.peripherals[].name`
8. `interrupts[].source` → `hardware.peripherals[].name` 或明确的外设实例
9. `semaphores[].name`、`mutexes[].name` → 被 `drivers[].execution.mutex` 等引用时必须存在
10. `runtime_flows[].flow[]` → ISR、模块、队列、事件、任务、服务节点之一

## 4.7 运行时对象

```yaml
scheduler:
  type: freertos          # freertos | cmsis_rtos2 | super_loop | bare_metal
  enabled: true

tasks:
  - name: communication_task
    entry: Communication_Task
    scheduler: freertos
    period_ms: 0
    priority: normal      # idle | low | normal | high | realtime
    stack_size: 512
    autostart: true
    trigger:
      type: queue         # none | queue | event | timer
      source: can_rx_queue

queues:
  - name: can_rx_queue
    item_type: bsp_can_frame_t
    length: 16
    mode: fifo            # fifo | lifo
    source: [bsp_can]
    destination: [communication_task]

events:
  - name: communication_event
    type: bitmask
    flags:
      - {name: CAN_RX, value: 0x0001}
      - {name: UART_RX, value: 0x0002}
      - {name: ERROR, value: 0x0008}

semaphores:
  - name: spi_ready_sem
    type: binary          # binary | counting
    initial: available

mutexes:
  - name: spi_bus_mutex
    recursive: false

timers:
  - name: communication_timer
    type: software        # software | hardware
    mode: periodic        # periodic | oneshot
    period_ms: 100
    callback: Communication_TimerCallback

interrupts:
  - name: uart_rx_interrupt
    source: debug_uart
    handler: BSP_UART_IRQHandler
    deferred: true
    preemption_priority: null
    subpriority: null

dma:
  - name: uart_rx_dma
    peripheral: debug_uart
    direction: peripheral_to_memory
    mode: circular
    buffer:
      type: uint8_t
      size: 256
    interrupt: true
```

约束：

1. `scheduler.type=super_loop|bare_metal` 时不得声明 `tasks[].stack_size`、`priority`、`period_ms>0`，也不得使用 Queue/Mutex；`queues`、`semaphores`、`mutexes` 仅在使用 RTOS 时合法。
2. `tasks[].period_ms=0` 表示事件驱动，必须指定 `trigger`。
3. `interrupts[].preemption_priority` 与 `subpriority` 必须来自具体系列的合法范围，未知则保持 `null` 并标记 `PARTIAL`。
4. `dma[].mode` 与 `direction` 必须由能力库验证；不同系列 DMA 架构（Channel/Stream/DMAMUX）差异必须保留在报告中。
5. Queue 长度、栈大小、优先级、周期不得由 AI 补充（H3）。

## 4.8 `runtime_flows`

```yaml
runtime_flows:
  - name: can_rx_flow
    flow: [FDCAN1_ISR, bsp_can, can_rx_queue, communication_task, communication_service, app_main]
```

用途：显式声明数据/事件路径，供 Runtime Analyzer 检查非法跳转（如 `ISR → Service`、`ISR → Application`、缺失消费者）。

## 4.9 `driver_library` 与 `drivers`

```yaml
driver_library:
  schema_version: "0.7"
  manifest: DriverLibrary/manifest.yaml
  lockfile: driver.lock.yaml
  policy:
    allow_experimental: false
    require_datasheet: true
    require_tests: true
    on_missing_parameter: error
    on_version_conflict: error

drivers:
  - instance: external_flash
    template: storage/w25q64
    version: "1.0.0"
    module: drv_w25q64
    bus:
      type: spi
      logical_resource: flash_spi
      bsp_api: bsp_spi
    pins:
      cs: flash_cs
    config:
      capacity_bytes: 8388608
      page_size: 256
      sector_size: 4096
      spi_mode: 0
      max_frequency_hz: 20000000
    features: [read, page_program, sector_erase, read_id]
    execution:
      context: [task]
      timeout_ms: 1000
      concurrency: external_mutex
      mutex: flash_bus_mutex
```

所有数值均为示例输入，必须与完整器件型号、数据手册、板卡供电与 BSP 能力核对。

## 4.10 `generation`

```yaml
generation:
  output:
    root: "."
    directories:
      bsp: BSP
      driver: Driver
      service: Service
      application: Application
      config: Config
      common: Common
  rules:
    overwrite_cubemx: false          # 只允许 false
    overwrite_user_code: false       # 只允许 false
    generate_header: true
    generate_source: true
    generate_comments: true
    generate_todo: true
    check_dependencies: true
    check_hardware_mapping: true
    check_runtime_flow: true
    check_context: true
  safety:
    staging_dir: ".stm32gen/staging"
    dry_run_default: true
    strict_hardware: true            # NOT_RUN 是否升级为阻断
```

`overwrite_cubemx` 与 `overwrite_user_code` 为 `true` 时 Schema 校验直接失败（H5）。

---

# 5. IOC 解析与硬件资源映射

## 5.1 分层

```text
.ioc
 ↓ IOC File Loader（编码、路径、边界检查）
 ↓ IOC Version Detector（CubeMX / IOC 版本识别）
 ↓ Lexer（行、注释、键值、列表）
 ↓ Parser（RawIOCConfig，保留原始键值与字符串）
 ↓ Version-Aware Normalizer（语义解释）
 ↓ HardwareResourceMap（标准化模型）
```

强制分离“语法读取”与“语义解释”。Parser 不得把具体字段硬编码进业务逻辑；未知键必须保留。

## 5.2 解析要求

必须支持：`key=value`、空行、注释行、带点号的复合键、列表值、值内含逗号/冒号/空格、未识别键原样保留、重复键检测、非法行定位（文件 + 行号）。

不得假设所有值都能按逗号无条件拆分；拆分策略由已知字段语义定义。

## 5.3 版本兼容

| 状态 | 处理策略 |
|---|---|
| `SUPPORTED` | 正常解析，可输出 `CONFIRMED` |
| `PARTIAL` | 解析已知字段，相关结论标记 `PARTIAL` |
| `UNKNOWN` | 保留原始数据，禁止输出强语义结论 |
| `UNSUPPORTED` | 停止硬件交叉验证或要求升级解析器 |

规则：

1. 不得仅凭单个字段推断完整 CubeMX 版本；不确定即 `UNKNOWN`。
2. 未知字段必须保留并上报（`HW014`）。
3. 新版本新增字段不得导致整文件不可读，但语义未验证前不得视为已确认资源。
4. 报告必须写明：IOC 版本、解析器版本、规则集版本。

## 5.4 解析结果状态

| 状态 | 含义 |
|---|---|
| `CONFIRMED` | 由已支持规则可靠解析 |
| `PARTIAL` | 只识别部分信息 |
| `UNKNOWN` | 无法确认语义 |
| `INVALID` | 字段格式或内容非法 |
| `UNSUPPORTED` | 当前解析器明确不支持 |

## 5.5 HardwareResourceMap

```yaml
schema_version: "1.0"

source:
  ioc_file: "MyBoard.ioc"
  ioc_sha256: "<hash>"
  cubemx_version: "unknown"
  parser_version: "0.7.0"
  rule_set_version: "1.0"
  parse_status: "PARTIAL"

mcu:
  name: "STM32G431CBTx"
  family: "STM32G4"
  package: "LQFP48"
  status: "CONFIRMED"

pins: []
peripherals: []
clocks: {}
dma: []
interrupts: []
constraints: []
diagnostics: []
```

Pin：

```yaml
pins:
  - name: "PA9"
    mode: "AlternateFunction"
    signal: "USART1_TX"
    peripheral: "USART1"
    alternate_function: null
    pull: "NoPull"
    speed: "VeryHigh"
    source_key: "PA9.Signal"
    status: "CONFIRMED"
```

Peripheral：

```yaml
peripherals:
  - name: "USART1"
    type: "UART"
    enabled: true
    mode: "Asynchronous"
    signals: ["USART1_TX", "USART1_RX"]
    pins: ["PA9", "PA10"]
    clock_domain: null
    status: "CONFIRMED"
```

Clock（不可计算即 `null` + `PARTIAL`）：

```yaml
clocks:
  status: "PARTIAL"
  system_clock_hz: null
  hclk_hz: null
  pclk1_hz: null
  pclk2_hz: null
  oscillator: {source: null, frequency_hz: null}
  pll: {enabled: null, source: null, m: null, n: null, p: null, q: null, r: null}
```

DMA / Interrupt：

```yaml
dma:
  - name: "DMA1_Channel1"
    request: null
    peripheral: "ADC1"
    direction: "PERIPHERAL_TO_MEMORY"
    mode: "CIRCULAR"
    priority: null
    status: "PARTIAL"

interrupts:
  - name: "USART1_IRQn"
    peripheral: "USART1"
    enabled: true
    preemption_priority: null
    subpriority: null
    handler_name: null
    status: "PARTIAL"
```

硬约束：

1. 不得因 `PA9.Signal=USART1_TX` 自行猜测 AF 编号。
2. 不得用 MCU 最大频率替代当前配置频率。
3. 不得仅凭型号推断板载晶振频率。
4. 不得将 IOC 的 NVIC 配置断言为用户已实现中断处理函数。
5. 不同系列 DMA 拓扑（Channel/Stream/DMAMUX）不得强行归一化为同一结构。

## 5.6 MCU 能力库

```python
class McuCapabilityProvider:
    def get_device(self, mcu_name: str): ...
    def get_package(self, mcu_name: str): ...
    def get_pin_capabilities(self, mcu_name: str, pin_name: str): ...
    def get_peripherals(self, mcu_name: str): ...
    def get_signal_mapping(self, mcu_name: str, pin_name: str): ...
    def get_dma_capabilities(self, mcu_name: str): ...
```

每条能力数据必须携带来源：

```yaml
provenance:
  source_type: "ST_DATASHEET"     # ST_DATASHEET | ST_REFERENCE_MANUAL | CUBEMX_DB | COMMUNITY
  document: "device datasheet"
  revision: null
  page: null
  verified_by: null
  verified_date: null
```

| 可信度 | 可用于硬性判定 | 说明 |
|---|---|---|
| `OFFICIAL_VERIFIED` | 是 | 已对照 ST 官方资料核验 |
| `TOOL_EXTRACTED` | 否，只能 `WARNING` | 工具提取，未复核 |
| `COMMUNITY_SOURCE` | 否，只能 `WARNING` | 第三方来源 |
| `UNKNOWN` | 否，只能 `WARNING` | 来源未知 |

## 5.7 数据缺失时的降级

| 情形 | 行为 |
|---|---|
| 无对应 MCU / 封装数据 | 仍输出 IOC 中明确声明的资源；跳过强校验；相关检查 `NOT_RUN`；报告中列出缺失条目 |
| IOC 版本 `UNKNOWN` | 输出 `PARTIAL` 资源映射；禁止“IOC 不一致”类硬性判定 |
| 时钟无法计算 | `clocks.status=PARTIAL`，频率保持 `null` |
| 无 `.ioc` 输入 | 硬件阶段 `NOT_RUN`，`HW021` 报告；严格模式下阻断 |

禁止把上述任一情形写成 `PASS`。

---

# 6. 驱动模板库

## 6.1 目录

```text
DriverLibrary/
├── manifest.yaml
├── schema/
│   ├── driver-template.schema.json
│   └── driver-instance.schema.json
├── interfaces/          # spi_bus.h、i2c_bus.h、uart_bus.h、gpio_control.h
├── templates/
│   └── storage/w25q64/1.0.0/
│       ├── template.yaml
│       ├── include/driver.h.j2
│       ├── src/driver.c.j2
│       ├── tests/
│       └── README.md
├── adapters/            # stm32_hal_spi、stm32_hal_i2c
└── tests/
```

目录存在不代表模板已验证；状态以 `template.yaml` 的 `status` 为准。

## 6.2 `template.yaml` 契约

```yaml
template:
  id: storage/w25q64
  version: "1.0.0"
  status: experimental        # experimental | verified | deprecated
  license: "REQUIRED"
  source:
    datasheet: "REQUIRED: 文档名与修订号"
    supported_parts: ["REQUIRED: 完整型号"]
  compatibility:
    architecture: ["0.7"]
    language: c11
  required_interfaces:
    - {id: spi, operations: [init, transfer, lock, unlock]}
    - {id: cs, operations: [set_active, set_inactive]}
  parameters:
    - {name: capacity_bytes, type: integer, required: true, min: 1}
    - {name: page_size, type: integer, required: true, min: 1}
    - {name: sector_size, type: integer, required: true, min: 1}
    - {name: spi_mode, type: integer, required: true, enum: [0, 1, 2, 3]}
  features:
    available: [read, page_program, sector_erase, read_id]
  outputs:
    header: drv_w25q64.h
    source: drv_w25q64.c
  tests:
    unit: tests/test_w25q64.c
    hardware: tests/hardware_test_plan.md
```

模板还必须定义：错误码映射、init/deinit、资源占用、并发策略、执行上下文、超时、功能开关、测试证据、器件修订差异。

## 6.3 BSP 抽象接口

```c
#include <stddef.h>
#include <stdint.h>

typedef struct {
    void *context;
    int (*transfer)(void *context, const uint8_t *tx,
                    uint8_t *rx, size_t length, uint32_t timeout_ms);
    int (*lock)(void *context, uint32_t timeout_ms);
    void (*unlock)(void *context);
} drv_spi_bus_t;

typedef struct {
    void *context;
    void (*set_active)(void *context);
    void (*set_inactive)(void *context);
} drv_chip_select_t;
```

HAL 句柄由 BSP Adapter 持有。Driver 模板不得 `#include "main.h"` 直接取全局句柄。阻塞接口默认仅允许 Task 上下文；ISR-safe 接口必须单独声明并通过上下文校验。

## 6.4 绑定与生成规则

1. `template` 必须存在于 manifest 且版本精确匹配，不得自动选择“最新版”。
2. `bus.logical_resource` 必须在 `hardware` 中声明且经 `.ioc` 校验。
3. CS、RESET、IRQ 等资源逐一绑定，不允许自动猜测。
4. 模板要求的 BSP 操作必须全部存在，且签名、同步语义、执行上下文兼容。
5. 依赖必须满足第 2 章分层与运行时约束。
6. `features` 只能启用模板声明的功能。
7. 参数缺失、越界或互斥条件冲突时停止生成。
8. 相同输入、模板与生成器版本必须渲染出相同文件；先写临时目录，验证后提交。

生成产物隔离：

```text
Driver/W25Q64/
├── generated/    # 生成器独占
│   ├── drv_w25q64.c
│   └── drv_w25q64.h
└── user/         # 用户独占
    ├── drv_w25q64_port.c
    └── drv_w25q64_port.h
```

## 6.5 Lockfile

```yaml
lock:
  spec_version: "0.7"
  generator_version: "0.7.0"
  input:
    project_yaml_sha256: "..."
    hardware_map_sha256: "..."
  templates:
    - {id: storage/w25q64, version: "1.0.0", content_sha256: "..."}
  toolchain:
    name: STM32CubeIDE
    version: "由用户或环境检测提供"
```

生成时间写入审计报告，但不参与内容哈希。模板内容哈希变化而版本号未变时，必须报告异常。

## 6.6 首个模板：W25Q64

范围：SPI 抽象、CS 控制、读 ID、读数据、页编程、扇区擦除、BUSY 轮询、超时、错误码。先用 mock BSP 做主机单测，再在指定板卡与完整型号上做硬件验证。

验收用例：

1. 读 ID 与预期器件不符时拒绝初始化。
2. 地址/长度越界拒绝；零长度行为明确。
3. 页边界写入正确拆分；擦除前置条件明确。
4. BUSY 轮询有超时；总线错误与设备超时区分。
5. CS 在成功、失败、超时路径均正确释放。
6. 并发访问受互斥保护；ISR 调用阻塞接口被拒绝。
7. 文档明确写入中断/掉电风险，不虚构原子性。
8. 编译、静态检查、mock 单测与硬件回读报告可追溯。

---

# 7. 校验体系

## 7.1 校验阶段

| 阶段 | 内容 | 允许状态 |
|---|---|---|
| YAML Parse | 语法、行列定位 | `PASS` / `FAIL` |
| Schema | 字段、类型、必填、枚举、未知字段 | `PASS` / `FAIL` |
| Semantic | 引用完整性（4.6） | `PASS` / `FAIL` |
| Hardware | 逻辑资源 ↔ IOC ↔ 能力库 | `PASS` / `FAIL` / `PARTIAL` / `NOT_RUN` |
| Architecture | 分层、反向依赖、循环依赖 | `PASS` / `FAIL` |
| Runtime | 上下文、ISR 安全、数据流 | `PASS` / `FAIL` |
| Template | 版本、参数、接口 | `PASS` / `FAIL` |
| File | 路径、归属、覆盖保护 | `PASS` / `FAIL` |
| Static | 静态分析 | `PASS` / `FAIL` / `NOT_RUN` |
| Unit Test | 主机单元测试 | `PASS` / `FAIL` / `NOT_RUN` |
| Build | 目标工具链编译 | `PASS` / `FAIL` / `NOT_RUN` |
| Hardware Test | 实板测试 | `PASS` / `FAIL` / `NOT_RUN` |

关键阶段（Parse/Schema/Semantic/Hardware/Architecture/Runtime/Template/File）失败时不提交生成结果，保留诊断报告。

## 7.2 规则清单

### 规格与语义（CFG）

| ID | 检查 | 严重级别 |
|---|---|---|
| CFG001 | YAML 语法错误 | ERROR |
| CFG002 | 必填字段缺失或类型错误 | ERROR |
| CFG003 | 出现未知字段 | WARNING（严格模式 ERROR） |
| CFG004 | 枚举值越界 | ERROR |
| CFG005 | `name` 重复 | ERROR |
| CFG006 | 引用不存在的模块/类型/队列/事件/计时器 | ERROR |
| CFG007 | `project.yaml` 缺少 `spec_version` 或版本不受支持 | ERROR |
| CFG008 | 示例值未替换（如 `REQUIRED`、尖括号占位） | ERROR |

### 架构与依赖（ARC）

| ID | 检查 | 严重级别 |
|---|---|---|
| ARC001 | 反向分层依赖 | ERROR |
| ARC002 | 循环依赖 | ERROR |
| ARC003 | 未声明的依赖 | ERROR |
| ARC004 | 模块层与类型不匹配（如 `BSP` + `application`） | ERROR |
| ARC005 | Application 直接调用 HAL/访问句柄 | ERROR |

### 运行时与上下文（RT）

| ID | 检查 | 严重级别 |
|---|---|---|
| RT001 | Task-only API 在 ISR 上下文被调用 | ERROR |
| RT002 | ISR 中执行阻塞调用 | ERROR |
| RT003 | ISR 直接调用 Service/Application | ERROR |
| RT004 | Queue 无消费者或生产者缺失 | WARNING |
| RT005 | Task `trigger` 引用无效 | ERROR |
| RT006 | DMA/Timer 回调上下文未声明 | ERROR |
| RT007 | 共享总线缺少互斥策略 | WARNING |
| RT008 | `runtime_flow` 出现非法跳转 | ERROR |

### 驱动模板（TPL）

| ID | 检查 | 严重级别 |
|---|---|---|
| TPL001 | 模板不存在 | ERROR |
| TPL002 | 模板版本不兼容 | ERROR |
| TPL003 | 必需参数缺失 | ERROR |
| TPL004 | 参数越界或冲突 | ERROR |
| TPL005 | BSP 接口不满足 | ERROR |
| TPL006 | 器件型号/数据手册不匹配 | ERROR |
| TPL007 | 执行上下文冲突 | ERROR |
| TPL008 | 生成路径冲突 | ERROR |
| TPL009 | 构建/测试失败 | ERROR（不得标记 `verified`） |
| TPL010 | 策略禁止未验证模板 | ERROR |

### 硬件（HW）

| ID | 检查 | 严重级别 | 失败状态 |
|---|---|---|---|
| HW001 | MCU 型号不一致 | ERROR | `FAIL` |
| HW002 | MCU 封装不一致 | ERROR | `FAIL` |
| HW003 | YAML 引用不存在的物理外设实例 | ERROR | `FAIL` |
| HW004 | 外设存在但未在 IOC 配置 | ERROR | `FAIL` |
| HW005 | 外设类型不匹配 | ERROR | `FAIL` |
| HW006 | 引脚映射不一致 | ERROR | `FAIL` |
| HW007 | 信号映射不一致 | ERROR | `FAIL` |
| HW008 | 引脚不支持目标功能 | ERROR（需 `OFFICIAL_VERIFIED`） | `FAIL` |
| HW009 | 引脚被多个互斥功能占用 | ERROR | `FAIL` |
| HW010 | DMA 需求未满足 | ERROR | `FAIL` |
| HW011 | NVIC 配置缺失或不匹配 | 按模块要求 | `FAIL` / `PARTIAL` |
| HW012 | 时钟不满足模块约束 | ERROR | `FAIL` |
| HW013 | IOC 资源未被 YAML 引用 | INFO | `PASS` |
| HW014 | IOC 字段未知 | WARNING | `PARTIAL` |
| HW015 | MCU 能力库缺失 | WARNING | `NOT_RUN` |
| HW016 | IOC 版本不受支持 | ERROR | `FAIL` / `PARTIAL` |
| HW017 | 解析结果含不确定字段 | WARNING | `PARTIAL` |
| HW018 | YAML 引用物理引脚但未提供信号约束 | WARNING | `PARTIAL` |
| HW019 | 引脚不属于当前封装 | ERROR | `FAIL` |
| HW020 | 逻辑资源重复绑定同一物理实例 | ERROR | `FAIL` |
| HW021 | 未提供可解析的 `.ioc`，硬件映射无从校验 | WARNING | `NOT_RUN` |

### 能力库（DB）与文件（FILE）

| ID | 检查 | 严重级别 |
|---|---|---|
| DB001 | 能力数据无来源或来源不可信，却用于硬性判定 | ERROR |
| DB002 | 能力库版本与报告不一致 | WARNING |
| DB003 | 能力数据与 IOC 冲突 | ERROR |
| FILE001 | 输出路径越界或路径穿越 | ERROR |
| FILE002 | 试图覆盖 CubeMX 管理文件 | ERROR |
| FILE003 | 试图覆盖用户文件 | ERROR |
| FILE004 | 目标文件已被外部修改（哈希不符） | ERROR |
| FILE005 | 非法删除文件或清理未知文件 | ERROR |

### 生成（GEN）

| ID | 检查 | 严重级别 |
|---|---|---|
| GEN001 | 生成计划存在输出路径冲突 | ERROR |
| GEN002 | 动作缺少输入/输出记录 | ERROR |
| GEN003 | 提交失败未回滚 | ERROR |
| GEN004 | 生成文件缺少可追溯头信息 | WARNING |

## 7.3 结果结构

每条规则输出统一结构：

```json
{
  "rule_id": "HW006",
  "severity": "ERROR",
  "status": "FAIL",
  "resource": "debug_uart",
  "message": "project.yaml pin mapping does not match IOC configuration.",
  "expected": "PA9",
  "actual": "PB6",
  "source": {
    "ioc_key": "PA9.Signal",
    "yaml_path": "hardware.peripherals[0].signals.tx"
  },
  "suggestion": "Review the UART TX pin mapping in CubeMX or project.yaml."
}
```

`suggestion` 只用于定位问题，不得在未经用户确认的情况下修改硬件配置。

---

# 8. 生成流程与安全

## 8.1 事务流程

```text
扫描目标工程与文件归属
        ↓
生成到 .stm32gen/staging/
        ↓
文件 / 依赖 / 硬件 / 编译检查
        ↓
比较目标文件旧哈希（检测外部修改）
        ↓
确认提交策略
        ↓
原子提交（失败回滚）
        ↓
写入 lockfile 与报告
```

强制要求：

1. 所有写入限制在配置的输出根目录内。
2. 拒绝路径穿越（如 `../../Core/main.c`）与符号链接越界。
3. 拒绝覆盖 CubeMX 文件与用户文件。
4. 记录旧哈希与新哈希；提交失败回滚本次写入。
5. 不自动清理未知文件。
6. `dry-run` 不修改目标工程。
7. 生成失败不得把半成品留在正式输出目录。
8. `.ioc` 在任何阶段都不得被修改；未来若增加 IOC 写入能力，必须作为独立、显式授权、带 diff/备份/确认/回滚的命令，不得混入 `parse` 或 `validate`。

## 8.2 幂等与可重复

- 生成时间不参与内容哈希，仅写入审计报告。
- 文件顺序、缩进、换行符必须确定。
- 模板内容哈希与版本号不一致时拒绝生成并报告（TPL）。

---

# 9. CLI

## 9.1 命令

```bash
# 规格
stm32gen validate ./project.yaml
stm32gen analyze ./project.yaml [--ioc ./MyBoard.ioc]

# IOC 解析（只读）
stm32gen ioc parse   ./MyBoard.ioc
stm32gen ioc map     ./MyBoard.ioc --format yaml|json
stm32gen ioc inspect ./MyBoard.ioc

# 硬件交叉校验
stm32gen hardware validate --project ./project.yaml --ioc ./MyBoard.ioc
stm32gen hardware report   --project ./project.yaml --ioc ./MyBoard.ioc --format markdown|json

# 生成
stm32gen plan     ./project.yaml --ioc ./MyBoard.ioc --dry-run
stm32gen generate ./project.yaml --ioc ./MyBoard.ioc
stm32gen build    ./project.yaml

# 模板
stm32gen template list
stm32gen template show storage/w25q64
stm32gen template diff storage/w25q64 --from 1.0.0 --to 1.0.1
```

`stm32gen validate|analyze|plan|generate|build` 为兼容入口，等价于 `spec` 命名空间下的同名命令。

## 9.2 退出码

| 退出码 | 含义 |
|---|---|
| 0 | 成功，无阻断错误 |
| 1 | 输入或解析错误（文件缺失、YAML/IOC 语法错误） |
| 2 | 规格、架构、运行时或硬件校验失败 |
| 3 | 能力库缺失或验证不完整（严格模式下视为失败） |
| 4 | 生成器内部错误 |
| 5 | 编译或测试失败 |

退出码必须稳定，不得因日志级别或报告格式改变。

---

# 10. 报告

## 10.1 输出位置

```text
build/reports/
├── ioc_parse_report.json
├── hardware_resource_map.json
├── hardware_validation_report.json
├── hardware_validation_report.md
├── validation_report.json
├── validation_report.md
├── dependency_graph.json
├── runtime_graph.json
└── generation_manifest.json
```

## 10.2 必含字段

JSON 报告必须包含：

1. 项目标识与 `spec_version`。
2. 生成器版本、模板版本、规则集版本、报告 schema 版本。
3. 输入文件路径与 SHA-256（`project.yaml`、`.ioc`）。
4. CubeMX / IOC 版本识别结果与解析状态。
5. MCU 能力库版本、来源与可信度。
6. 已识别资源、未识别字段。
7. 全部 `ERROR` / `WARNING` / `NOT_RUN` / `PARTIAL` 条目（含 `rule_id`、`status`、`source`）。
8. 整体状态（`PASS` / `PASS_WITH_WARNINGS` / `BLOCKED`）。
9. 时间戳（仅审计，不参与哈希）。

## 10.3 Markdown 摘要模板

```markdown
# Hardware Validation Report

## Summary
- MCU: STM32G431CBTx
- IOC Parse: PARTIAL
- Hardware Validation: FAIL
- Errors: 1
- Warnings: 2
- Not Run: 1

## Resource Mapping
| Logical Name | Resource | IOC Status | Validation |
|---|---|---|---|
| debug_uart | USART1 | Configured | PASS |
| flash_spi | SPI1 | Configured | PASS |

## Errors
- HW006: UART TX pin mapping mismatch.

## Warnings
- HW014: Unknown IOC field retained.
- HW017: Clock tree partially parsed.

## Not Run
- MCU package capability database is unavailable.
```

---

# 11. 测试策略

| 类别 | 覆盖内容 |
|---|---|
| Parser 单元测试 | 键值、空行注释、列表、点号键、重复键、非法行、未知字段、换行符、编码异常、未知版本 |
| Hardware Model 测试 | MCU 标识、引脚信号、外设归一化、时钟、DMA、NVIC、状态传播 |
| Cross Validator 测试 | 一致、缺实例、未配置、引脚/信号不一致、GPIO 复用冲突、DMA、时钟、型号/封装、降级为 `NOT_RUN` |
| Generator 单元测试 | YAML、Schema、依赖图、循环依赖、参数绑定、版本、路径安全、文件冲突、哈希 |
| Golden File 测试 | 固定规格 + 模板，比对完整输出目录 |
| Mock BSP 测试 | Driver 在主机环境用 mock SPI/I2C/UART 验证 |
| Cross Compile | 在用户提供的工具链下编译；缺失则 `NOT_RUN` |
| HIL | 记录 MCU、PCB 版本、器件型号、步骤与结果 |

Golden File 目录约定：

```text
tests/fixtures/ioc/
└── stm32g431_basic/
    ├── project.ioc
    ├── expected_resource_map.json
    └── expected_diagnostics.json
```

新增系列的准入条件：官方资料核验、至少一个真实 IOC fixture、解析结果人工抽查、能力库测试、交叉验证测试、兼容性记录。

---

# 12. 里程碑与验收

## 12.1 里程碑

### M1 确定性核心

交付：CLI 骨架、`project.yaml` Loader、YAML 语法校验、JSON Schema 校验、结构化错误、`validate`。

验收：能定位到文件与行列；必填/类型/枚举错误全部检出。

### M2 语义与架构分析

交付：引用完整性、分层校验、循环依赖、依赖图导出、Task/Queue/Event 引用检查、API Context 基础校验。

验收：反向依赖与循环依赖可稳定检出并给出定位信息。

### M3 IOC Parser

交付：Loader、版本识别、Lexer、Parser、Normalizer、原始数据保留、错误行定位。

验收：目标版本 `.ioc` 可稳定读取；未知字段零丢失。

### M4 硬件资源模型与能力库

交付：`HardwareResourceMap`、JSON Schema、引脚/外设/时钟/DMA/NVIC 映射、能力库接口与来源追踪。

验收：同输入产生相同映射；未知数据不冒充事实。

### M5 硬件交叉校验与报告

交付：HW001–HW020、引脚/外设/DMA/时钟冲突检测、JSON + Markdown 报告、缺失降级。

验收：典型冲突可检出并定位到 IOC 键与 YAML 路径。

### M6 模板引擎与驱动生成

交付：manifest、版本锁定、参数绑定、Renderer、Golden File。

验收：参数缺失即停止；相同输入输出一致。

### M7 安全生成

交付：Generation Plan、staging、路径与归属保护、dry-run、原子提交与回滚、lockfile。

验收：不覆盖任何受保护文件；dry-run 零写入。

### M8 工具链验证与回归

交付：静态检查接口、单元测试执行、构建适配、真实工程 fixture、兼容矩阵、限制清单。

验收：能区分 `PASS` / `FAIL` / `PARTIAL` / `NOT_RUN`；失败不产生正式输出。

## 12.2 统一验收清单

```text
规格层
[ ] 能加载 spec_version 0.7 的 project.yaml
[ ] YAML 错误定位到文件、行、列
[ ] Schema 错误包含字段路径
[ ] 未知字段被报告而非静默丢弃
[ ] 不存在的模块/类型/队列/事件被检出
[ ] 反向分层依赖被检出
[ ] 循环依赖被检出
[ ] Task/Queue/Event/Timer 引用被检出
[ ] API Context 冲突被检出
[ ] 未声明的依赖被检出

硬件层
[ ] 能读取指定范围的 CubeMX .ioc
[ ] 能报告 IOC / CubeMX 版本兼容状态
[ ] 未知 IOC 字段保留并报告
[ ] 能提取 MCU 型号与封装（文件提供时）
[ ] 能提取已支持的 GPIO/引脚与外设信号映射
[ ] 能提取 UART/SPI/I2C/CAN/ADC/TIMER 配置
[ ] 能提取时钟信息，不可计算时明确标记
[ ] 能提取 DMA 与 NVIC 信息
[ ] 能生成标准 HardwareResourceMap
[ ] 能查询版本化 MCU 能力库并记录可信度
[ ] 能执行 project.yaml ↔ IOC 交叉验证
[ ] 能检出引脚、外设、DMA、时钟冲突
[ ] 能力库缺失时降级为 NOT_RUN / PARTIAL

模板与生成层
[ ] 模板版本可解析并锁定
[ ] 参数、器件型号、数据手册可核验
[ ] BSP 接口映射与 IOC 一致
[ ] 缺失参数即停止，不猜测
[ ] 渲染结果可重复
[ ] Generation Plan 可预览
[ ] dry-run 不修改目标工程
[ ] 不覆盖 CubeMX / User 文件
[ ] 生成结果含 manifest 与哈希
[ ] 报告区分 PASS/FAIL/PARTIAL/NOT_RUN
[ ] 验证失败时阻断受影响模块生成
[ ] 全流程不修改原始 .ioc 与 CubeMX 管理文件
[ ] 具备 Parser 单测、Golden File 与真实工程 fixture
```

---

# 13. 路线图

| 版本 | 主题 | 关键能力 |
|---|---|---|
| **V0.7（本文）** | 单一权威规范 | 统一 Schema、IOC 解析、硬件交叉校验、模板库、生成与报告 |
| V0.8 | 板级描述与电气约束 | `board.yaml`、外部器件、电压域、上拉/下拉、共享总线、`project.yaml` / `.ioc` / `board.yaml` 三方一致性 |
| V0.9 | 增量更新与代码审查 | 仅更新受影响模块、升级差异报告、依赖/API/命名/分层检查、CI 集成 |
| V1.0 | 端到端交付 | 需求 → 规格 → 硬件校验 → 生成 → 构建 → 测试 → 审查 → 可交付固件工程 |

明确不承诺：全系列 STM32 与全部 CubeMX 版本无条件兼容；自动修改 `.ioc`；自动推断 PCB 连接；无监督从数据手册提取全部芯片能力；无人审核的自动烧录与部署。

---

# 附录 A：冲突裁决与去重记录

| # | 冲突点 | 历史写法 | V0.7 裁决 | 理由 |
|---|---|---|---|---|
| A-1 | MCU 型号字段 | V0.2 `mcu.part_number`；V0.3 `mcu.model` | 统一 `mcu.part_number` | 语义明确，与订货型号一致 |
| A-2 | 规范版本位置 | V0.2 `project.version: 0.2`；V0.5 报告 `spec_version` | 顶层 `spec_version`；`project.version` 仅表示项目版本 | 两者语义不同，混用会导致规范演进误伤项目版本 |
| A-3 | 顶层 `dependencies` | V0.2 顶层存在 `dependencies`；V0.3/V0.5 只在 `modules[].depends_on` | 删除顶层段，仅保留 `modules[].depends_on` | 单一事实来源，避免双写不一致 |
| A-4 | 模块硬件绑定 | V0.2 `hardware: [debug_uart]` 与 `hardware: {bus: flash_spi}` 并存 | 模块级 `hardware` 固定为逻辑资源名列表；总线绑定移至 `drivers[].bus` | 列表可用同一套 Schema 校验，映射关系不重复 |
| A-5 | GPIO 物理引脚 | V0.2 `port` + `pin`；V0.6 `cubemx_pin`/`PB5` | 统一 `cubemx_pin: PB5`；`port`+`pin` 为受控别名，两者不得同时出现 | 引脚是全系统比对键，必须唯一形态 |
| A-6 | 层名大小写 | V0.1 `Application`；V0.3 `layer: BSP` | 枚举固定大写：`BSP`、`Driver`、`Service`、`Application` | 大小写不一致会导致依赖图节点分裂 |
| A-7 | 严重级别与状态混用 | V0.6 把 `PARTIAL`、`NOT_RUN` 列入严重级别 | 拆为 `severity`（ERROR/WARNING/INFO）与 `status`（PASS/FAIL/PARTIAL/NOT_RUN） | “未执行”不等于“失败”，也不等于“通过” |
| A-8 | 硬件规则编号 | V0.6 `HW001`–`HW018` | 保留原编号，新增 `HW019`–`HW021` | 保持历史报告可比性 |
| A-9 | 模板错误码 | V0.4 `TPL001`–`TPL010` | 原样保留 | 已形成稳定语义 |
| A-10 | CLI 命名 | V0.5 `validate/plan/generate`；V0.6 `ioc parse/hardware validate` | 顶层保留兼容命令，新增 `ioc`、`hardware`、`template` 命名空间 | 既避免破坏已有脚本，又保持职责分组 |
| A-11 | 退出码 | V0.6 定义 0–4 | 扩展为 0–5，新增 5 = 编译或测试失败 | 生成后阶段需要独立可判别结果 |
| A-12 | 调度器枚举 | V0.3 `cmsis_rtos` | 统一 `cmsis_rtos2` | 与现行 CMSIS-RTOS API 版本对应 |
| A-13 | 回调上下文写法 | V0.3 `context: isr`（标量）；API 为列表 | 两者均用列表；回调必须恰好一个元素 | 语法统一，便于 Schema 与上下文校验 |
| A-14 | 报告目录 | V0.5 `output/reports/`；V0.6 `build/reports/` | 统一 `build/reports/` | 与构建产物同源，便于 CI 收集 |
| A-15 | 路线图 | V0.1：V0.7 代码检查、V0.8 增量更新；V0.6：V0.7 板级描述 | V0.8 板级描述，V0.9 增量与审查，V1.0 端到端 | 先补事实来源（板级），再做效率优化（增量） |
| A-16 | 校验阶段命名 | V0.5 十二阶段表 | 原样采用为唯一阶段清单 | 已是覆盖最完整的定义 |
| A-17 | 生成器工具目录 | V0.5 与 V0.6 各自一套 | 合并为一份（3.1），`hardware/` 并入 | 同一工具不应有两套目录描述 |
| A-18 | 示例数值地位 | 多个版本示例中出现具体引脚与频率 | 全部标注为格式示意 | 防止示例被当成真实工程事实 |

---

# 附录 B：枚举与字段字典

| 类别 | 取值 |
|---|---|
| `layer` | `BSP`、`Driver`、`Service`、`Application` |
| 模块 `type` | `peripheral`、`device`、`service`、`application`、`middleware` |
| 硬件 `type` | `uart`、`spi`、`i2c`、`can`、`adc`、`timer`、`pwm`、`gpio`、`usb`、`ethernet` |
| 参数 `direction` | `input`、`output`、`inout` |
| 执行上下文 | `startup`、`task`、`isr`、`callback` |
| `scheduler.type` | `freertos`、`cmsis_rtos2`、`super_loop`、`bare_metal` |
| `tasks[].priority` | `idle`、`low`、`normal`、`high`、`realtime` |
| `tasks[].trigger.type` | `none`、`queue`、`event`、`timer` |
| `queues[].mode` | `fifo`、`lifo` |
| `events[].type` | `bitmask` |
| `semaphores[].type` | `binary`、`counting` |
| `timers[].type` | `software`、`hardware` |
| `timers[].mode` | `periodic`、`oneshot` |
| `dma[].direction` | `peripheral_to_memory`、`memory_to_peripheral`、`memory_to_memory` |
| `dma[].mode` | `normal`、`circular` |
| 模板 `status` | `experimental`、`verified`、`deprecated` |
| 解析状态 | `CONFIRMED`、`PARTIAL`、`UNKNOWN`、`INVALID`、`UNSUPPORTED` |
| 检查状态 | `PASS`、`FAIL`、`PARTIAL`、`NOT_RUN` |
| 严重级别 | `ERROR`、`WARNING`、`INFO` |
| 可信度 | `OFFICIAL_VERIFIED`、`TOOL_EXTRACTED`、`COMMUNITY_SOURCE`、`UNKNOWN` |
| 规则前缀 | `CFG`、`ARC`、`RT`、`TPL`、`HW`、`DB`、`FILE`、`GEN` |

---

# 附录 C：旧版本到 V0.7 的迁移

| 旧写法 | V0.7 写法 | 说明 |
|---|---|---|
| `project.version: 0.2`（作为规范版本） | 顶层 `spec_version: "0.7"` | 项目版本独立 |
| `project.mcu.model` | `project.mcu.part_number` | 字段改名 |
| 顶层 `dependencies:` | `modules[].depends_on` | 段删除 |
| `gpio[].port: GPIOB` + `pin: GPIO_PIN_5` | `gpio[].cubemx_pin: PB5` | 单字段 |
| `modules[].hardware: {bus: flash_spi}` | `drivers[].bus.logical_resource` | 驱动绑定归属变化 |
| `callback[].context: isr` | `callback[].context: [isr]` | 统一列表 |
| `scheduler.type: cmsis_rtos` | `scheduler.type: cmsis_rtos2` | 枚举更新 |
| 报告 `severity: PARTIAL` | `status: PARTIAL` | 维度拆分 |
| `output/reports/` | `build/reports/` | 路径统一 |
| `stm32gen hardware validate` 外单独 `analyze --ioc` | 两者均合法 | 保留兼容 |

---

**STM32 AI Project Specification V0.7 — 单一权威规范**

> 核心不是“能生成多少代码”，而是**能准确区分已确认的硬件事实、芯片能力、软件意图与未知信息，并在生成前发现它们之间的冲突**。
