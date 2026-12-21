# STM32 AI 工程架构与代码生成规范 V0.2

> 状态：Draft  
> 目标：建立一套可被 AI Generator 直接解析的 STM32 软件架构与接口描述规范。

## 1. V0.2 核心目标

V0.1 定义了 CubeMX 与 AI 的职责边界以及 BSP / Driver / Service / Application 分层。

V0.2 正式定义 AI 工程描述协议，使 `project.yaml` 能够描述：

- 项目与 MCU
- CubeMX 硬件资源
- 公共数据类型
- 软件模块
- API
- 参数
- Callback
- Task
- 模块依赖
- 代码生成规则
- 文件保护规则

核心原则：

> AI 可以生成代码，但不能自行猜测硬件资源、接口和协议。

---

## 2. 总体架构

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

禁止反向依赖：

```text
BSP       ✕→ Driver / Service / Application
Driver    ✕→ Service / Application
Service   ✕→ Application
HAL       ✕→ BSP / Driver / Service / Application
```

---

## 3. CubeMX 与 AI 的职责

### CubeMX 负责

```text
MCU
Pin
Clock
GPIO
UART / USART
CAN / FDCAN
SPI
I2C
ADC
PWM
Timer
DMA
NVIC
HAL / LL
Middleware
Startup
```

### AI Generator 负责

```text
BSP
Driver
Service
Application
Config
Common
软件接口
模块依赖
代码模板
API 骨架
架构检查
文档
```

原则：

> CubeMX 是硬件配置源，`project.yaml` 是软件架构源。

---

## 4. 工程目录

```text
Project/
├── Core/                         # CubeMX
├── Drivers/                     # STM32 / CubeMX
├── Middlewares/                 # CubeMX
│
├── BSP/
│   ├── GPIO/
│   ├── UART/
│   ├── CAN/
│   ├── SPI/
│   ├── I2C/
│   ├── ADC/
│   ├── PWM/
│   └── TIMER/
│
├── Driver/
│   ├── W25Q64/
│   ├── Sensor/
│   └── Display/
│
├── Service/
│   ├── Debug/
│   ├── Communication/
│   ├── Storage/
│   └── Parameter/
│
├── Application/
│   ├── App/
│   ├── Task/
│   └── StateMachine/
│
├── Config/
├── Common/
└── project.yaml
```

---

## 5. project.yaml 顶层 Schema

```yaml
project:
  ...

hardware:
  ...

types:
  ...

modules:
  ...

dependencies:
  ...

generation:
  ...
```

---

## 6. Project Schema

```yaml
project:

  name: DemoController
  version: 0.2

  description: STM32 AI generated demo project

  mcu:
    family: STM32G4
    part_number: STM32G431CBT6

  toolchain:
    ide: STM32CubeIDE
    language: C
    standard: C11

  architecture:
    layers:
      - Application
      - Service
      - Driver
      - BSP
      - HAL
```

| 字段 | 类型 | 必须 | 说明 |
|---|---|---:|---|
| name | string | 是 | 项目名称 |
| version | string | 是 | 协议版本 |
| description | string | 否 | 项目说明 |
| mcu | object | 是 | MCU 信息 |
| toolchain | object | 是 | 编译环境 |
| architecture | object | 是 | 软件架构 |

---

## 7. Hardware Schema

硬件资源必须使用“逻辑名称 + CubeMX 实例”的方式描述。

```yaml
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

    - name: key_user
      port: GPIOC
      pin: GPIO_PIN_13
      mode: input
```

例如：

```text
debug_uart
    ↓
USART1
```

上层使用逻辑名称 `debug_uart`，不要让业务代码直接依赖 `USART1`。

---

## 8. Types Schema

```yaml
types:

  - name: bsp_status_t
    kind: enum
    values:
      - OK
      - ERROR
      - BUSY
      - TIMEOUT

  - name: bsp_can_frame_t
    kind: struct
    fields:
      - name: id
        type: uint32_t

      - name: data
        type: uint8_t[8]

      - name: length
        type: uint8_t
```

AI 生成：

```c
typedef enum
{
    BSP_STATUS_OK = 0,
    BSP_STATUS_ERROR,
    BSP_STATUS_BUSY,
    BSP_STATUS_TIMEOUT
} bsp_status_t;

typedef struct
{
    uint32_t id;
    uint8_t data[8];
    uint8_t length;
} bsp_can_frame_t;
```

---

## 9. Module Schema

模块至少包含：

