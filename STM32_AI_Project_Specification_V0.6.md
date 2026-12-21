# STM32 AI Project Specification V0.6
## CubeMX IOC Parser & Hardware Resource Mapping Engine

- **项目名称**：STM32 AI Project
- **规范版本**：V0.6
- **版本主题**：CubeMX `.ioc` 解析与硬件资源映射
- **文档状态**：设计规范
- **前置版本**：V0.5 — AI Generator Engine
- **目标**：将 CubeMX 硬件配置转化为可验证、可追溯的 Hardware Resource Map，并与 `project.yaml` 进行交叉校验。

---

# 1. V0.6 的定位

V0.5 建立了生成器核心流程：

```text
project.yaml
    ↓
Schema / Semantic Validation
    ↓
Architecture Analysis
    ↓
Template Resolution
    ↓
Generation Planning
    ↓
Code Generation
    ↓
Validation
```

但 V0.5 仍然缺少一个关键事实来源：**工程实际配置了哪些硬件资源？**

V0.6 引入 CubeMX IOC Parser：

```text
                 ┌────────────────────┐
                 │ STM32CubeMX .ioc   │
                 └─────────┬──────────┘
                           ↓
                 ┌────────────────────┐
                 │ IOC Parser         │
                 │ 语法解析 / 版本识别 │
                 └─────────┬──────────┘
                           ↓
                 ┌────────────────────┐
                 │ Hardware Resource  │
                 │ Map                │
                 └─────────┬──────────┘
                           │
          ┌────────────────┴────────────────┐
          ↓                                 ↓
┌────────────────────┐           ┌────────────────────┐
│ MCU Capability DB  │           │ project.yaml       │
│ 芯片能力数据库      │           │ 软件资源声明        │
└─────────┬──────────┘           └─────────┬──────────┘
          └────────────────┬──────────────┘
                           ↓
                 ┌────────────────────┐
                 │ Hardware Cross     │
                 │ Validator          │
                 └─────────┬──────────┘
                           ↓
                 ┌────────────────────┐
                 │ Resource Report    │
                 │ Conflict / Warning │
                 └────────────────────┘
```

V0.6 的主要交付物不是固件代码，而是：

1. `.ioc` 文件解析器。
2. 标准化硬件资源模型。
3. MCU 能力数据库接口。
4. `project.yaml` 硬件声明交叉验证器。
5. 硬件资源映射报告。
6. IOC 解析与校验测试集。

## 1.1 三种数据来源必须区分

| 数据来源 | 能够提供什么 | 不能假定它提供什么 |
|---|---|---|
| `.ioc` | CubeMX 工程中已声明的 MCU、引脚、外设模式、时钟、DMA、NVIC 等配置 | 未配置资源的实际用途、板上电路连接、外部器件型号 |
| MCU Capability DB | 芯片封装、引脚复用能力、外设实例、DMA/中断等芯片能力 | 当前工程实际启用了什么 |
| `project.yaml` | 软件模块希望使用的逻辑资源、模块依赖与运行需求 | 未经验证的真实引脚、时钟或外设配置 |

特别注意：

- `.ioc` 中出现某项配置，不代表板上一定连接了对应外部器件。
- MCU 支持某个外设功能，不代表当前封装或当前引脚配置能够使用它。
- `project.yaml` 声明 `debug_uart`，不代表 `USART1` 已经在 CubeMX 中配置成功。
- 解析器不得将推测结果写成已确认事实。

---

# 2. V0.6 范围

## 2.1 必须实现

| 模块 | 说明 |
|---|---|
| IOC File Loader | 读取 `.ioc` 文件、编码与路径检查 |
| IOC Version Detector | 识别 CubeMX 版本及解析器兼容范围 |
| IOC Parser | 解析键值、列表、引脚与外设配置 |
| Raw Config Store | 保留原始键值，便于诊断和兼容 |
| Hardware Resource Model | 转换为统一硬件资源模型 |
| MCU Capability DB Interface | 查询芯片和封装能力 |
| Pin / Peripheral Mapper | 建立引脚、外设实例、信号映射 |
| Clock Analyzer | 解析并检查时钟配置 |
| DMA / NVIC Analyzer | 提取 DMA 和中断配置 |
| Cross Validator | 对照 `project.yaml` 检查资源声明 |
| Conflict Detector | 检测资源重复占用、无效映射和配置冲突 |
| Report Generator | 输出 JSON 与 Markdown 报告 |

