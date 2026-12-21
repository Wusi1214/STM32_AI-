# STM32 AI Project Specification V0.5
## AI Generator Engine

版本：V0.5  
继承：V0.2 静态架构、V0.3 运行时架构、V0.4 Driver Template Library。

## 1. 版本目标

V0.5 将前面版本的规范转化为可执行、可验证、可重复运行的生成工具。

```text
用户需求
   ↓
AI Requirement Analyzer
   ↓
project.yaml
   ↓
Schema Validator
   ↓
Hardware / Architecture / Runtime Analyzer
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
工程文件 + 验证报告
```

核心原则：确定性程序负责解析、校验、依赖分析、模板解析、文件写入和构建；AI 负责需求整理、解释、辅助设计和受约束的代码审查。AI 不得代替验证程序，也不得猜测硬件、设备协议或关键运行参数。

V0.5 不要求自动解析所有 `.ioc`（V0.6）、支持所有 MCU/设备或无人审核地修改 CubeMX 代码。

## 2. 系统原则

1. `project.yaml` 是项目软件架构的正式输入。
2. 关键字段缺失、冲突或验证失败时停止生成。
3. 相同输入、模板版本和生成器版本应产生一致结果。
4. 生成前先规划，先写 staging，再验证，最后提交。
5. 不覆盖 CubeMX 管理文件和用户文件。
6. 验证报告区分 PASS、FAIL、PARTIAL、NOT_RUN。
7. 遵守 Application → Service → Driver → BSP → HAL/LL。
8. Config 与 Common 是受约束的基础支撑，不是业务层。
9. 每个生成文件必须能追溯到规格、模板和生成器版本。
10. 未执行的编译或硬件测试不得标记为通过。

## 3. Generator 模块架构

```text
STM32 AI Generator
├── Project Manager
│   ├── Project Loader
│   ├── Workspace Manager
│   └── Version Manager
├── AI Requirement Analyzer
│   ├── Requirement Parser
│   ├── Clarification Manager
│   └── YAML Draft Generator
├── Specification Engine
│   ├── YAML Parser
│   ├── Schema Validator
│   └── Semantic Validator
├── Analyzer Engine
│   ├── Hardware Analyzer
│   ├── Layer Analyzer
│   ├── Dependency Analyzer
│   ├── Runtime Analyzer
│   └── Context Analyzer
├── Template Engine
│   ├── Template Registry
│   ├── Version Resolver
│   ├── Parameter Binder
│   └── Template Renderer
├── Generation Engine
│   ├── Generation Planner
│   ├── Code Generator
│   ├── Config Generator
│   └── Project File Generator
├── Validation Engine
│   ├── File Validator
│   ├── Code Rule Checker
│   ├── Compile Runner
│   ├── Unit Test Runner
│   └── Report Generator
└── AI Assistant
    ├── Architecture Advisor
    ├── Code Review Assistant
    └── Error Explanation Assistant
```

AI Assistant 是辅助模块，不能绕过确定性引擎。

## 4. 推荐工具目录

```text
stm32-ai-generator/
├── app/
│   ├── main.py
│   ├── cli.py
│   └── application.py
├── core/
│   ├── project/
│   ├── specification/
│   ├── analyzer/
│   ├── template/
│   ├── generator/
│   └── validator/
├── ai/
│   ├── requirement_analyzer.py
│   ├── architecture_advisor.py
│   ├── code_reviewer.py
│   └── prompts/
├── schemas/
├── templates/
├── rules/
├── tests/
├── examples/
├── docs/
├── pyproject.toml
└── README.md
```

这是生成器工具本身的代码结构，不是生成出来的 STM32 固件工程目录。

## 5. 输入与输出

输入：

```text
input/
├── project.yaml
├── hardware/                 # V0.5 可人工提供资源映射
├── DriverLibrary/
│   ├── manifest.yaml
│   └── templates/
└── user_rules/
```

输出：