```yaml
name:
layer:
type:
enabled:
hardware:
depends_on:
files:
api:
callback:
task:
```

示例：

```yaml
- name: uart
  layer: BSP
  type: peripheral
  enabled: true
```

允许的 Layer：

```text
BSP
Driver
Service
Application
```

允许的 Type：

```text
peripheral
device
service
application
middleware
```

---

## 10. Files Schema

```yaml
files:
  header: bsp_uart.h
  source: bsp_uart.c
```

Driver：

```yaml
files:
  header: drv_w25q64.h
  source: drv_w25q64.c
```

Service：

```yaml
files:
  header: service_debug.h
  source: service_debug.c
```

Application：

```yaml
files:
  header: app_main.h
  source: app_main.c
```

---

## 11. API Schema

API 是 V0.2 的核心。

```yaml
api:

  - name: send

    return:
      type: bsp_status_t

    parameters:

      - name: data
        type: const uint8_t *
        direction: input

      - name: length
        type: uint16_t
        direction: input
```

AI 必须生成：

```c
bsp_status_t BSP_UART_Send(
    const uint8_t *data,
    uint16_t length
);
```

原则：

> YAML 描述接口，AI 不负责猜接口。

---

## 12. API 命名规则

模块：

```text
uart
```

BSP API：

```text
BSP_UART_Init()
BSP_UART_Send()
BSP_UART_Receive()
```

Driver：

```text
DRV_W25Q64_Init()
DRV_W25Q64_Read()
DRV_W25Q64_Write()
```

Service：

```text
Service_Debug_Init()
Service_Debug_Printf()
```

Application：

```text
App_Main_Init()
App_Main_Run()
```

---

## 13. Parameter Schema

```yaml
- name: buffer
  type: uint8_t *
  direction: output
  nullable: false
```

`direction`：

```text
input
output
inout
```

`nullable`：

```text
true
false
```

---

## 14. Callback Schema

```yaml
callback:

  - name: rx_callback

    typedef: BSP_UART_RxCallback

    parameters:

      - name: data
        type: uint8_t *

      - name: length
        type: uint16_t
```

生成：

```c
typedef void (*BSP_UART_RxCallback)(
    uint8_t *data,
    uint16_t length
);
```

---

## 15. Task Schema

RTOS：

```yaml
task:

  - name: communication_task
    scheduler: freertos
    period_ms: 10
    priority: normal
    stack_size: 512
    entry: Communication_Task
```

生成：

```c
void Communication_Task(void *argument)
{
    for (;;)
    {
        Service_Communication_Process();

        osDelay(10);
    }
}
```

无 RTOS：

```yaml
task:

  - name: communication_task
    scheduler: super_loop
```

生成：

```c
void Communication_Task(void)
{
    Service_Communication_Process();
}
```

---

## 16. Dependency Schema

```yaml
depends_on:
  - uart
  - can
```

例如：

```yaml
- name: communication
  layer: Service
  type: service
  depends_on:
    - uart
    - can
```

形成：

```text
Service_Communication
        ├── BSP_UART
        └── BSP_CAN
```

---

## 17. Dependency 自动检查

Generator 必须检查：

### 17.1 模块是否存在

```text
communication
    ↓
can
```

如果 CAN 不存在：

```text
ERROR:
Module communication depends on missing module can.
```

### 17.2 层级是否合法

```text
BSP → Application
```

必须报错：

```text
ERROR:
Invalid dependency.
BSP cannot depend on Application.
```

### 17.3 循环依赖

```text
A → B
B → C
C → A
```

必须报错：

```text
ERROR:
Circular dependency detected.
```

---

## 18. BSP UART 示例

```yaml
- name: uart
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
      parameters: []

    - name: send
      return:
        type: bsp_status_t
      parameters:

        - name: data
          type: const uint8_t *
          direction: input

        - name: length
          type: uint16_t
          direction: input
```

生成：

```c
bsp_status_t BSP_UART_Init(void);

bsp_status_t BSP_UART_Send(
    const uint8_t *data,
    uint16_t length
);
```

---

## 19. BSP CAN 示例

```yaml
- name: can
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
      parameters: []

    - name: send
      return:
        type: bsp_status_t
      parameters:

        - name: frame
          type: const bsp_can_frame_t *
          direction: input

    - name: register_rx_callback
      return:
        type: bsp_status_t
      parameters:

        - name: callback
          type: BSP_CAN_RxCallback
```

---

## 20. BSP SPI 示例

