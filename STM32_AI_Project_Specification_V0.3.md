# STM32 AI Project Specification V0.3

> 版本：V0.3  
> 定位：在 V0.2“静态软件架构规范”的基础上，增加 RTOS / Task / Queue / Event / Timer / Callback / Interrupt / DMA 等运行时机制，使 AI 不仅能生成“模块”，还能生成一套可运行、可验证的嵌入式软件运行架构。

---

# 1. V0.3 版本目标

V0.2 解决：

> AI 应该知道“项目有哪些模块、模块属于哪一层、模块依赖谁、使用哪个硬件资源”。

V0.3 继续解决：

> AI 应该知道“模块什么时候运行、由谁触发、数据如何传递、ISR 如何进入任务、DMA 如何通知上层、Task 之间如何通信”。

因此：

```text
V0.3 = V0.2 + Runtime Architecture
```

核心运行模型：

```text
                    Application
                         │
                         ▼
                      Service
                         │
                         ▼
                       Driver
                         │
                         ▼
                        BSP
                         │
              ┌──────────┼──────────┐
              │          │          │
             ISR        DMA       Timer
              │          │          │
              └──────────┼──────────┘
                         │
                    Event / Queue
                         │
                         ▼
                        Task
```

---

# 2. 核心原则

AI 不允许自行猜测：

- 是否使用 FreeRTOS
- Task 周期
- Task 优先级
- Queue 长度
- Event 类型
- Timer 周期
- ISR 是否直接处理业务
- DMA 模式
- DMA Buffer 大小
- Callback 执行上下文
- ISR 是否允许调用某个 API

如果规格没有定义关键运行参数，AI 不得自行补充。

---

# 3. V0.2 与 V0.3 的关系

V0.3 完全继承 V0.2：

```text
V0.2
├── Project
├── Hardware
├── Types
├── Modules
├── Dependencies
└── Generation
        │
        ▼
V0.3
├── Scheduler
├── Task
├── Queue
├── Event
├── Timer
├── Callback
├── Interrupt
├── DMA
├── Semaphore
├── Mutex
└── Runtime Flow
```

---

# 4. 软件架构

```text
Application
    ↓
Service
    ↓
Driver
    ↓
BSP
    ↓
CubeMX / HAL / LL
    ↓
MCU
```

运行时推荐：

```text
ISR
 │
 ├── 获取硬件数据
 │
 └── Queue / Event
          │
          ▼
         Task
          │
          ▼
       Service
          │
          ▼
     Application
```

---

# 5. V0.3 目录结构

```text
Project/
├── Core/                         # CubeMX
├── Drivers/                     # STM32 HAL / LL
├── Middlewares/                 # CubeMX / RTOS
├── BSP/
│   ├── GPIO/
│   ├── UART/
│   ├── CAN/
│   ├── SPI/
│   ├── I2C/
│   ├── ADC/
│   ├── TIMER/
│   └── DMA/
├── Driver/
│   ├── W25Q64/
│   ├── Sensor/
│   └── Display/
├── Service/
│   ├── Debug/
│   ├── Communication/
│   ├── Storage/
│   └── Parameter/
├── Application/
│   ├── App/
│   ├── Task/
│   └── StateMachine/
├── Config/
│   ├── app_config.h
│   ├── bsp_config.h
│   └── os_config.h
├── Common/
│   ├── common_types.h
│   ├── common_status.h
│   └── common_macro.h
└── project.yaml
```

---

# 6. Scheduler

支持：

```yaml
scheduler:
  type: freertos
  enabled: true
```

可选：

```text
freertos
cmsis_rtos
super_loop
bare_metal
```

Super Loop：

```yaml
scheduler:
  type: super_loop
  enabled: true
```

生成模型：

```c
while (1)
{
    App_Main_Run();
    Communication_Run();
    Debug_Run();
}
```

---

# 7. Task

```yaml
tasks:
  - name: communication_task
    entry: Communication_Task
    scheduler: freertos
    period_ms: 10
    priority: normal
    stack_size: 512
    autostart: true
```

字段：

| 字段 | 说明 |
|---|---|
| name | Task 名称 |
| entry | Task 入口 |
| scheduler | 调度器 |
| period_ms | 周期 |
| priority | 优先级 |
| stack_size | 栈大小 |
| autostart | 是否自动启动 |