## 2.2 暂不实现

- 自动修改 `.ioc` 文件。
- 自动替用户决定引脚分配。
- 自动推断 PCB 走线和外部电路连接。
- 自动从任意数据手册中无监督提取全部芯片能力。
- 对所有 STM32 系列和所有 CubeMX 版本作无条件兼容承诺。
- 自动生成或修改 CubeMX 的 `Core/`、`Drivers/` 等受管理文件。
- 仅凭 `.ioc` 推断外设驱动的完整协议、时序和电气特性。

这些能力应作为后续版本或独立工具能力规划。

---

# 3. 工程目录扩展

在 V0.5 的生成器目录基础上增加：

```text
stm32-ai-generator/
├── app/
│   └── cli/
├── core/
│   ├── project/
│   ├── specification/
│   ├── analyzer/
│   ├── template/
│   ├── generator/
│   └── validator/
├── hardware/
│   ├── ioc/
│   │   ├── loader.py
│   │   ├── version.py
│   │   ├── lexer.py
│   │   ├── parser.py
│   │   ├── normalizer.py
│   │   └── models.py
│   ├── resource/
│   │   ├── pin_mapper.py
│   │   ├── peripheral_mapper.py
│   │   ├── clock_analyzer.py
│   │   ├── dma_analyzer.py
│   │   └── nvic_analyzer.py
│   ├── database/
│   │   ├── interface.py
│   │   ├── registry.py
│   │   └── providers/
│   └── validator/
│       ├── cross_validator.py
│       ├── pin_conflict.py
│       ├── peripheral_conflict.py
│       └── diagnostics.py
├── schemas/
│   ├── project.schema.json
│   └── hardware-resource.schema.json
├── database/
│   └── mcu/
├── tests/
│   ├── fixtures/
│   │   └── ioc/
│   ├── parser/
│   ├── resource/
│   └── validator/
├── examples/
│   ├── project.yaml
│   └── reports/
├── docs/
├── pyproject.toml
└── README.md
```

注意：这里是 **STM32 AI Generator 工具自身的目录**，不是生成出来的 STM32 固件工程目录。

---

# 4. IOC Parser 设计

## 4.1 输入与输出

输入：

```text
MyBoard.ioc
```

输出分为两层：

1. `RawIOCConfig`：保留解析出的原始键值与原始字符串。
2. `HardwareResourceMap`：将已识别的配置转换为标准化硬件模型。

解析过程：

```text
.ioc file
   ↓
File Loader
   ↓
Raw Text
   ↓
Lexical / Key-Value Parser
   ↓
Raw IOC Config
   ↓
Version-Aware Normalizer
   ↓
Hardware Resource Map
```

Parser 不应直接把所有 IOC 键值硬编码到业务逻辑中。应将“语法读取”和“语义解释”分离。

## 4.2 IOC 文件解析要求

至少支持：

- `key=value` 格式。
- 空行。
- 注释行。
- 带点号的复合键。
- 列表形式的值。
- 值中包含逗号、冒号或空格的情况。
- 未识别键的原样保留。
- 重复键检测。
- 无效行定位和错误报告。

不得简单地假设每个值都能用逗号无条件拆分。应根据已知字段的语义定义解析策略。

示意：

```ini
Mcu.Name=STM32G431CBTx
Mcu.Package=LQFP48
ProjectManager.TargetToolchain=STM32CubeIDE
PA9.Signal=USART1_TX
PA10.Signal=USART1_RX
USART1.Mode=Asynchronous
```

以上只是格式示意，不是对所有 CubeMX 版本的完整字段承诺。实际字段应由版本化 fixture 和解析规则确认。

## 4.3 版本兼容

建立解析器兼容矩阵：