```yaml
- name: spi
  layer: BSP
  type: peripheral
  enabled: true

  hardware:
    - flash_spi

  files:
    header: bsp_spi.h
    source: bsp_spi.c

  api:

    - name: transmit
      return:
        type: bsp_status_t
      parameters:

        - name: data
          type: const uint8_t *
          direction: input

        - name: length
          type: uint16_t
          direction: input

    - name: transmit_receive
      return:
        type: bsp_status_t
      parameters:

        - name: tx
          type: const uint8_t *
          direction: input

        - name: rx
          type: uint8_t *
          direction: output

        - name: length
          type: uint16_t
          direction: input
```

---

## 21. W25Q64 Driver 示例

```yaml
- name: w25q64

  layer: Driver
  type: device
  enabled: true

  depends_on:
    - spi

  hardware:
    bus: flash_spi

  files:
    header: drv_w25q64.h
    source: drv_w25q64.c

  api:

    - name: init
      return:
        type: drv_status_t
      parameters: []

    - name: read
      return:
        type: drv_status_t
      parameters:

        - name: address
          type: uint32_t

        - name: buffer
          type: uint8_t *

        - name: length
          type: uint32_t

    - name: write
      return:
        type: drv_status_t
      parameters:

        - name: address
          type: uint32_t

        - name: buffer
          type: const uint8_t *

        - name: length
          type: uint32_t
```

依赖：

```text
DRV_W25Q64
      ↓
BSP_SPI
      ↓
SPI1
      ↓
HAL_SPI
```

---

## 22. Debug Service 示例

```yaml
- name: debug

  layer: Service
  type: service
  enabled: true

  depends_on:
    - uart

  files:
    header: service_debug.h
    source: service_debug.c

  api:

    - name: init
      return:
        type: service_status_t
      parameters: []

    - name: printf
      return:
        type: void
      parameters:

        - name: format
          type: const char *
          variadic: true
```

生成：

```c
void Service_Debug_Printf(
    const char *format,
    ...
);
```

---

## 23. Application 示例

```yaml
- name: main_app

  layer: Application
  type: application
  enabled: true

  depends_on:
    - debug
    - w25q64

  files:
    header: app_main.h
    source: app_main.c

  api:

    - name: init
      return:
        type: void
      parameters: []

    - name: run
      return:
        type: void
      parameters: []
```

生成：

```c
void App_Main_Init(void);
void App_Main_Run(void);
```

---

## 24. Generation Schema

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
```

---

## 25. 文件保护规则

```text
Core/
    → CubeMX Managed

BSP/
    → AI Generated / User Editable

Driver/
    → AI Generated / User Editable

Service/
    → AI Generated / User Editable

Application/
    → User Editable
```

AI Generator 不得覆盖用户业务代码。

生成文件可以标记：

```c
/**
 * @warning
 * This file is generated by STM32 AI Generator.
 */
```

---

## 26. 硬件冲突检查

例如：

```yaml
hardware:
  peripherals:

    - name: flash_spi
      type: spi
      cubemx_instance: SPI1
```

如果实际 CubeMX 是：

```text
SPI2
```

Generator 必须报告：

```text
ERROR

Module:
flash_spi

Required:
SPI1

CubeMX:
SPI2

Hardware mapping conflict detected.
Generation aborted.
```

禁止 AI 自行猜测或修改。

---

## 27. AI 禁止行为

AI Generator 禁止：

1. 猜测 GPIO
2. 猜测 UART
3. 猜测 SPI
4. 猜测 CAN
5. 猜测设备地址
6. 猜测设备协议
7. 猜测寄存器
8. 修改 CubeMX 配置
9. 覆盖用户业务代码
10. 创建未声明的依赖

无法确定时：

```c
/* TODO:
 * Hardware-specific implementation required.
 */
```

---

## 28. 完整 DemoController.yaml

```yaml
project:

  name: DemoController
  version: 0.2

  mcu:
    family: STM32G4
    part_number: STM32G431CBT6

  toolchain:
    ide: STM32CubeIDE
    language: C
    standard: C11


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
      - OK
      - ERROR
      - BUSY
      - TIMEOUT

  - name: bsp_can_frame_t
    kind: struct
    fields:
      - name: id
        type: uint32_t
      - name: data
        type: uint8_t[8]
      - name: length
        type: uint8_t