周期任务：

```c
void Sensor_Task(void *argument)
{
    for (;;)
    {
        Sensor_Service_Run();
        osDelay(20);
    }
}
```

事件驱动任务：

```yaml
tasks:
  - name: communication_task
    entry: Communication_Task
    scheduler: freertos
    period_ms: 0
    trigger:
      type: event
      source: communication_event
```

---

# 8. Queue

Queue 用于任务间传递数据。

```yaml
queues:
  - name: can_rx_queue
    item_type: bsp_can_frame_t
    length: 16
    mode: fifo
```

生成：

```c
QueueHandle_t can_rx_queue;
```

创建：

```c
can_rx_queue = xQueueCreate(
    16,
    sizeof(bsp_can_frame_t)
);
```

推荐数据流：

```text
CAN ISR
   ↓
CAN RX Queue
   ↓
Communication Task
   ↓
Communication Service
```

---

# 9. Event

Event 用于表达“发生了什么”。

```yaml
events:
  - name: communication_event
    type: bitmask
    flags:
      - name: CAN_RX
        value: 0x0001
      - name: UART_RX
        value: 0x0002
      - name: UART_TX_DONE
        value: 0x0004
      - name: ERROR
        value: 0x0008
```

生成：

```c
#define EVENT_CAN_RX        (1U << 0)
#define EVENT_UART_RX       (1U << 1)
#define EVENT_UART_TX_DONE  (1U << 2)
#define EVENT_ERROR         (1U << 3)
```

区别：

| 机制 | 用途 |
|---|---|
| Event | 表示事件 |
| Queue | 传递数据 |
| Semaphore | 同步/计数 |
| Mutex | 互斥访问 |
| Timer | 时间触发 |
| Task | 执行逻辑 |

---

# 10. Callback

正式分类：

```text
Callback
├── ISR Callback
├── Hardware Callback
├── Driver Callback
├── Service Callback
└── Application Callback
```

例如：

```yaml
callback:
  - name: rx_callback
    context: isr
    deferred: true
```

ISR Callback 只能执行 ISR-safe 操作，推荐：

```text
ISR Callback
    ↓
Queue / Event
    ↓
Task
```

不应在 ISR 中：

```text
Flash 写入
复杂协议解析
printf
malloc
阻塞等待
长时间计算
```

---

# 11. Interrupt

```yaml
interrupts:
  - name: uart_rx
    source: USART1
    handler: BSP_UART_IRQHandler
    deferred: true
```

推荐模型：

```text
Hardware Interrupt
        ↓
BSP ISR Handler
        ↓
Read Data / Clear Flag
        ↓
Queue / Event
        ↓
Task
```

默认禁止：

```text
ISR → Service → Application
```

除非用户在规格中明确允许。

---

# 12. DMA

```yaml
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

字段：

| 字段 | 说明 |
|---|---|
| name | DMA 名称 |
| peripheral | 逻辑外设 |
| direction | 数据方向 |
| mode | normal/circular |
| buffer.type | Buffer 类型 |
| buffer.size | Buffer 大小 |
| interrupt | 是否启用中断 |

UART DMA 数据流：

```text
USART1
  ↓
DMA
  ↓
RX Buffer
  ↓
DMA Callback
  ↓
Queue / Event
  ↓
Communication Task
  ↓
Communication Service
```

具体 HAL 调用必须依据 CubeMX 实际生成代码。AI 不得凭空修改 DMA Channel / Stream / Request。

---

# 13. Timer

支持：

```text
Hardware Timer
Software Timer
Periodic Task
One-shot Timer
```

定义：

```yaml
timers:
  - name: communication_timer
    type: software
    mode: periodic
    period_ms: 100
    callback: Communication_TimerCallback
```

推荐：

```text
Timer
 ↓
Event
 ↓
Task
 ↓
Service
```

而不是在 Timer Callback 中直接执行复杂业务。

---

# 14. Semaphore

```yaml
semaphores:
  - name: data_ready_sem
    type: counting
    max_count: 16
    initial: 0