| IOC / CubeMX 版本 | Parser 支持状态 | 处理策略 |
|---|---|---|
| 已测试版本 | SUPPORTED | 正常解析 |
| 已知但未完整测试 | PARTIAL | 解析已知字段并提示 |
| 未知版本 | UNKNOWN | 保留原始数据，限制语义结论 |
| 不兼容版本 | UNSUPPORTED | 停止硬件交叉验证或要求升级解析器 |

规则：

- 不得仅根据文件中某个字段推测完整 CubeMX 版本。
- 版本识别不确定时，标记 `UNKNOWN`。
- 未知字段必须保留，不允许静默丢弃。
- 新版本新增字段不应导致整个文件必然无法读取；但相关语义未验证前不得当作已确认资源。
- 解析器版本、规则集版本和 IOC 版本必须写入报告。

## 4.4 解析结果状态

每项解析结果应具有状态：

- `CONFIRMED`：由已支持规则可靠解析。
- `PARTIAL`：只识别了部分信息。
- `UNKNOWN`：无法确认语义。
- `INVALID`：字段格式或内容不合法。
- `UNSUPPORTED`：当前解析器明确不支持。

---

# 5. Hardware Resource Map 数据模型

## 5.1 顶层结构

建议统一模型：

```yaml
schema_version: "1.0"

source:
  ioc_file: "MyBoard.ioc"
  cubemx_version: "unknown"
  parser_version: "0.6.0"
  parse_status: "PARTIAL"

mcu:
  name: "STM32G431CBTx"
  family: "STM32G4"
  package: "LQFP48"
  source_status: "CONFIRMED"

pins: []
peripherals: []
clocks: {}
dma: []
interrupts: []
constraints: []
diagnostics: []
```

字段值必须来自实际解析结果或能力数据库。示例值不能直接当成真实工程配置。

## 5.2 Pin Resource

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

要求：

- `name`：MCU 引脚名。
- `mode`：GPIO 模式。
- `signal`：引脚信号。
- `peripheral`：关联外设实例。
- `alternate_function`：只有 IOC 或可信能力数据库明确提供时才填写。
- `source_key`：原始 IOC 字段来源。
- `status`：解析置信状态。

不能因 `PA9.Signal=USART1_TX` 就自行猜测 AF 编号。

## 5.3 Peripheral Resource

```yaml
peripherals:
  - name: "USART1"
    type: "UART"
    enabled: true
    mode: "Asynchronous"
    signals:
      - "USART1_TX"
      - "USART1_RX"
    pins:
      - "PA9"
      - "PA10"
    clock_domain: null
    status: "CONFIRMED"
```

外设类型统一映射建议：

| IOC / MCU 术语 | 标准类型 |
|---|---|
| USART / UART | UART |
| SPI | SPI |
| I2C | I2C |
| FDCAN / CAN | CAN |
| ADC | ADC |
| TIM | TIMER |
| GPIO | GPIO |
| USB | USB |
| ETH | ETHERNET |

保留原始实例名和原始类型，标准化类型只用于跨系列统一处理。

## 5.4 Clock Resource

```yaml
clocks:
  source_status: "PARTIAL"
  system_clock_hz: null
  hclk_hz: null
  pclk1_hz: null
  pclk2_hz: null
  oscillator:
    source: null
    frequency_hz: null
  pll:
    enabled: null
    source: null
    m: null
    n: null
    p: null
    q: null
    r: null
```

要求：

- 只在能够从 IOC 字段和已验证规则计算时输出频率。
- 不完整时保留 `null` 并标记 `PARTIAL`。
- 不得用 MCU 最大频率替代当前配置频率。
- 不得仅凭 MCU 型号推断板载晶振频率。
- 频率计算应考虑对应系列的时钟树规则和分频器定义。

## 5.5 DMA Resource

```yaml
dma:
  - name: "DMA1_Channel1"
    request: null
    peripheral: "ADC1"
    direction: "PERIPHERAL_TO_MEMORY"
    mode: "CIRCULAR"
    priority: null
    status: "PARTIAL"
```

