# STM32 AI 工程架构与代码生成规范

**文档名称：** STM32 AI Project Specification  
**版本：** V0.1  
**状态：** Draft  
**目标：** 建立一套适用于 STM32 项目的统一软件分层、接口描述和 AI 代码生成规范。

---

## 1. 项目背景

STM32 项目通常使用 STM32CubeMX / STM32CubeIDE 等工具完成：

- MCU 型号选择
- 时钟配置
- GPIO 配置
- UART / USART 配置
- CAN 配置
- SPI 配置
- I2C 配置
- ADC 配置
- DMA 配置
- NVIC / Interrupt 配置
- Middleware 配置
- HAL / LL 初始化代码生成

CubeMX 非常适合完成**硬件资源配置和底层初始化代码生成**。

但是，随着项目复杂度增加，CubeMX 生成的工程目录通常不能直接满足项目的软件架构要求。

因此，本规范提出：

> **CubeMX 负责“硬件配置与底层初始化”，AI Generator 负责“软件架构、模块接口和业务代码骨架生成”。**

两者不是互相替代，而是上下游关系。

---

# 2. 总体设计目标

本系统希望最终实现：

```text
CubeMX .ioc
    │
    │ 硬件配置
    ▼
STM32 HAL / LL
    │
    │
    ▼
AI Project Specification
    │
    │ 软件架构描述
    ▼
AI Code Generator
    │
    ├── BSP
    ├── Driver
    ├── Service
    ├── Application
    ├── Config
    └── Middleware
    │
    ▼
完整 STM32 工程
```

最终目标：

> 用户只需要提供 MCU、CubeMX 配置以及一份软件接口描述文档，AI 自动生成结构清晰、依赖关系明确、接口统一的 STM32 工程模板。

---

# 3. 核心设计原则

## 3.1 CubeMX 与用户代码分离

CubeMX 生成的代码不能作为整个项目的软件架构。

必须明确：

```text
CubeMX 管理：
- MCU
- Clock
- GPIO 初始化
- Peripheral 初始化
- DMA
- NVIC
- HAL
- LL
```

AI / 用户管理：

```text
- BSP
- Driver
- Service
- Application
- Business Logic
- Module Interface
- Project Configuration
```

---

# 4. 软件分层架构

推荐使用以下五层结构：

```text
┌─────────────────────────────┐
│       Application           │
│       应用层                 │
├─────────────────────────────┤
│          Service            │
│          服务层              │
├─────────────────────────────┤
│          Driver             │
│          驱动层              │
├─────────────────────────────┤
│           BSP               │
│       板级支持层             │
├─────────────────────────────┤
│       CubeMX / HAL / LL      │
│       MCU Hardware           │
└─────────────────────────────┘
```

依赖方向：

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
     ↓
MCU
```

原则：

> 上层可以依赖下层，下层禁止反向依赖上层。

---

# 5. 各层职责

## 5.1 Application

Application 是最终业务逻辑层。

负责：

- 产品功能
- 状态机
- 业务流程
- 应用任务
- 模块组合
- 系统状态管理

示例：

```text
Application
├── app_main
├── app_system
├── app_task
├── app_state
└── app_control
```

Application 不允许直接访问：

```c
HAL_GPIO_WritePin();
HAL_UART_Transmit();
HAL_SPI_Transmit();
HAL_CAN_AddTxMessage();
```

必须通过 Service / Driver / BSP 完成访问。

---

# 6. Service 层

Service 用于封装具有一定业务含义的公共服务。

例如：

```text
Service
├── Debug Service
├── Communication Service
├── Storage Service
├── Parameter Service
├── Log Service
├── Protocol Service
└── Device Manager
```

例如：

```c
Service_Debug_Printf();
Service_Log_Write();
Service_Communication_Send();
```

Service 不应该直接操作 MCU 寄存器。

---

# 7. Driver 层

Driver 负责具体外设设备或协议驱动。

例如：

```text
Driver
├── W25Qxx
├── EEPROM
├── LCD
├── OLED
├── IMU
├── Temperature Sensor
├── Motor Driver
└── CAN Device
```

例如：

```c
W25Qxx_Init();
W25Qxx_Read();
W25Qxx_Write();