```text
output/
├── firmware/
│   ├── BSP/
│   ├── Driver/
│   ├── Service/
│   ├── Application/
│   ├── Config/
│   └── Common/
├── reports/
│   ├── validation_report.json
│   ├── validation_report.md
│   ├── dependency_graph.json
│   ├── runtime_graph.json
│   └── generation_manifest.json
└── lockfiles/
    ├── driver.lock.yaml
    └── generation.lock.yaml
```

V0.5 尚未完成 `.ioc` 自动解析时，硬件检查只能报告 PARTIAL，不能声称硬件映射已完全验证。

## 6. Project Loader

职责：
- 加载 `project.yaml`、模板 manifest 和 lockfile。
- 规范化路径并检查输入文件。
- 计算输入文件哈希。
- 创建本次生成上下文和中间表示（IR）。

禁止自动修改原始 YAML、删除未知文件或把用户目录视为可覆盖输出目录。

## 7. AI Requirement Analyzer

```text
自然语言需求
      ↓
结构化需求草案
      ↓
缺失字段检查
      ↓
向用户询问必要信息
      ↓
project.yaml 草案
      ↓
用户确认
      ↓
正式校验与生成
```

AI 可以提取明确需求、映射已有模块、生成 YAML 草案、解释错误。不得猜测传感器型号、USART 实例、波特率、I2C 地址、寄存器、DMA 参数、任务优先级或队列长度。

需求状态：

```text
DRAFT
  ↓
NEEDS_CLARIFICATION
  ↓
READY_FOR_VALIDATION
  ↓
VALIDATED
  ↓
APPROVED_FOR_GENERATION
```

只有 APPROVED_FOR_GENERATION 可以进入正式生成。

## 8. Specification Engine

### YAML Parser
解析语法错误，报告文件、行号和列号。

### Schema Validator
检查字段结构、类型、必填项、枚举和格式。例如：
- `project.name` 非空。
- `tasks[].stack_size` 为正整数。
- `queues[].length` 大于零。
- `scheduler.type` 属于支持列表。

### Semantic Validator
检查引用关系：
- 模块/API/类型是否存在。
- `depends_on` 是否引用有效模块。
- Queue 的 `item_type` 是否已定义。
- Task trigger 是否引用有效 Queue/Event。
- DMA peripheral 是否为已声明逻辑资源。
- Runtime Flow 节点是否可解析。
- Driver 参数是否满足模板约束。

## 9. Analyzer Engine

### Hardware Analyzer
检查逻辑资源、外设实例、资源冲突、DMA/IRQ 约束及 Driver 所需 BSP 接口。缺少可信 `.ioc` 解析结果时，硬件状态为 PARTIAL。

### Layer Analyzer
合法依赖方向：

```text
Application → Service → Driver → BSP → HAL/LL
```

各业务层可以按规则依赖 Common 和 Config；Common、Config 不得反向依赖业务模块。Config 只承载配置，不承载业务逻辑。

### Dependency Analyzer
构建有向图，检查不存在的模块、反向依赖、循环依赖和未声明依赖；使用拓扑排序确定生成顺序。

### Runtime Analyzer
检查 ISR 阻塞调用、Queue/Event 生产者和消费者、Task trigger、DMA 回调上下文、Timer callback 业务负载及共享资源同步策略。

### Context Analyzer
API 显式声明允许的执行上下文：

```yaml
api:
  - name: read
    context: [task]
```

ISR-safe API 必须明确声明，并使用对应 RTOS 的 ISR-safe API。不能仅凭函数名推断安全性。

## 10. Template Engine

### Template Registry
记录 template ID、版本、状态、支持型号、数据手册标识、接口依赖、参数 Schema、输出文件、测试证据和许可信息。

### Version Resolver
严格解析指定版本。版本缺失、冲突或不兼容时停止，不自动选择“最新版本”。

### Parameter Binder
校验必填参数、类型、范围、枚举、互斥条件和接口绑定。

### Template Renderer
只把已校验参数渲染成文件，不猜测业务逻辑。模板渲染结果应可重复。

## 11. Generation Planner

生成前先形成计划：