不同 STM32 系列的 DMA 架构差异很大，可能使用 DMA Channel、Stream、DMAMUX 或其他机制。数据模型应保留原始结构，不能将所有系列强行映射成同一种硬件拓扑。

## 5.6 Interrupt / NVIC Resource

```yaml
interrupts:
  - name: "USART1_IRQn"
    peripheral: "USART1"
    enabled: true
    preemption_priority: null
    subpriority: null
    handler_name: null
    status: "PARTIAL"
```

注意：

- IOC 中断配置与最终生成代码中的 IRQ Handler 实现是两种不同信息。
- 不得仅凭 NVIC 配置断言用户已经实现中断处理函数。
- 优先级字段应遵循具体 MCU 系列和 HAL/CMSIS 配置语义。

---

# 6. MCU Capability Database

## 6.1 为什么需要能力数据库

`.ioc` 能说明工程声明了什么，但它不一定完整说明芯片允许什么。

例如：

- 某引脚是否支持指定外设信号。
- 某封装是否引出了该引脚。
- 某外设实例是否存在于该型号。
- 某系列 DMA 请求与通道的合法关系。
- 某时钟源或分频组合是否合法。

这些信息应来自版本化的 MCU 能力数据库，并最终可追溯到可信的 ST 官方资料或经过验证的数据源。

## 6.2 数据库接口

建议抽象接口：

```python
class McuCapabilityProvider:
    def get_device(self, mcu_name: str):
        ...

    def get_package(self, mcu_name: str):
        ...

    def get_pin_capabilities(self, mcu_name: str, pin_name: str):
        ...

    def get_peripherals(self, mcu_name: str):
        ...

    def get_signal_mapping(self, mcu_name: str, pin_name: str):
        ...

    def get_dma_capabilities(self, mcu_name: str):
        ...
```

这是接口示意，具体实现可以是 JSON 数据库、SQLite 或其他只读数据源。

## 6.3 数据来源与可信度

每条能力数据至少记录：

```yaml
provenance:
  source_type: "ST_DATASHEET"
  document: "device datasheet"
  revision: null
  page: null
  verified_by: null
  verified_date: null
```

可信度级别：

- `OFFICIAL_VERIFIED`：已对照 ST 官方资料核验。
- `TOOL_EXTRACTED`：由工具提取，尚未人工或自动规则复核。
- `COMMUNITY_SOURCE`：第三方来源。
- `UNKNOWN`：来源未知。

默认只有 `OFFICIAL_VERIFIED` 或明确批准的来源可用于硬性芯片能力判定。其他来源只能生成警告，不能作为唯一依据拒绝资源配置。

## 6.4 数据库缺失时

如果没有对应 MCU 或封装的数据：

- 仍可解析 IOC 原始配置。
- 可以输出 IOC 中明确声明的资源。
- 不得执行需要芯片能力数据库才能完成的强校验。
- 相关检查标记 `NOT_RUN` 或 `PARTIAL`。
- 报告中明确列出缺少的数据库条目。

---

# 7. project.yaml 硬件声明与映射规则

## 7.1 逻辑资源与物理实例分离

推荐写法：

```yaml
hardware:
  peripherals:
    - name: debug_uart
      type: uart
      cubemx_instance: USART1

    - name: flash_spi
      type: spi
      cubemx_instance: SPI1

  gpio:
    - name: led_status
      cubemx_pin: PB5
      mode: output
```

这里：

- `debug_uart` 是软件逻辑资源名。
- `USART1` 是 CubeMX 外设实例名。
- `led_status` 是软件逻辑 GPIO 名。
- `PB5` 是物理 MCU 引脚名。

上层模块依赖 `debug_uart`，不应直接依赖 `USART1`。

## 7.2 推荐增加显式映射字段

对于 UART 等多信号外设，可以增加：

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
```

对于 SPI：

```yaml
hardware:
  peripherals:
    - name: flash_spi
      type: spi
      cubemx_instance: SPI1
      signals:
        sck: PA5
        miso: PA6
        mosi: PA7
      requirements:
        mode: master