IMU_Init();
IMU_ReadData();
```

Driver 只关注设备本身，不负责最终业务。

---

# 8. BSP 层

BSP 是 MCU / Board 与 Driver 之间的硬件适配层。

例如：

```text
BSP
├── BSP_GPIO
├── BSP_UART
├── BSP_CAN
├── BSP_SPI
├── BSP_I2C
├── BSP_ADC
├── BSP_TIMER
└── BSP_PWM
```

例如：

```c
BSP_GPIO_Write();
BSP_UART_Send();
BSP_SPI_Transmit();
BSP_I2C_Read();
```

BSP 内部可以调用 CubeMX 生成的 HAL：

```c
HAL_GPIO_WritePin();
HAL_UART_Transmit();
HAL_SPI_Transmit();
HAL_I2C_Master_Transmit();
```

这样 Driver 就不需要知道具体使用的是：

```text
SPI1
SPI2
UART1
UART3
GPIOA
GPIOB
```

---

# 9. CubeMX 目录边界

推荐保留 CubeMX 原始目录：

```text
Core/
Drivers/
Middlewares/
```

CubeMX 负责：

```text
Core/
├── Inc/
│   ├── main.h
│   └── ...
│
├── Src/
│   ├── main.c
│   ├── stm32xx_it.c
│   ├── system_stm32xx.c
│   └── ...
│
└── Startup/
```

以及：

```text
Drivers/
Middlewares/
```

原则：

> 不建议 AI Generator 修改 CubeMX 自动生成区域中的核心初始化代码。

---

# 10. AI 管理目录

推荐增加：

```text
BSP/
Driver/
Service/
Application/
Config/
Common/
```

最终目录：

```text
Project/
│
├── Core/                  # CubeMX
├── Drivers/               # CubeMX / ST
├── Middlewares/           # CubeMX
│
├── BSP/                   # AI / User
│   ├── GPIO/
│   ├── UART/
│   ├── CAN/
│   ├── SPI/
│   ├── I2C/
│   └── ADC/
│
├── Driver/                # AI / User
│   ├── Flash/
│   ├── EEPROM/
│   ├── Sensor/
│   └── Display/
│
├── Service/               # AI / User
│   ├── Debug/
│   ├── Communication/
│   ├── Storage/
│   └── Log/
│
├── Application/           # AI / User
│   ├── App/
│   ├── Task/
│   └── StateMachine/
│
├── Config/                # AI / User
│
└── Common/                # AI / User
```

---

# 11. 模块设计规范

每一个模块推荐至少包含：

```text
Module/
├── module_xxx.h
└── module_xxx.c
```

例如：

```text
BSP/UART/
├── bsp_uart.h
└── bsp_uart.c
```

Driver：

```text
Driver/W25Qxx/
├── drv_w25qxx.h
└── drv_w25qxx.c
```

Service：

```text
Service/Debug/
├── service_debug.h
└── service_debug.c
```

Application：

```text
Application/App/
├── app_main.h
└── app_main.c
```

---

# 12. 接口设计原则

模块必须通过 Header 暴露接口。

例如：

```c
#ifndef BSP_UART_H
#define BSP_UART_H

#include <stdint.h>

typedef enum
{
    BSP_UART_OK = 0,
    BSP_UART_ERROR,
    BSP_UART_BUSY,
    BSP_UART_TIMEOUT
} BSP_UART_Status_t;

BSP_UART_Status_t BSP_UART_Init(void);

BSP_UART_Status_t BSP_UART_Send(
    const uint8_t *data,
    uint16_t length
);

#endif
```

Application 不允许直接访问：

```c
UART_HandleTypeDef huart1;
```

也不应该直接调用：

```c
HAL_UART_Transmit();
```

---

# 13. UART 示例

## 13.1 BSP

```text
BSP/UART/
├── bsp_uart.h
└── bsp_uart.c
```

接口：

```c
void BSP_UART_Init(void);

int BSP_UART_Send(
    const uint8_t *data,
    uint16_t length
);
```

内部：

```c
HAL_UART_Transmit(
    &huart1,
    data,
    length,
    1000
);
```

---

# 14. CAN 示例

目录：

```text
BSP/CAN/
├── bsp_can.h
└── bsp_can.c
```

接口：

```c
typedef struct
{
    uint32_t id;
    uint8_t  data[8];
    uint8_t  length;
} BSP_CAN_Frame_t;

int BSP_CAN_Init(void);

int BSP_CAN_Send(
    const BSP_CAN_Frame_t *frame
);
```

Driver 可以进一步封装具体 CAN 设备：

```text
Driver/CAN_Device/
├── drv_can_device.h
└── drv_can_device.c
```

Service 可以进一步实现：

```text
Service/Communication/
├── service_communication.h
└── service_communication.c
```

---

# 15. GPIO 示例

```text
BSP/GPIO/
├── bsp_gpio.h
└── bsp_gpio.c
```

接口：

```c
typedef enum
{
    BSP_GPIO_LOW = 0,
    BSP_GPIO_HIGH
} BSP_GPIO_Level_t;