```

也支持：

```yaml
semaphores:
  - name: spi_ready_sem
    type: binary
    initial: available
```

---

# 15. Mutex

```yaml
mutexes:
  - name: spi_bus_mutex
    recursive: false
```

典型：

```text
Driver A
   ↓
Lock SPI
   ↓
SPI Transfer
   ↓
Unlock SPI
```

---

# 16. Runtime Flow

V0.3 新增运行时依赖描述：

```yaml
runtime_flows:
  - name: can_rx_flow
    flow:
      - FDCAN1_ISR
      - bsp_can
      - can_rx_queue
      - communication_task
      - communication_service
      - app_main
```

表示：

```text
FDCAN1 ISR
    ↓
BSP CAN
    ↓
CAN Queue
    ↓
Communication Task
    ↓
Communication Service
    ↓
Application
```

---

# 17. Runtime Dependency Rules

## Rule 1：ISR 不得直接调用 Application

错误：

```text
ISR → Application
```

## Rule 2：ISR 不得执行阻塞操作

例如：

```text
vTaskDelay()
osDelay()
等待 Queue
等待 Mutex
```

禁止在 ISR 中执行。

## Rule 3：ISR → Queue/Event → Task 是推荐模式

## Rule 4：Task 可以调用 Service

```text
Task
 ↓
Service
```

## Rule 5：Service 不得反向依赖 Application

## Rule 6：Application 不得依赖 BSP 内部实现

---

# 18. Execution Context

V0.3 引入执行上下文：

```text
task
isr
callback
startup
```

API 可以声明：

```yaml
api:
  - name: send
    context:
      - task
```

表示该 API 只能在 Task / Thread Context 调用。

ISR-safe API：

```yaml
api:
  - name: send_from_isr
    context:
      - isr
    return:
      type: bsp_status_t
```

---

# 19. Context Analyzer

如果：

```yaml
api:
  - name: send
    context:
      - task
```

但 ISR 调用：

```text
BSP_CAN_IRQHandler()
    ↓
BSP_UART_Send()
```

Generator 必须报：

```text
ERROR:
Context violation

API:
    BSP_UART_Send

Allowed context:
    task

Current context:
    isr
```

---

# 20. 完整 project.yaml 示例

```yaml
project:
  name: stm32_ai_demo
  version: 0.3.0

  mcu:
    family: STM32G4
    model: STM32G431CBT6

  toolchain:
    name: STM32CubeIDE

  language:
    standard: C11

  architecture:
    type: layered

hardware:

  peripherals:
    - name: debug_uart
      type: uart
      cubemx_instance: USART1

    - name: can_bus
      type: can
      cubemx_instance: FDCAN1

    - name: flash_spi
      type: spi
      cubemx_instance: SPI1

    - name: sensor_i2c
      type: i2c
      cubemx_instance: I2C1

    - name: voltage_adc
      type: adc
      cubemx_instance: ADC1

  gpio:
    - name: led_status
      port: GPIOB
      pin: GPIO_PIN_5
      mode: output

types:

  - name: bsp_status_t
    kind: enum
    values:
      - BSP_OK
      - BSP_ERROR
      - BSP_BUSY
      - BSP_TIMEOUT

  - name: bsp_can_frame_t
    kind: struct
    fields:
      - name: id
        type: uint32_t
      - name: dlc
        type: uint8_t
      - name: data
        type: uint8_t[8]

modules:

  - name: bsp_uart
    layer: BSP
    type: peripheral
    enabled: true
    hardware:
      - debug_uart
    files:
      header: bsp_uart.h
      source: bsp_uart.c
    api:
      - name: init
        return:
          type: bsp_status_t
      - name: send
        context:
          - task
        return:
          type: bsp_status_t
        parameters:
          - name: data
            type: const uint8_t *
            direction: input
          - name: length
            type: uint16_t
            direction: input

  - name: bsp_can
    layer: BSP
    type: peripheral
    enabled: true
    hardware:
      - can_bus
    files:
      header: bsp_can.h
      source: bsp_can.c
    api:
      - name: init
        return:
          type: bsp_status_t
      - name: send
        context:
          - task
        return:
          type: bsp_status_t
        parameters:
          - name: frame
            type: const bsp_can_frame_t *
            direction: input
    callback:
      - name: rx_callback
        context: isr
        deferred: true
        parameters:
          - name: frame
            type: const bsp_can_frame_t *

  - name: drv_w25q64
    layer: Driver
    type: device
    enabled: true
    hardware:
      - flash_spi
    depends_on:
      - bsp_spi
    files:
      header: drv_w25q64.h
      source: drv_w25q64.c

  - name: communication_service
    layer: Service
    type: service
    enabled: true
    depends_on:
      - bsp_can
      - bsp_uart
    files:
      header: communication_service.h
      source: communication_service.c

  - name: app_main
    layer: Application
    type: application
    enabled: true
    depends_on:
      - communication_service
      - drv_w25q64
    files:
      header: app_main.h
      source: app_main.c

