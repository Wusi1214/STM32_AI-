# STM32 AI Project Specification V0.4

**主题：Driver Template Library（驱动模板库）**  
**版本：V0.4 设计草案**  
**继承：V0.2 静态架构 + V0.3 运行时架构**

## 1. 目标

把重复设备驱动开发改为“经过验证的模板 + 参数绑定 + 代码生成 + 验证”。AI 不得根据设备名称猜测寄存器、协议、引脚、时序和硬件能力。模板应记录适用型号、数据手册版本、许可和测试状态。

依赖方向：`Application → Service → Driver → BSP → HAL/LL`。Driver 不直接访问 CubeMX 生成的 `hspi1`、`hi2c1` 等句柄，而通过 BSP 抽象接口绑定逻辑资源。

## 2. 新增 project.yaml 字段

```yaml
driver_library:
  schema_version: '0.4'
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
    version: '1.0.0'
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
      context: task
      timeout_ms: 1000
      concurrency: external_mutex
      mutex: flash_bus_mutex
```

以上数值仅为示例输入，必须与所选器件完整型号、数据手册、板卡供电、连线和 BSP 能力核对，不能当成自动推断值。

## 3. 驱动库目录

```text
DriverLibrary/
├── manifest.yaml
├── schema/
│   ├── driver-template.schema.json
│   └── driver-instance.schema.json
├── interfaces/
│   ├── spi_bus.h
│   ├── i2c_bus.h
│   ├── uart_bus.h
│   └── gpio_control.h
├── templates/
│   ├── storage/w25q64/1.0.0/
│   │   ├── template.yaml
│   │   ├── include/driver.h.j2
│   │   ├── src/driver.c.j2
│   │   ├── tests/
│   │   └── README.md
│   ├── memory/eeprom/
│   ├── sensor/mpu6050/
│   ├── sensor/ina219/
│   └── display/ssd1306/
├── adapters/
│   ├── stm32_hal_spi/
│   └── stm32_hal_i2c/
└── tests/
```

此处为规划目录，不代表列出的驱动模板已经实现或验证。

## 4. 模板元数据契约

每个模板必须提供 `template.yaml`：

```yaml
template:
  id: storage/w25q64
  version: '1.0.0'
  status: experimental # experimental | verified | deprecated
  license: 'REQUIRED'
  source:
    datasheet: 'REQUIRED: exact document and revision'
    supported_parts: ['REQUIRED: exact part numbers']
  compatibility:
    architecture: ['V0.2', 'V0.3', 'V0.4']
    language: c11
  required_interfaces:
    - id: spi
      operations: [init, transfer, lock, unlock]
    - id: cs
      operations: [set_active, set_inactive]
  parameters:
    - name: capacity_bytes
      type: integer
      required: true
      min: 1
    - name: page_size
      type: integer
      required: true
      min: 1
    - name: sector_size
      type: integer
      required: true
      min: 1
    - name: spi_mode
      type: integer
      required: true
      enum: [0, 1, 2, 3]
  features:
    available: [read, page_program, sector_erase, read_id]
  outputs:
    header: drv_w25q64.h
    source: drv_w25q64.c
  tests:
    unit: tests/test_w25q64.c
    hardware: tests/hardware_test_plan.md
```

另外必须定义：错误码映射、初始化/反初始化、资源占用、并发策略、执行上下文、超时、功能开关、测试证据。器件修订差异须明确描述，不能只靠一个通用设备名混用。

## 5. BSP 抽象接口

模板仅调用抽象总线和片选操作：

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

具体 HAL 句柄由 BSP Adapter 持有；Driver 模板不得通过 `main.h` 直接访问全局硬件句柄。阻塞式接口默认只允许 Task Context，ISR-safe 接口须另行声明和验证。

## 6. Driver 实例绑定规则

1. `template` 必须在 manifest 中存在且版本匹配。
2. `logical_resource` 必须在 V0.2 hardware 中声明，且经 `.ioc` 校验。
3. CS、RESET、IRQ 等资源必须逐一绑定，不允许自动猜测。
4. 模板要求的 BSP 操作必须全部存在，签名、同步/异步语义和执行上下文兼容。
5. 依赖须符合 V0.2 单向分层和 V0.3 Runtime Context。
6. 功能开关只能启用模板声明支持的功能。
7. 参数不完整、超范围或互相矛盾时停止生成。