void BSP_GPIO_Write(
    uint16_t pin,
    BSP_GPIO_Level_t level
);

BSP_GPIO_Level_t BSP_GPIO_Read(
    uint16_t pin
);
```

更推荐在大型项目中进一步抽象成逻辑名称：

```c
BSP_LED_Set(LED_STATUS, true);
```

而不是：

```c
HAL_GPIO_WritePin(GPIOB, GPIO_PIN_5, GPIO_PIN_SET);
```

---

# 16. SPI 示例

```text
BSP/SPI/
├── bsp_spi.h
└── bsp_spi.c
```

接口：

```c
int BSP_SPI_Transmit(
    uint8_t bus,
    const uint8_t *data,
    uint16_t length
);

int BSP_SPI_Receive(
    uint8_t bus,
    uint8_t *data,
    uint16_t length
);

int BSP_SPI_TransmitReceive(
    uint8_t bus,
    const uint8_t *tx,
    uint8_t *rx,
    uint16_t length
);
```

Driver 不需要知道：

```text
SPI1
SPI2
SPI3
```

这些信息由 Config / BSP 管理。

---

# 17. I2C 示例

```text
BSP/I2C/
├── bsp_i2c.h
└── bsp_i2c.c
```

接口：

```c
int BSP_I2C_Write(
    uint8_t bus,
    uint8_t address,
    const uint8_t *data,
    uint16_t length
);

int BSP_I2C_Read(
    uint8_t bus,
    uint8_t address,
    uint8_t *data,
    uint16_t length
);
```

---

# 18. ADC 示例

```text
BSP/ADC/
├── bsp_adc.h
└── bsp_adc.c
```

接口：

```c
uint16_t BSP_ADC_Read(
    uint8_t channel
);
```

如果使用 DMA：

```c
int BSP_ADC_StartDMA(
    uint16_t *buffer,
    uint16_t length
);
```

---

# 19. Config 层

Config 用于描述项目级硬件和软件配置。

例如：

```text
Config/
├── project_config.h
├── bsp_config.h
├── driver_config.h
└── service_config.h
```

示例：

```c
#define PROJECT_NAME        "DemoController"

#define BSP_DEBUG_UART      1
#define BSP_CAN_ENABLE      1
#define BSP_SPI_ENABLE      1
#define BSP_I2C_ENABLE      1
#define BSP_ADC_ENABLE      1
```

---

# 20. Project YAML

AI Generator 的核心输入文件建议采用 YAML。

示例：

```yaml
project:
  name: DemoController
  version: 0.1
  mcu: STM32G431CBT6
  toolchain: STM32CubeIDE
  language: C

cubemx:
  ioc: DemoController.ioc
  generated_code: true

architecture:
  layers:
    - Application
    - Service
    - Driver
    - BSP
    - HAL

modules:

  - name: gpio
    layer: BSP
    type: peripheral
    enabled: true
    interface:
      header: bsp_gpio.h
      source: bsp_gpio.c

  - name: uart
    layer: BSP
    type: peripheral
    enabled: true
    interface:
      header: bsp_uart.h
      source: bsp_uart.c

  - name: can
    layer: BSP
    type: peripheral
    enabled: true
    interface:
      header: bsp_can.h
      source: bsp_can.c

  - name: spi
    layer: BSP
    type: peripheral
    enabled: true
    interface:
      header: bsp_spi.h
      source: bsp_spi.c

  - name: i2c
    layer: BSP
    type: peripheral
    enabled: true
    interface:
      header: bsp_i2c.h
      source: bsp_i2c.c

  - name: adc
    layer: BSP
    type: peripheral
    enabled: true
    interface:
      header: bsp_adc.h
      source: bsp_adc.c

  - name: w25qxx
    layer: Driver
    type: device
    enabled: true
    depends_on:
      - spi

  - name: communication
    layer: Service
    type: service
    enabled: true
    depends_on:
      - uart
      - can

  - name: debug
    layer: Service
    type: service
    enabled: true
    depends_on:
      - uart

  - name: app
    layer: Application
    type: application
    enabled: true
    depends_on:
      - communication
      - debug
      - w25qxx
```

---

# 21. 模块依赖关系

例如：

```text
Application/app
        │
        ├───────────────┐
        ▼               ▼
Service/Debug     Service/Communication
        │               │
        ▼               ▼
      BSP/UART       BSP/UART
                         │
                         ▼
                      BSP/CAN
                         │
                         ▼
                        HAL