scheduler:
  type: freertos
  enabled: true

queues:

  - name: can_rx_queue
    item_type: bsp_can_frame_t
    length: 16
    mode: fifo
    source:
      - bsp_can
    destination:
      - communication_task

events:

  - name: communication_event
    type: bitmask
    flags:
      - name: CAN_RX
        value: 0x0001
      - name: UART_RX
        value: 0x0002
      - name: ERROR
        value: 0x0004

tasks:

  - name: communication_task
    entry: Communication_Task
    scheduler: freertos
    period_ms: 0
    priority: normal
    stack_size: 512
    autostart: true
    trigger:
      type: queue
      source: can_rx_queue

dma:

  - name: uart_rx_dma
    peripheral: debug_uart
    direction: peripheral_to_memory
    mode: circular
    buffer:
      type: uint8_t
      size: 256
    interrupt: true

interrupts:

  - name: can_rx_interrupt
    source: FDCAN1
    handler: BSP_CAN_IRQHandler
    deferred: true

  - name: uart_rx_interrupt
    source: USART1
    handler: BSP_UART_IRQHandler
    deferred: true

timers:

  - name: communication_timer
    type: software
    mode: periodic
    period_ms: 100
    callback: Communication_TimerCallback

runtime_flows:

  - name: can_rx_flow
    flow:
      - FDCAN1_ISR
      - bsp_can
      - can_rx_queue
      - communication_task
      - communication_service
      - app_main

  - name: uart_dma_flow
    flow:
      - USART1_DMA
      - uart_rx_dma
      - communication_event
      - communication_task
      - communication_service

generation:

  output:
    root: .
    directories:
      bsp: BSP
      driver: Driver
      service: Service
      application: Application
      config: Config
      common: Common

  rules:
    overwrite_cubemx: false
    overwrite_user_code: false
    generate_header: true
    generate_source: true
    generate_comments: true
    generate_todo: true
    check_dependencies: true
    check_hardware_mapping: true
    check_runtime_flow: true
    check_context: true
```

---

# 21. AI Generator 工作流

```text
project.yaml
      │
      ▼
Schema Validator
      │
      ▼
Hardware Validator
      │
      ▼
Dependency Analyzer
      │
      ▼
Runtime Analyzer
      │
      ▼
Template Selector
      │
      ▼
Code Generator
      │
      ▼
Code Validator
      │
      ▼
Final Project
```

---

# 22. Schema Validator

检查：

```text
project
hardware
types
modules
dependencies
scheduler
tasks
queues
events
timers
interrupts
dma
runtime_flows
generation
```

例如：

```text
ERROR:
Queue "can_rx_queue"
references unknown type "xxx_frame_t"
```

---

# 23. Hardware Validator

如果 YAML：

```yaml
cubemx_instance: USART1
```

而 CubeMX 实际为：

```text
USART2
```

必须：

```text
ERROR:
Hardware mapping mismatch

Logical Peripheral:
    debug_uart

Expected:
    USART1

CubeMX:
    USART2

Generation aborted.
```

AI 不允许自动改成 USART2。

---

# 24. Dependency Analyzer

如果出现：

```text
BSP → Service
```

必须报错：

```text
ERROR:
Invalid layer dependency

BSP cannot depend on Service.
```

推荐依赖方向：

```text
Application
    ↓
Service
    ↓
Driver
    ↓
BSP
    ↓
HAL / LL
```

---

# 25. Runtime Analyzer

例如：

```text
ISR
 ↓