```yaml
generation_plan:
  project: stm32_ai_demo
  actions:
    - id: generate_common_types
      template: common/types
      output: Common/Types/common_types.h
    - id: generate_bsp_spi
      template: bsp/spi
      output:
        - BSP/SPI/bsp_spi.h
        - BSP/SPI/bsp_spi.c
    - id: generate_w25q64
      template: storage/w25q64
      version: "1.0.0"
      depends_on: [generate_bsp_spi]
      output:
        - Driver/W25Q64/generated/drv_w25q64.h
        - Driver/W25Q64/generated/drv_w25q64.c
```

Planner 负责拓扑排序、输出路径冲突检查、文件归属检查、动作输入输出记录，并支持 dry-run。

## 12. Code Generator

生成内容：
- BSP 接口和适配代码。
- Driver 实例代码。
- Service / Application 框架。
- Task / Queue / Event / Timer 初始化。
- Config、Common 文件。
- 目标工具链需要的工程文件或源文件清单。

规则：
1. 每个文件包含生成标识和规格版本。
2. Generated 与 User 文件分离。
3. 不修改 CubeMX 管理文件。
4. 不覆盖用户文件。
5. 不生成未声明硬件绑定。
6. 不静默删除文件。
7. TODO 不代表实现完成，必须在报告中列明。
8. 生成失败不得留下半成品作为正式输出。

## 13. Config 与 Common 规则

Config：

```text
Config/
├── Generated/
│   ├── project_config.h
│   ├── bsp_config.h
│   ├── driver_config.h
│   ├── service_config.h
│   ├── app_config.h
│   ├── os_config.h
│   └── feature_config.h
└── User/
    ├── user_config.h
    └── board_override.h
```

Generated 由 `project.yaml` 和模板生成；User 由用户维护。覆盖机制必须显式白名单化，不得绕过硬件映射校验。

Common：

```text
Common/
├── Types/
├── Macro/
├── Utils/
├── Buffer/
├── Data/
└── Compiler/
```

Common 尽量不依赖 HAL、RTOS 或业务模块。依赖特定 RTOS 的工具应放在平台适配层，而不是伪装成通用 Common。

## 14. Validation Engine

| 阶段 | 验证内容 | 状态 |
|---|---|---|
| YAML Parse | 语法 | PASS / FAIL |
| Schema | 字段与类型 | PASS / FAIL |
| Semantic | 引用完整性 | PASS / FAIL |
| Hardware | 资源映射 | PASS / FAIL / PARTIAL |
| Architecture | 分层与依赖 | PASS / FAIL |
| Runtime | 上下文与数据流 | PASS / FAIL |
| Template | 版本与参数 | PASS / FAIL |
| File | 路径和覆盖保护 | PASS / FAIL |
| Static | 静态检查 | PASS / FAIL / NOT_RUN |
| Unit Test | 主机单元测试 | PASS / FAIL / NOT_RUN |
| Build | 目标工具链编译 | PASS / FAIL / NOT_RUN |
| Hardware Test | 实板测试 | PASS / FAIL / NOT_RUN |

关键阶段失败：不提交生成结果，保留诊断报告。未执行的阶段必须标记 NOT_RUN，不得伪装为 PASS。

## 15. Validation Report 示例

```yaml
report:
  project: stm32_ai_demo
  spec_version: "0.5"
  generator_version: "0.5.0"
  overall_status: BLOCKED
  checks:
    yaml_parse: PASS
    schema: PASS
    semantic: PASS
    hardware: PARTIAL
    architecture: PASS
    runtime: FAIL
    template: PASS
    file_safety: PASS
    compile: NOT_RUN
    hardware_test: NOT_RUN
  errors:
    - code: CTX001
      module: bsp_uart
      api: BSP_UART_Send
      current_context: isr
      allowed_context: [task]
      message: Task-only API called from ISR context.
  warnings:
    - code: HW-W001
      message: No parsed CubeMX IOC resource map was supplied.
```

报告记录检查范围、工具版本、输入哈希和未执行项目。

## 16. CLI 命令