```

W25Qxx：

```text
Application
     │
     ▼
Driver/W25Qxx
     │
     ▼
BSP/SPI
     │
     ▼
HAL_SPI
```

---

# 22. 禁止的依赖

以下情况禁止：

```text
BSP → Application
BSP → Service
Driver → Application
Driver → Service
HAL → Driver
HAL → Service
HAL → Application
```

例如：

```c
// 错误
#include "app_main.h"
```

不应该出现在：

```text
BSP
Driver
```

中。

---

# 23. AI Generator 的工作流程

最终 AI Generator 应按照以下步骤工作：

```text
Step 1
读取 project.yaml

        ↓

Step 2
读取 CubeMX / IOC 信息

        ↓

Step 3
分析 MCU 外设

        ↓

Step 4
建立硬件资源映射

        ↓

Step 5
建立软件模块依赖

        ↓

Step 6
生成目录

        ↓

Step 7
生成 .h / .c

        ↓

Step 8
生成 Config

        ↓

Step 9
生成 Application 示例

        ↓

Step 10
检查依赖关系

        ↓

Step 11
生成工程
```

---

# 24. AI 生成代码的基本规则

AI 不允许随意创造硬件资源。

例如 YAML：

```yaml
spi:
  bus: SPI1
```

AI 只能使用：

```text
SPI1
```

不能自行修改成：

```text
SPI2
```

如果 YAML 与 CubeMX 配置冲突：

```text
YAML:
SPI1

CubeMX:
SPI2
```

AI 应报告：

```text
ERROR:

Module: W25Qxx
Required peripheral: SPI1
CubeMX configuration: SPI2

Hardware mapping conflict detected.
Generation aborted.
```

而不是自动猜测。

---

# 25. AI 生成代码的 TODO 规则

如果 AI 无法确定具体实现：

必须生成：

```c
/* TODO:
 * Implement device-specific operation.
 */
```

禁止：

```text
猜测寄存器
猜测设备 ID
猜测协议
猜测时序
猜测硬件连接
```

---

# 26. 自动生成文件示例

AI Generator 输入：

```yaml
- name: uart
  layer: BSP
```

自动生成：

```text
BSP/UART/
├── bsp_uart.h
└── bsp_uart.c
```

`bsp_uart.h`：

```c
#ifndef BSP_UART_H
#define BSP_UART_H

#include <stdint.h>

typedef enum
{
    BSP_UART_OK = 0,
    BSP_UART_ERROR,
    BSP_UART_BUSY,
    BSP_UART_TIMEOUT
} BSP_UART_Status_t;

BSP_UART_Status_t BSP_UART_Init(void);

BSP_UART_Status_t BSP_UART_Send(
    const uint8_t *data,
    uint16_t length
);

#endif
```

`bsp_uart.c`：

```c
#include "bsp_uart.h"
#include "main.h"

BSP_UART_Status_t BSP_UART_Init(void)
{
    return BSP_UART_OK;
}