## 7. 生成流程

```text
CubeMX .ioc + project.yaml
          ↓
Hardware Mapping Validation
          ↓
Template Manifest / Version Resolution
          ↓
Parameter + Feature + Interface Validation
          ↓
Dependency / Runtime Context Validation
          ↓
Lockfile + Deterministic Render
          ↓
Compile + Static Checks + Unit Tests
          ↓
Generated Driver + Validation Report
```

生成器输出 `driver.lock.yaml`，记录模板 ID、版本、内容哈希、参数摘要、生成器版本和数据手册标识。相同输入应生成相同结果。先写入临时目录，验证通过后提交，避免半成品覆盖现有工程。

## 8. 生成代码和用户代码隔离

```text
Driver/
└── W25Q64/
    ├── generated/
    │   ├── drv_w25q64.c
    │   └── drv_w25q64.h
    └── user/
        ├── drv_w25q64_port.c
        └── drv_w25q64_port.h
```

`generated/` 只由生成器管理；`user/` 不自动覆盖。升级时依据 lockfile 和 API 签名生成差异报告，不直接合并覆盖用户改动。CubeMX Managed Code 永远由 CubeMX 管理。

## 9. 错误码规范

| 错误码 | 条件 | 处理 |
|---|---|---|
| TPL001 | 模板不存在 | 停止 |
| TPL002 | 模板版本不兼容 | 停止 |
| TPL003 | 必需参数缺失 | 停止 |
| TPL004 | 参数越界或冲突 | 停止 |
| TPL005 | BSP 接口不满足 | 停止 |
| TPL006 | 器件型号/数据手册不匹配 | 停止 |
| TPL007 | 执行上下文冲突 | 停止 |
| TPL008 | 生成路径冲突 | 停止 |
| TPL009 | 构建/测试失败 | 不得标记 verified |
| TPL010 | 策略禁止未验证模板 | 停止 |

## 10. 第一阶段：W25Q64 模板

建议先只完整落地一个模板：SPI 抽象、CS 控制、读 ID、读数据、页编程、扇区擦除、BUSY 轮询、超时和错误码。先使用 mock BSP 做主机单测，再在指定板卡及完整器件型号上做硬件验证。

验收用例：

- 读 ID 与预期器件核对，错误器件拒绝初始化。
- 地址和长度越界拒绝；零长度行为明确。
- 页边界写入正确拆分；擦除前置条件明确。
- BUSY 轮询有超时；总线错误与设备超时区分。
- CS 在成功、失败和超时路径均正确释放。
- 并发访问受到保护；ISR 调用阻塞接口被拒绝。
- 文档明确写入中断/断电风险，不虚构原子性。
- 编译、静态检查、mock 单测和硬件读写回读报告可追溯。

第二阶段再依次抽取 EEPROM、MPU6050、INA219、SSD1306 等模板；每个模板单独版本管理和验证，不把不同协议设备强行套用同一实现。

## 11. V0.4 验收标准

- [ ] manifest 与模板版本可解析和锁定。
- [ ] 参数、器件型号和数据手册引用可核验。
- [ ] BSP 接口映射与 `.ioc` 一致。
- [ ] 依赖与执行上下文通过 V0.2/V0.3 校验。
- [ ] 相同输入输出可复现。
- [ ] 生成代码与用户代码隔离。
- [ ] 缺参或冲突时停止，不允许 AI 猜测。
- [ ] W25Q64 mock 测试及指定硬件测试完成。
- [ ] 生成验证报告和升级差异报告。

## 12. 后续路线

**V0.5**：实现 Schema Validator、模板解析器、规则引擎、Generator CLI 和 CI。  
**V0.6**：解析 CubeMX `.ioc`，形成可验证的 Hardware Resource Map。  
**V1.0**：完整端到端工程生成、构建和审查。

**V0.4 核心：建立可追溯、可测试、可版本化的驱动模板规范，而不是仅凭设备名称生成看似完整的代码。**