```

以上只是 schema 设计示例。实际引脚和实例必须由工程 IOC 与 MCU 能力数据验证。

## 7.3 映射规则

| 检查项 | 规则 |
|---|---|
| 外设实例存在 | IOC 与 MCU 数据库中应存在对应实例 |
| 外设已配置 | IOC 应显示该实例已启用或配置 |
| 外设类型一致 | YAML 类型必须与实例实际类型兼容 |
| 引脚一致 | YAML 指定的引脚必须与 IOC 映射一致 |
| 信号一致 | TX/RX/SCK/MISO/MOSI 等信号必须匹配 |
| GPIO 模式一致 | 输出、输入、模拟、复用等模式必须兼容 |
| 引脚能力 | 需要能力数据库确认封装与 AF 能力 |
| 重复占用 | 同一物理引脚不得被互斥功能同时占用 |
| 时钟需求 | 模块声明的最低时钟需求必须满足当前配置 |
| DMA 需求 | 若模块要求 DMA，必须验证实际 DMA 资源映射 |

## 7.4 未声明资源策略

IOC 中存在、但 `project.yaml` 没有引用的外设：

- 默认标记为 `UNREFERENCED`。
- 不应自动删除或禁用。
- 可配置为 warning 或 info。

`project.yaml` 声明、但 IOC 未配置的资源：

- 默认是 `ERROR`。
- 阻止依赖该资源的代码生成。
- 不允许自动假定 CubeMX 会在后续生成时创建该资源。

---

# 8. 交叉验证规则

## 8.1 规则分类

| 规则 ID | 检查内容 | 默认等级 |
|---|---|---|
| HW001 | MCU 型号不一致 | ERROR |
| HW002 | MCU 封装不一致 | ERROR |
| HW003 | YAML 引用的外设实例不存在 | ERROR |
| HW004 | 外设存在但未在 IOC 配置 | ERROR |
| HW005 | 外设类型不匹配 | ERROR |
| HW006 | 引脚映射不一致 | ERROR |
| HW007 | 信号映射不一致 | ERROR |
| HW008 | 引脚不支持目标功能 | ERROR（需可信能力数据） |
| HW009 | 引脚被多个互斥功能占用 | ERROR |
| HW010 | DMA 需求未满足 | ERROR |
| HW011 | NVIC 配置缺失或不匹配 | 按模块要求决定 |
| HW012 | 时钟配置不满足模块约束 | ERROR |
| HW013 | IOC 存在未被 YAML 引用的资源 | INFO |
| HW014 | IOC 字段未知 | WARNING |
| HW015 | MCU 能力数据库缺失 | PARTIAL |
| HW016 | IOC 版本不受支持 | ERROR / PARTIAL |
| HW017 | 解析结果存在不确定字段 | WARNING |
| HW018 | YAML 引用物理引脚但未提供信号约束 | WARNING |

## 8.2 严重级别

- `ERROR`：资源声明冲突或无法满足，阻止相关生成。
- `WARNING`：存在风险或数据不完整，需要用户确认。
- `INFO`：提示，不影响生成。
- `NOT_RUN`：缺少必要数据，未执行检查。
- `PARTIAL`：只完成部分验证。

禁止把 `NOT_RUN` 伪装成 `PASS`。

## 8.3 验证结果

每条规则输出结构：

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

建议文本只能帮助定位问题，不得未经用户确认自动修改硬件配置。

---

# 9. 资源冲突检测

## 9.1 引脚冲突

检测：

- 同一物理引脚被两个逻辑资源同时占用。
- 外设信号与 GPIO 用途冲突。
- YAML 声明与 IOC 当前映射冲突。
- 引脚不属于当前 MCU 封装。
- 引脚复用功能不受当前芯片支持。

## 9.2 外设实例冲突

检测：

- 两个逻辑资源绑定同一个外设实例。
- 同一外设被不同模块声明为互不兼容的模式。
- 外设实例不存在或未配置。
- Driver 依赖的外设类型与 BSP 资源类型不一致。

同一外设被多个上层模块共享并不一定是冲突；应区分共享访问策略和硬件资源重复分配。

## 9.3 DMA 冲突

检测：

- 多个请求绑定到不可同时使用的 DMA 资源。
- YAML 需求与 IOC DMA 配置不一致。
- 当前 MCU DMA 架构不支持指定请求。
- DMA 方向、模式或数据宽度不满足模块约束（仅在数据可验证时）。

## 9.4 时钟约束

模块可以声明最低需求：

```yaml
requirements:
  clock:
    min_hz: 1000000