```bash
# 校验规格
stm32gen validate ./project.yaml

# 架构分析
stm32gen analyze ./project.yaml

# 预览计划，不写文件
stm32gen plan ./project.yaml --dry-run

# 生成工程
stm32gen generate ./project.yaml

# 生成后构建/测试（按项目配置）
stm32gen build ./project.yaml

# 查看模板
stm32gen template list
stm32gen template show storage/w25q64

# 对比模板版本
stm32gen template diff storage/w25q64 --from 1.0.0 --to 1.1.0
```

## 17. 文件安全与事务

```text
扫描目标工程和文件归属
        ↓
生成到 .stm32gen/staging/
        ↓
执行文件、依赖和编译检查
        ↓
检查目标文件是否被外部修改
        ↓
确认提交策略
        ↓
提交生成文件
```

必须：
- 限制写入在配置的输出根目录内。
- 拒绝路径穿越，例如 `../../Core/main.c`。
- 拒绝覆盖 CubeMX / User 文件。
- 记录生成文件旧哈希和新哈希。
- 提交失败时回滚本次写入。
- 不自动清理未知文件。
- dry-run 不修改目标工程。

## 18. Lockfile 与可重复生成

```yaml
lock:
  spec_version: "0.5"
  generator_version: "0.5.0"
  input:
    project_yaml_sha256: "..."
    hardware_map_sha256: "..."
  templates:
    - id: storage/w25q64
      version: "1.0.0"
      content_sha256: "..."
  toolchain:
    name: STM32CubeIDE
    version: "由用户或环境检测提供"
```

生成时间可以写入审计报告，但不应参与生成文件内容哈希。模板内容哈希变化而版本号未变化时，必须报告异常。

## 19. AI Prompt / Rule Engine

规则分为：
- Hard Rules：程序强制执行。
- Advisory Rules：AI 可建议，用户确认后才能变更。
- Style Rules：命名、注释和格式。

基础规则：

```text
你是 STM32 AI Project Assistant。

输入：
1. project.yaml
2. Hardware Resource Map（如有）
3. Driver Template Library
4. Architecture Rules
5. Generator Validation Results

必须：
1. 不猜测硬件资源、引脚和外设实例。
2. 不猜测设备型号、寄存器、协议和时序。
3. 不猜测 DMA、Task、Queue、Timer 参数。
4. 不绕过 Schema / Semantic / Architecture 校验。
5. 不修改 CubeMX Managed Code。
6. 不覆盖 User Code。
7. 遵守 Application → Service → Driver → BSP → HAL/LL。
8. 遵守 API Execution Context。
9. ISR 不执行阻塞或复杂业务。
10. 仅使用已锁定且满足约束的模板。
11. 规格缺失时列出缺失项并询问用户。
12. 关键验证失败时停止生成。
13. 区分 PASS、FAIL、PARTIAL、NOT_RUN。
14. 不声称未执行的编译或硬件测试已经通过。
15. 所有修改提供差异说明。
```

## 20. Code Review Assistant

确定性检查：
- 编译错误和警告。
- 静态分析结果。
- 命名和文件规范。
- 禁止 API 使用。
- 依赖方向和上下文约束。
- 重复定义、未使用代码。

AI 辅助审查：
- 模块职责是否清晰。
- 错误处理和边界条件是否完整。
- 可读性、可维护性。
- 与规格意图是否一致。

AI Review 不能替代编译器、静态分析、测试或硬件验证。

## 21. 测试策略

### Generator 单元测试
测试 YAML 解析、Schema、依赖图、循环依赖、参数绑定、模板版本、路径安全、文件冲突和哈希。

### Golden File Test
固定规格与模板，对比预期生成文件和实际生成文件。

### Mock BSP Test
Driver 使用 Mock SPI/I2C/UART 在主机环境测试。

### Cross Compile
在用户指定且可用的 STM32 工具链下编译。工具链缺失则标记 NOT_RUN。

### Hardware-in-the-Loop
记录 MCU、PCB 版本、器件型号、测试步骤和结果。

## 22. 开发里程碑

### M1：最小确定性 CLI
- project.yaml Loader
- YAML 语法校验
- Schema 校验
- 结构化错误报告
- validate 命令

### M2：架构分析
- 模块引用检查
- 分层依赖检查
- 循环依赖检测
- 依赖图导出
- Runtime / Context 基础校验