BSP_UART_Status_t BSP_UART_Send(
    const uint8_t *data,
    uint16_t length
)
{
    if ((data == NULL) || (length == 0))
    {
        return BSP_UART_ERROR;
    }

    /* TODO:
     * Call CubeMX generated HAL UART interface.
     */

    return BSP_UART_OK;
}
```

---

# 27. 目录最终示例

```text
DemoController/
│
├── Core/
│   ├── Inc/
│   ├── Src/
│   └── Startup/
│
├── Drivers/
│
├── Middlewares/
│
├── BSP/
│   ├── GPIO/
│   │   ├── bsp_gpio.h
│   │   └── bsp_gpio.c
│   │
│   ├── UART/
│   │   ├── bsp_uart.h
│   │   └── bsp_uart.c
│   │
│   ├── CAN/
│   │   ├── bsp_can.h
│   │   └── bsp_can.c
│   │
│   ├── SPI/
│   │   ├── bsp_spi.h
│   │   └── bsp_spi.c
│   │
│   ├── I2C/
│   │   ├── bsp_i2c.h
│   │   └── bsp_i2c.c
│   │
│   └── ADC/
│       ├── bsp_adc.h
│       └── bsp_adc.c
│
├── Driver/
│   ├── W25Qxx/
│   │   ├── drv_w25qxx.h
│   │   └── drv_w25qxx.c
│   │
│   └── Sensor/
│       ├── drv_sensor.h
│       └── drv_sensor.c
│
├── Service/
│   ├── Debug/
│   │   ├── service_debug.h
│   │   └── service_debug.c
│   │
│   ├── Communication/
│   │   ├── service_communication.h
│   │   └── service_communication.c
│   │
│   └── Storage/
│       ├── service_storage.h
│       └── service_storage.c
│
├── Application/
│   ├── App/
│   │   ├── app_main.h
│   │   └── app_main.c
│   │
│   ├── Task/
│   │   ├── app_task.h
│   │   └── app_task.c
│   │
│   └── StateMachine/
│       ├── app_state.h
│       └── app_state.c
│
├── Config/
│   ├── project_config.h
│   └── bsp_config.h
│
├── Common/
│   ├── common_types.h
│   ├── common_error.h
│   └── common_utils.h
│
└── project.yaml
```

---

# 28. CubeMX 与 AI 的职责划分

| 内容 | CubeMX | AI Generator |
|---|---:|---:|
| MCU 选择 | ✅ | ❌ |
| Pin 配置 | ✅ | ❌ |
| Clock 配置 | ✅ | ❌ |
| GPIO 初始化 | ✅ | ❌ |
| UART 初始化 | ✅ | ❌ |
| CAN 初始化 | ✅ | ❌ |
| SPI 初始化 | ✅ | ❌ |
| I2C 初始化 | ✅ | ❌ |
| ADC 初始化 | ✅ | ❌ |
| DMA | ✅ | ❌ |
| NVIC | ✅ | ❌ |
| HAL | ✅ | ❌ |
| BSP | ❌ | ✅ |
| Driver | ❌ | ✅ |
| Service | ❌ | ✅ |
| Application | ❌ | ✅ |
| 软件模块依赖 | ❌ | ✅ |
| API 骨架 | ❌ | ✅ |
| 项目目录 | 部分 | ✅ |
| 业务代码骨架 | ❌ | ✅ |
| 文档生成 | ❌ | ✅ |

---

# 29. 未来版本规划

## V0.1

当前版本：

```text
架构定义
目录定义
层级定义
依赖规则
YAML 初版
CubeMX 边界
```

---

## V0.2

增加：

```text
GPIO
UART
CAN
SPI
I2C
ADC
PWM
Timer
DMA
```

并建立统一接口规范。

---

## V0.3

增加：

```text
Task
Timer
Event
Message Queue
Callback
Interrupt
State Machine
```

---

## V0.4

建立 Driver 模板库：

```text
W25Qxx
EEPROM
OLED
LCD
IMU
Temperature
Encoder
Motor
CAN Device
```

---

## V0.5

建立 AI Prompt / Rule Engine：

```text
project.yaml
      ↓
Architecture Rules
      ↓
Module Rules
      ↓
Code Templates
      ↓
AI Generation
```

---

## V0.6

支持自动分析：

```text
.ioc
 ↓
Hardware Resource Map
 ↓
project.yaml
```

实现：

> CubeMX 工程 → 自动生成软件架构描述。

---

## V0.7

支持代码检查：

```text
Dependency Check
API Check
Naming Check
Layer Check
Unused Module Check
Conflict Check
```

---

## V0.8

支持工程更新：

```text
CubeMX 修改配置
        ↓
AI Generator
        ↓
只更新受影响模块
```

目标：

> 不覆盖用户已经编写的业务代码。

---

## V1.0

最终目标：

```text
                ┌──────────────┐
                │ CubeMX .ioc  │
                └──────┬───────┘
                       │
                       ▼
              Hardware Analysis
                       │
                       ▼
              project.yaml
                       │
                       ▼
              AI Architecture
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
         BSP         Driver       Service
          │            │            │
          └────────────┼────────────┘
                       ▼
                  Application
                       │
                       ▼
                Buildable Project
```

最终实现：

> **配置硬件 → 描述接口 → AI 自动生成完整 STM32 软件架构。**

---

# 30. 核心理念

本项目不是为了重新实现 CubeMX。

而是：

> **CubeMX 解决“硬件怎么配”，AI 解决“软件怎么组织”。**

最终希望形成一种新的 STM32 开发模式：

```text
传统：

CubeMX
  ↓
生成工程
  ↓
人工建目录
  ↓
人工写 BSP
  ↓
人工写 Driver
  ↓
人工写 Service
  ↓
人工写 Application
  ↓
人工维护接口
```

新的模式：

```text
CubeMX
  ↓
硬件配置
  ↓
Interface Specification
  ↓
AI
  ↓
自动生成：
    BSP
    Driver
    Service
    Application
    Config
    API
    Documentation
```

最终目标不是让 AI 替代工程师，而是：

> **把重复性的 STM32 工程架构工作标准化、模板化、自动化，让工程师把时间集中在真正的功能和技术问题上。**