```

校验器应使用明确的时钟树规则计算当前配置，并保留计算来源。无法计算时标记 `NOT_RUN`，不能自行填入估算频率。

---

# 10. 与 V0.5 Generator Engine 的集成

V0.6 将硬件解析与交叉验证插入 V0.5 流水线：

```text
User Requirements
       ↓
project.yaml
       ↓
Schema Validator
       ↓
IOC Loader / Parser
       ↓
Hardware Resource Map
       ↓
MCU Capability Lookup
       ↓
Hardware Cross Validator
       ↓
Architecture / Runtime Analyzer
       ↓
Template Resolver
       ↓
Generation Planner
       ↓
Code Generator
       ↓
Code Validator
       ↓
Build / Test
       ↓
Report
```

生成前置条件：

1. IOC 文件存在且可读取。
2. MCU 型号识别结果与项目声明一致。
3. 目标模块依赖的硬件资源校验通过。
4. 不存在影响目标模块生成的 `ERROR`。
5. 关键硬件信息不能处于未确认状态。

可以允许与目标模块无关的 IOC warning 存在，但必须写入报告。

## 10.1 生成计划增加硬件来源

```yaml
generation_plan:
  hardware:
    source_ioc: "MyBoard.ioc"
    resource_map_version: "1.0"
    validation_status: "PASS"
    validated_resources:
      - "debug_uart"
      - "flash_spi"
```

---

# 11. CLI 命令设计

在 V0.5 命令基础上增加：

```bash
# 解析 IOC 文件
stm32gen ioc parse ./MyBoard.ioc

# 输出硬件资源映射
stm32gen ioc map ./MyBoard.ioc --format yaml

# 检查 IOC 解析兼容性
stm32gen ioc inspect ./MyBoard.ioc

# 对照 project.yaml 执行硬件校验
stm32gen hardware validate \
  --project ./project.yaml \
  --ioc ./MyBoard.ioc

# 输出硬件资源报告
stm32gen hardware report \
  --project ./project.yaml \
  --ioc ./MyBoard.ioc \
  --format markdown

# 只分析，不生成代码
stm32gen analyze ./project.yaml --ioc ./MyBoard.ioc