modules:

  - name: gpio
    layer: BSP
    type: peripheral
    enabled: true

    files:
      header: bsp_gpio.h
      source: bsp_gpio.c

    api:

      - name: write
        return:
          type: bsp_status_t
        parameters:
          - name: gpio
            type: uint8_t
          - name: level
            type: uint8_t


  - name: uart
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
        parameters: []

      - name: send
        return:
          type: bsp_status_t
        parameters:
          - name: data
            type: const uint8_t *
          - name: length
            type: uint16_t


  - name: can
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
        parameters: []

      - name: send
        return:
          type: bsp_status_t
        parameters:
          - name: frame
            type: const bsp_can_frame_t *


  - name: spi
    layer: BSP
    type: peripheral
    enabled: true

    hardware:
      - flash_spi

    files:
      header: bsp_spi.h
      source: bsp_spi.c

    api:

      - name: transmit
        return:
          type: bsp_status_t
        parameters:
          - name: data
            type: const uint8_t *
          - name: length
            type: uint16_t


  - name: w25q64
    layer: Driver
    type: device
    enabled: true

    depends_on:
      - spi

    hardware:
      bus: flash_spi

    files:
      header: drv_w25q64.h
      source: drv_w25q64.c

    api:

      - name: init
        return:
          type: drv_status_t
        parameters: []

      - name: read
        return:
          type: drv_status_t
        parameters:
          - name: address
            type: uint32_t
          - name: buffer
            type: uint8_t *
          - name: length
            type: uint32_t


  - name: debug
    layer: Service
    type: service
    enabled: true

    depends_on:
      - uart

    files:
      header: service_debug.h
      source: service_debug.c

    api:

      - name: init
        return:
          type: service_status_t
        parameters: []

      - name: printf
        return:
          type: void
        parameters:
          - name: format
            type: const char *
            variadic: true


  - name: main_app
    layer: Application
    type: application
    enabled: true

    depends_on:
      - debug
      - w25q64

    files:
      header: app_main.h
      source: app_main.c

    api:

      - name: init
        return:
          type: void
        parameters: []

      - name: run
        return:
          type: void
        parameters: []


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
```

---

## 29. Generator 工作流程

```text
                 CubeMX .ioc
                     │
                     ▼
              Hardware Parser
                     │
                     ▼
project.yaml ──→ Schema Parser
                     │
                     ▼
              Dependency Graph
                     │
                     ▼
              Architecture Check
                     │
                     ▼
             Hardware Mapping Check
                     │
                     ▼
               Template Engine
                     │
              ┌──────┼──────┐
              ▼      ▼      ▼
             BSP   Driver  Service
              │      │      │
              └──────┼──────┘
                     ▼
                Application
                     │
                     ▼
                Config/Common
                     │
                     ▼
              Generated Project
```

---

## 30. V0.3 规划

重点增加：

```text
RTOS
Task
Queue
Event
Timer
Callback
Interrupt
DMA
```

建立：

```text
ISR
 ↓
BSP
 ↓
Driver
 ↓
Service
 ↓
Application
```

的事件传递规范。

---

## 31. V0.4 规划

建立 Driver Template Library：

```text
Flash
├── W25Qxx
├── GD25Qxx
└── MX25Lxx

Sensor
├── MPU6050
├── BMI270
└── LIS2DH

Display
├── OLED
├── LCD
└── TFT

Communication
├── CAN Device
├── Modbus
└── RS485
```

---

## 32. V0.5 规划

建立：

```text
project.yaml
       ↓
Schema Validator
       ↓
Architecture Analyzer
       ↓
Template Selector
       ↓
AI Generator
       ↓
Code Validator
       ↓
Project
```

---

## 33. V0.6 规划

实现：

```text
CubeMX .ioc
       ↓
IOC Parser
       ↓
Hardware Resource Map
       ↓
project.yaml
```

自动从 CubeMX 工程读取硬件配置。

---

## 34. V1.0 最终目标

```text
┌─────────────────────┐
│       CubeMX        │
│  Hardware Configure │
└──────────┬──────────┘
           ↓
        .ioc
           ↓
┌─────────────────────┐
│    project.yaml     │
│ Software Definition │
└──────────┬──────────┘
           ↓
      AI Generator
           ↓
    ┌──────┼──────┐
    ↓      ↓      ↓
   BSP   Driver Service
    └──────┼──────┘
           ↓
      Application
           ↓
      Build Project
           ↓
        STM32 FW
```

最终理念：

> **CubeMX 解决“硬件怎么配”，AI 解决“软件怎么组织”。**

把 STM32 项目中重复、机械、容易出错的工程架构工作标准化、模板化、自动化，让开发者主要关注真正的硬件、算法和业务逻辑。