Service
```

报告：

```text
ERROR:
Unsafe runtime flow

ISR must not directly invoke Service.

Recommended:
ISR → Queue/Event → Task → Service
```

---

# 26. 代码保护

AI 生成文件可以加入：

```c
/**
 * @file    bsp_uart.c
 * @brief   BSP UART implementation
 *
 * @generated-by STM32 AI Generator
 * @spec-version V0.3
 *
 * WARNING:
 * This file is generated.
 * Manual modifications may be overwritten.
 */
```

代码区域建议分为：

```text
Generated
User Editable
CubeMX Managed
```

AI 不得覆盖：

```text
CubeMX Managed Code
User Business Code
```

---

# 27. Generation 配置

```yaml
generation:

  output:
    root: .

    directories:
      bsp: BSP
      driver: Driver
      service: Service
      application: Application
      config: Config
      common: Common

  rules:
    overwrite_cubemx: false
    overwrite_user_code: false
    generate_header: true
    generate_source: true
    generate_comments: true
    generate_todo: true
    check_dependencies: true
    check_hardware_mapping: true
    check_runtime_flow: true
    check_context: true
```

---

# 28. V0.3 错误处理原则

Generator 不允许：

```text
发现错误
 ↓
猜一个可能答案
 ↓
继续生成
```

必须：

```text
发现关键错误
 ↓
输出错误
 ↓
停止生成
```

例如：

```text
ERROR [HW001]

Logical hardware:
    debug_uart

Expected:
    USART1

Detected:
    USART2

Action:
    Update project.yaml or CubeMX configuration.

Generation aborted.
```

---

# 29. V0.3 验收标准

```text
[ ] Hardware Mapping 正确
[ ] Layer Dependency 正确
[ ] Module Dependency 正确
[ ] Task 定义完整
[ ] Queue 定义完整
[ ] Event 定义完整
[ ] Timer 定义完整
[ ] Interrupt 定义完整
[ ] DMA 定义完整
[ ] Semaphore 定义完整（使用时）
[ ] Mutex 定义完整（使用时）
[ ] Callback Context 正确
[ ] API Execution Context 正确
[ ] Runtime Flow 正确
[ ] 没有 ISR → Application
[ ] 没有不安全的 ISR → Service 直接业务调用
[ ] 没有反向依赖
[ ] 没有未声明资源
[ ] 没有未声明 API
[ ] 没有未声明 Queue/Event
[ ] 不覆盖 CubeMX
[ ] 不覆盖 User Code
```

---

# 30. V0.2 与 V0.3 对比

| 能力 | V0.2 | V0.3 |
|---|---:|---:|
| MCU | ✓ | ✓ |
| CubeMX Hardware | ✓ | ✓ |
| BSP | ✓ | ✓ |
| Driver | ✓ | ✓ |
| Service | ✓ | ✓ |
| Application | ✓ | ✓ |
| Dependency | ✓ | ✓ |
| API | ✓ | ✓ |
| Callback | 基础 | 完整 |
| Task | - | ✓ |
| Queue | - | ✓ |
| Event | - | ✓ |
| Timer | - | ✓ |
| Interrupt | - | ✓ |
| DMA | - | ✓ |
| Semaphore | - | ✓ |
| Mutex | - | ✓ |
| Runtime Flow | - | ✓ |
| Context Check | - | ✓ |
| ISR Safety | - | ✓ |
| RTOS | - | ✓ |

---

# 31. V0.3 的核心价值

V0.2 解决：

```text
“项目应该长什么样？”
```

V0.3 解决：

```text
“项目应该怎么运行？”
```

所以 AI Generator 从：

```text
AI → 生成 .c/.h
```

进一步变成：

```text
根据硬件资源 + 软件规格
构建具有明确：
    模块依赖
    Task 模型
    数据流
    事件流
    中断模型
    DMA 模型
    API Context
的 STM32 软件系统。
```

---

# 32. V0.4 规划：Driver Template Library

目标：

```text
Driver
├── W25Q64
├── W25Q128
├── EEPROM
├── MPU6050
├── BMI270
├── INA219
├── ADS1115
├── SSD1306
├── ST7735
├── ENC28J60
└── ...
```

不再让 AI 每次从零生成 Driver：

```text
project.yaml
      ↓