# 校验通过后生成
stm32gen generate ./project.yaml --ioc ./MyBoard.ioc
```

CLI 必须返回稳定退出码：

| 退出码 | 含义 |
|---|---|
| 0 | 成功，且无阻断错误 |
| 1 | 输入或解析错误 |
| 2 | 规格或硬件交叉验证失败 |
| 3 | 能力数据库缺失或验证不完整（可按严格模式配置） |
| 4 | 生成器内部错误 |

---

# 12. 报告格式

## 12.1 JSON 报告

建议输出：

```text
build/reports/
├── ioc_parse_report.json
├── hardware_resource_map.json
├── hardware_validation_report.json
└── hardware_validation_report.md
```

JSON 报告应包含：

- 项目标识。
- IOC 文件路径与文件摘要（如 SHA-256）。
- CubeMX 版本识别结果。
- Parser 版本。
- Hardware Resource Map Schema 版本。
- MCU 能力数据库版本和数据来源。
- 已识别资源。
- 未识别字段。
- 错误、警告和未执行检查。
- 总体状态。
- 时间戳。

## 12.2 Markdown 报告示例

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

# 13. 安全与数据保护

V0.6 的解析与验证阶段必须只读：

- 不修改原始 `.ioc`。
- 不修改 CubeMX 生成代码。
- 不覆盖 `Core/`、`Drivers/`、`Middlewares/` 等 CubeMX 管理目录。
- 不修改用户维护文件。
- 报告和中间文件写入生成器指定的输出目录。
- 解析失败时保留原始文件，不进行“修复后覆盖”。
- 对外部路径、符号链接和路径穿越进行检查。
- 记录输入文件摘要，确保报告能对应具体 IOC 文件版本。

若未来增加 IOC 修改功能，必须作为独立、显式授权的操作，并提供 diff、备份、确认和回滚；不得混入普通 `parse` 或 `validate` 命令。

---

# 14. 测试策略

## 14.1 Parser 单元测试

至少覆盖：

- 正常键值解析。
- 空行与注释。
- 列表值。
- 带点号的键名。
- 重复键。
- 非法行。
- 未知字段保留。
- 不同换行符。
- 文件编码异常。
- 未知 CubeMX 版本。

## 14.2 Hardware Model 测试

- MCU 标识提取。
- 引脚信号映射。
- 外设实例归一化。
- Clock 字段提取。
- DMA 资源提取。
- NVIC 配置提取。
- `CONFIRMED / PARTIAL / UNKNOWN / INVALID` 状态传播。

## 14.3 Cross Validator 测试

- YAML 与 IOC 完全一致。
- YAML 引用不存在的外设。
- 外设存在但未配置。
- 引脚不一致。
- 信号不一致。
- GPIO 与外设复用冲突。
- DMA 需求不满足。
- 时钟约束不满足。
- MCU 型号或封装不一致。
- 能力数据库缺失时降级为 `NOT_RUN` / `PARTIAL`。

## 14.4 Golden File Tests

每个 `.ioc` fixture 应配套：

```text
tests/fixtures/ioc/
├── stm32g431_basic/
│   ├── project.ioc
│   ├── expected_resource_map.json
│   └── expected_diagnostics.json
└── README.md
```

Golden File 测试用于防止解析规则升级时悄悄改变输出。

## 14.5 真实工程测试

第一批只支持经过验证的系列与 CubeMX 版本。建议从项目实际使用的 STM32G4 / STM32G431CBT6 工程开始，再逐步扩展其他系列。

每个新增系列都需要：

1. 官方资料核验。
2. 至少一个真实 IOC fixture。
3. 解析结果人工抽查。
4. 能力数据库测试。
5. 交叉验证测试。
6. 兼容性记录。

---

# 15. 开发里程碑

## M1 — IOC Loader & Parser

交付：

- 文件加载。
- 键值解析。
- 原始数据保留。
- 版本识别。
- 错误定位。
- Parser 单元测试。

验收：可以稳定读取目标版本的 `.ioc`，未知字段不会丢失。

## M2 — Hardware Resource Model

交付：

- MCU 信息。
- GPIO / Pin。
- Peripheral。
- Clock。
- DMA。
- NVIC / Interrupt。
- 标准化 JSON Schema。

验收：将已支持 IOC 转换为可重复生成的 Hardware Resource Map。

## M3 — MCU Capability DB

交付：

- 数据库接口。
- 器件与封装模型。
- 引脚能力查询。
- 外设实例查询。
- 数据来源与版本追踪。

验收：能力数据有明确来源和可信度，不将未知数据当作事实。

## M4 — Hardware Cross Validator

交付：

- project.yaml 硬件映射。
- Pin / Peripheral / DMA / Clock 校验。
- 冲突检测。
- 诊断规则。

验收：能够发现典型硬件声明冲突，并给出可定位的错误。

## M5 — V0.5 Pipeline Integration

交付：

- CLI 命令。
- 生成前置硬件检查。
- JSON / Markdown 报告。
- dry-run 集成。

验收：硬件校验失败时，相关模块不会进入代码生成。

## M6 — Compatibility & Regression

交付：

- 真实工程 fixture。
- Golden File 测试。
- 解析器兼容矩阵。
- 文档与限制清单。

验收：目标支持范围清晰，升级后解析行为可回归验证。

---

# 16. V0.6 MVP 验收标准

V0.6 MVP 必须达到：

- [ ] 能读取指定范围内的 STM32CubeMX `.ioc` 文件。
- [ ] 能识别并报告 CubeMX / IOC 版本兼容状态。
- [ ] 未知 IOC 字段可保留并报告。
- [ ] 能提取 MCU 型号和封装（若文件提供）。
- [ ] 能提取已支持的 GPIO / Pin 与外设信号映射。
- [ ] 能提取已支持的 UART、SPI、I2C、CAN、ADC、TIMER 等外设配置。
- [ ] 能提取已支持的时钟信息，无法计算时明确标记不完整。
- [ ] 能提取已支持的 DMA 与 NVIC 信息。
- [ ] 能生成标准 Hardware Resource Map。
- [ ] 能查询版本化 MCU Capability DB。
- [ ] 能对照 project.yaml 执行硬件资源交叉验证。
- [ ] 能检测引脚、外设和 DMA 等资源冲突。
- [ ] 能输出 JSON 和 Markdown 报告。
- [ ] 验证失败时阻止受影响模块生成。
- [ ] 全流程不修改原始 `.ioc` 与 CubeMX 管理文件。
- [ ] 有 Parser 单元测试、Golden File 测试和真实工程 fixture。

---

# 17. V0.6 完成后的整体架构

```text
                 ┌─────────────────────┐
                 │ Natural Language    │
                 │ Requirements        │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ AI Requirement      │
                 │ Analyzer             │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ project.yaml        │
                 └──────────┬──────────┘
                            │
                            │