### M3：模板引擎
- Driver manifest 读取
- 版本锁定
- 参数绑定
- 模板渲染
- Golden File Test

### M4：安全生成
- Generation Plan
- staging
- 路径保护
- 文件归属检查
- dry-run
- 安全提交与回滚

### M5：验证与报告
- 静态检查接口
- 单元测试执行接口
- 构建适配
- Markdown / JSON 报告

### M6：AI 辅助
- 自然语言需求整理
- YAML 草案生成
- 错误解释
- Code Review 辅助

**建议先完成 M1～M5，再接入 AI。**

## 23. V0.5 MVP

必需：
1. Python CLI
2. project.yaml Loader
3. JSON Schema 校验
4. Semantic Validator
5. Layer / Dependency Analyzer
6. Driver Template Registry
7. Template Version Lock
8. Parameter Binder
9. Jinja2 或等价模板渲染
10. Generation Planner
11. staging + dry-run
12. 文件覆盖保护
13. JSON + Markdown 报告
14. 自动化测试

暂缓：
- 全系列 `.ioc` 自动解析。
- 多 MCU 家族全覆盖。
- 自动修改 CubeMX 工程。
- 自动烧录和部署。
- 在线模板市场。

## 24. V0.5 验收标准

```text
[ ] 能加载 V0.2～V0.4 规格
[ ] YAML 错误能定位到文件和行列
[ ] Schema 错误有字段路径
[ ] 不存在的模块/API/类型能被发现
[ ] 反向分层依赖能被发现
[ ] 循环依赖能被发现
[ ] Task/Queue/Event 引用能被检查
[ ] API Context 冲突能被发现
[ ] Driver 模板版本能锁定
[ ] 缺失参数时停止，不猜测
[ ] 模板渲染结果可重复
[ ] Generation Plan 可预览
[ ] dry-run 不修改目标工程
[ ] 不覆盖 CubeMX 文件
[ ] 不覆盖 User 文件
[ ] 生成结果有 manifest 和哈希
[ ] 报告区分 PASS/FAIL/PARTIAL/NOT_RUN
[ ] 自动化测试覆盖关键规则
```

## 25. 版本关系

| 版本 | 核心职责 | 关键产物 |
|---|---|---|
| V0.2 | 静态软件架构 | project.yaml 基础规范 |
| V0.3 | 运行时架构 | Task / Queue / Event / DMA / ISR |
| V0.4 | 驱动模板体系 | Driver Template Library |
| V0.5 | 自动化生成引擎 | CLI / Validator / Analyzer / Renderer / Report |

## 26. V0.6：CubeMX IOC Parser

```text
CubeMX .ioc
     ↓
IOC Parser
     ↓
Hardware Resource Map
     ├── MCU / Package
     ├── GPIO / Alternate Function
     ├── Clock
     ├── UART / SPI / I2C / CAN
     ├── ADC / Timer / PWM
     ├── DMA
     └── NVIC / Interrupt
```

解析结果作为 Hardware Analyzer 输入，与 `project.yaml` 交叉验证，不直接覆盖用户配置。

## 27. V1.0 目标

```text
自然语言需求
      ↓
AI Requirement Analyzer
      ↓
project.yaml
      ↓
CubeMX .ioc Parser
      ↓
Hardware Resource Map
      ↓
Schema + Architecture + Runtime Validation
      ↓
Driver Template Resolver
      ↓
Generation Planner
      ↓
Safe Code Generator
      ↓
Build + Unit Test + Static Analysis
      ↓
Validation Report
      ↓
STM32 Firmware Project
```

## 28. 总结

```text
V0.2：定义工程结构
V0.3：定义系统运行方式
V0.4：定义可复用驱动模板
V0.5：实现自动解析、分析、生成和验证
```

最重要的工程决策：

> 先做确定性 Generator Core，再接入 AI。AI 可以帮助理解需求和解释问题，但不能替代 Schema Validator、Dependency Analyzer、Template Resolver、文件安全机制、编译器和测试系统。

**STM32 AI Project Specification V0.5 — AI Generator Engine**