Driver Requirement
      ↓
Driver Template Library
      ↓
Parameter Binding
      ↓
Generated Driver
```

重点提升：

```text
稳定性
一致性
代码质量
生成速度
可维护性
```

---

# 33. V0.5 规划：AI Rule / Generator Engine

```text
AI Prompt / Rule Engine
Schema Validator
Architecture Analyzer
Template Selector
Code Generator
Code Reviewer
```

最终：

```text
用户自然语言需求
        ↓
AI Requirement Analyzer
        ↓
project.yaml
        ↓
Architecture Validator
        ↓
Code Generator
        ↓
AI Code Review
```

---

# 34. V0.6 规划：CubeMX IOC Parser

```text
CubeMX .ioc
      ↓
IOC Parser
      ↓
Hardware Resource Map
      ├── GPIO
      ├── UART
      ├── SPI
      ├── I2C
      ├── CAN
      ├── ADC
      ├── Timer
      ├── DMA
      └── Interrupt
```

目标：

```text
.ioc
 ↓
Hardware Map
 ↓
project.yaml
```

---

# 35. V1.0 最终目标

```text
                 CubeMX .ioc
                      │
                      ▼
                 IOC Parser
                      │
                      ▼
             Hardware Resource Map
                      │
                      ▼
                 project.yaml
                      │
                      ▼
              Architecture Engine
                      │
                      ▼
               Runtime Analyzer
                      │
                      ▼
               Template Engine
                      │
                      ▼
                AI Generator
                      │
                      ▼
                Code Validator
                      │
                      ▼
                 Code Reviewer
                      │
                      ▼
              STM32 Final Project
```

最终工作流：

```text
需求
 ↓
AI
 ↓
project.yaml
 ↓
CubeMX
 ↓
Hardware
 ↓
AI Generator
 ↓
BSP
 ↓
Driver
 ↓
Service
 ↓
Application
 ↓
Task / Queue / Event / DMA / ISR
 ↓
Build
 ↓
Static Analysis
 ↓
AI Code Review
 ↓
Final Firmware
```

---

# 36. V0.3 最小 Schema

```yaml
project:
hardware:
types:
modules:
dependencies:

scheduler:

tasks:

queues:

events:

semaphores:

mutexes:

timers:

interrupts:

dma:

runtime_flows:

generation:
```

---

# 37. V0.3 AI Generator 基础规则

```text
你是 STM32 AI Project Generator。

输入：
1. CubeMX Hardware Configuration
2. project.yaml
3. Driver Template Library
4. Architecture Rules

必须：

1. 严格遵守 project.yaml。
2. 不猜测未定义硬件资源。
3. 不猜测未定义协议。
4. 不猜测 DMA 参数。
5. 不猜测 Task 参数。
6. 不猜测 Queue 参数。
7. 不猜测 Event 参数。
8. 不修改 CubeMX Managed Code。
9. 不覆盖 User Code。
10. 不创建未声明依赖。
11. 遵守 Application → Service → Driver → BSP 单向依赖。
12. ISR 不直接执行复杂业务。
13. ISR 优先通过 Queue/Event 通知 Task。
14. 检查 API Execution Context。
15. 检查 Runtime Flow。
16. 检查 Hardware Mapping。
17. 检查 Module Dependency。
18. 检查 Circular Dependency。
19. 检查 Queue/Event/Task 引用完整性。
20. 所有关键错误必须停止生成。

如果规格信息不足：

不要猜。

输出：

ERROR + 缺失字段 + 需要用户补充的信息。
```

---

# 38. V0.3 总结

```text
V0.2
静态软件架构
        ↓
V0.3
静态架构 + 运行时架构
```

完成 V0.3 后，系统已经从：

```text
Architecture Generator
```

开始向：

```text
STM32 AI Project Generator
```

演进。

下一阶段重点不是继续无限增加 YAML 字段，而是建立 **Driver Template Library + Schema Validator + Architecture Analyzer + Code Generator**，最终把这套规范真正落到一个可执行的 AI 工具链中。

---

**版本：STM32 AI Project Specification V0.3**