┌────────────────┐          │
│ STM32CubeMX    │          │
│ project.ioc    │          │
└───────┬────────┘          │
        ↓                   │
┌────────────────┐          │
│ IOC Parser     │          │
└───────┬────────┘          │
        ↓                   │
┌────────────────┐          │
│ Hardware       │←─────────┘
│ Resource Map   │
└───────┬────────┘
        ↓
┌────────────────┐
│ MCU Capability │
│ Database       │
└───────┬────────┘
        ↓
┌────────────────┐
│ Cross          │
│ Validator      │
└───────┬────────┘
        ↓
┌────────────────┐
│ Architecture / │
│ Runtime        │
│ Analyzer       │
└───────┬────────┘
        ↓
┌────────────────┐
│ Template       │
│ Engine         │
└───────┬────────┘
        ↓
┌────────────────┐
│ Code Generator │
└───────┬────────┘
        ↓
┌────────────────┐
│ Build / Test   │
└───────┬────────┘
        ↓
┌────────────────┐
│ Reports        │
└────────────────┘
```

---

# 18. V0.7 规划建议

V0.6 完成后，建议 V0.7 聚焦 **Board-Level Hardware Description & Constraint Engine**：

- 板级连接描述：MCU 引脚连接到板载器件、连接器和电源域。
- 外部器件声明：晶振、Flash、传感器、显示屏、收发器等。
- 电气约束：电压域、输入输出方向、上拉/下拉、共享总线约束。
- Board YAML：将 MCU 能力与真实 PCB 板级连接区分开。
- `project.yaml`、`.ioc`、`board.yaml` 三方一致性验证。

这样可以解决 `.ioc` 无法知道“芯片引脚在 PCB 上实际连接到哪里”的问题。

---

# 19. 版本总结

| 版本 | 核心目标 | 主要成果 |
|---|---|---|
| V0.2 | Project Description Protocol | 定义 project.yaml |
| V0.3 | Runtime Architecture | Task / Event / Queue / Interrupt / DMA |
| V0.4 | Driver Template Library | 驱动模板、版本和参数绑定 |
| V0.5 | AI Generator Engine | 确定性解析、分析、规划、生成和验证 |
| **V0.6** | **IOC Parser & Hardware Mapping** | **读取 CubeMX 硬件配置并交叉验证** |
| V0.7 | Board-Level Description | 描述 PCB 板级连接和电气约束 |
| V1.0 | End-to-End Generation | 从需求到可验证固件工程 |

**V0.6 的核心验收不是“能读出 `.ioc` 文件”，而是“能准确区分已确认的硬件事实、芯片能力、软件资源需求和未知信息，并在生成前发现它们之间的冲突”。**
