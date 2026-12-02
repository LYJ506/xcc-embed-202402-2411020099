# SmartEnvLab — STM32 DHT11 串口到网页

本工程基于第 11 章 `1101 USARTLCD` 和第 17 章 `1701 BitBand DHT11`，
把已有本机显示实验扩展为：

```text
PC13 DHT11 -> STM32 -> USART1/USB -> Windows 串口网关 -> HTTP :8765
                                                       -> 本机或手机浏览器
```

开发板不使用 Wi-Fi；电脑承担串口到网络的网关。电脑异常、网页关闭或串口
断开不会停止 LCD、数码管、软件时钟、DHT11 采集和按键调时。

## 当前验证状态

- Keil MDK ARM Compiler 6.24 完整重建：`0 Error(s), 0 Warning(s)`。
- 固件大小：Code 13252 B + RO-data 13964 B；RW-data 36 B + ZI-data 1884 B。
- Python 软件测试：协议、缓存、过期、HTTP、模拟器、收尾关闭和串口重连共 29 项。
- 确定性模拟模式已实际启动，`POST /api/time` 返回 HTTP 202，随后收到
  模拟 `TIME,OK`。
- 当前未连接开发板、真实 DHT11 或 CMSIS-DAP；T1–T10 的实板项目必须在
  用户下载固件后完成，不能把模拟结果写成硬件通过。

## 硬件与固定配置

| 项目 | 配置 |
| --- | --- |
| MCU | STM32F407ZET6，LQFP144 |
| 晶振 | HSE 8 MHz |
| 主频 | SYSCLK 168 MHz，HCLK 168 MHz |
| APB1/定时器 | APB1 42 MHz，APB1 定时器 84 MHz |
| TIM6 | PSC 8399，ARR 9999，1 Hz 软件秒 |
| TIM7 | PSC 83，ARR 999，1 kHz 数码管扫描 |
| DHT11 | PC13，动态切换开漏输出/双边沿输入 |
| LCD/数码管 | FSMC NE3/NE4，沿用原工程 |
| 按键 | PE0/1/2 分别调时/分/秒 |
| 运行时串口 | USART1 PA9/PA10，115200 8N1，无流控 |
| 下载调试 | CMSIS-DAP/SWD，PA13/PA14 |

不要用旧回显工程的 HSI16 MHz 配置覆盖本工程时钟。

## 打开与下载固件

1. 使用 Keil 打开
   [`MDK-ARM/UartDhtLab.uvprojx`](MDK-ARM/UartDhtLab.uvprojx)。
2. 选择 `STM32F407ZETx` 和已安装的 Arm Compiler 6。
3. 确认 `Use MicroLIB` 已开启，C 标准为 C99/C11。
4. Include Paths 应包含 `Core/Inc`、HAL Inc/Legacy、CMSIS Device Include
   和 CMSIS Include。
5. 选择 CMSIS-DAP、SWD 下载，Flash 算法匹配 STM32F4 512 KB。
6. F7 编译，F8 下载；验证日志出现 `0 Error(s)` 与 Verify OK。
7. 退出调试并按板载复位，确认 LCD、数码管、DHT11 和按键可独立运行。

`.ioc` 文件仍为 `Template.ioc`。如用 CubeMX 重新生成，必须先备份
`Core`，并确认生成后没有删除 `clock_app.c`、`device_protocol.c`、
`dht11.c`、`display.c`、`uart_protocol.c` 及对应头文件。重新生成后
还要重新检查 Keil 源文件清单。

## 启动电脑网关

Python 要求 3.9 或更新版本。Windows 示例：

```powershell
# 在工程根目录打开 PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r host\requirements.txt
python -m host.server --list-ports
python -m host.server --port COM5 --http-port 8765
```

也可以使用：

```powershell
powershell -ExecutionPolicy Bypass -File host\start_host.ps1 -Port COM5
```

浏览器打开：

```text
http://127.0.0.1:8765
```

退出串口助手，确保上位机独占 COM 口。网页每秒只读取内存缓存；刷新网页
不会重新打开串口，也不会触发 DHT11 采样。

## 软件界面预检

未连接板子时可运行：

```powershell
python -m host.server --simulator --http-port 8765
```

页面会显示醒目的模拟数据警告，数据源字段为 `SIMULATED`，可用于检查布局、
缓存和校时流程，但不能代替实板验收。

## 手机通过 WLAN 访问

当前电脑的 WLAN 配置是：

```text
网卡名称：WLAN
IPv4：10.205.227.119
网关：10.205.227.254
Windows 网络类型：公用
```

让手机与电脑连接同一个 WLAN，手机浏览器访问：

```text
http://10.205.227.119:8765
```

IP 由路由器动态分配，换网络或重连后应再次执行 `ipconfig`，以 `WLAN`
网卡当时显示的 IPv4 为准。服务默认监听 `0.0.0.0:8765`，因此无需把程序
绑定到某个固定 IP。

当前 WLAN 被 Windows 标记为“公用”。首次运行时允许 Python 接收入站连接，
或仅在受控实验网络下由管理员执行：

```powershell
New-NetFirewallRule -DisplayName "SmartEnvLab 8765" -Direction Inbound `
  -Protocol TCP -LocalPort 8765 -Action Allow -Profile Public
```

本路线没有 ESP。`8765` 是电脑上的实际 HTTP 端口；`9000`、`8766` 在本
工程中没有监听。若教师另发 ESP 方案，这两个端口属于该方案的
ESP/网关配置，不能用手机 IP 或电脑 IP 互换，也不能把本机回环地址
`127.0.0.1` 当成手机可访问地址。

如果课程验收明确要求热点，也可以改用手机热点或电脑热点；此时重新查询
对应网卡 IPv4，并把上面的 URL 主机部分替换为新的地址。

## 业务协议

所有上行消息为 ASCII/UTF-8 安全的单行文本，以 `\r\n` 结束。

```text
ENV,<采集序号>,<温度×10>,<湿度×10>,OK,YYYY-MM-DD HH:MM:SS
ERR,SENSOR,<状态码>,<累计失败次数>
ACK,<组序号>,VALID
ACK,<组序号>,INVALID
TIME,OK,YYYY-MM-DD HH:MM:SS
TIME,ERR,INVALID_DATE,YYYY-MM-DD HH:MM:SS
```

示例：

```text
ENV,17,235,620,OK,2026-12-01 13:02:22
```

表示采集序号 17、23.5 °C、62.0 %RH。固件用整数×10 传输，避免依赖浮点
格式化。每次 DHT11 成功读取发送一条 `ENV`；失败发送 `ERR,SENSOR`，
保留上次成功值。

下行仍是无帧头的七字节：

```text
[年-2000, 月, 日, 星期1-7, 时, 分, 秒]
```

上位机先发送七个 `0xFF`。固件把 `0xFF` 作为重同步标记，立即清空当前
七字节分组但不进入日期包；随后发送实际七字节。选 `0xFF` 是因为有效日期
包中任何字段都不可能为 255，而 `0x00` 可以合法表示 2000 年、0 时、0 分
或 0 秒，不能可靠地承担边界标记。

旧版二进制累计 ACK 不再存在。上位机必须解析 `ACK,...,VALID/INVALID`，
并用独立的 `TIME,OK` 确认校时成功。HTTP 202 只表示请求已进入队列。

## 状态规则

- `正常`：串口在线、传感器最近一次采集成功、最近有效样本不超过 7 秒。
- `采集异常`：收到 `ERR,SENSOR`，保留旧温湿度但状态非正常。
- `数据过期`：最近有效样本年龄大于 7 秒。
- `串口断开`：上位机显示断开并继续尝试重连同一 COM 口。
- `服务不可用`：页面请求失败时显示错误，不保留绿色正常状态。
- 历史最多 180 条有效样本；只保存在内存，重启上位机即清空。

COM 口名发生变化时，需停止服务后以新端口重新启动。当前版本不会在运行中
猜测另一端口。

## 测试

```powershell
python -m unittest discover -s host\tests -t . -v
```

C 协议测试使用 Arm Compiler 6 构建目标固件；电脑侧可执行：

```powershell
gcc -std=c99 -Wall -Wextra -Werror tests\test_business_protocol.c `
  Core\Src\device_protocol.c -I Core\Inc -o tests\test_business_protocol.exe
.\tests\test_business_protocol.exe

gcc -std=c99 -Wall -Wextra -Werror tests\test_uart_protocol.c `
  Core\Src\uart_protocol.c Core\Src\clock_protocol.c -I Core\Inc `
  -o tests\test_uart_protocol.exe
.\tests\test_uart_protocol.exe
```

实板测试顺序：

1. LCD、数码管、DHT11、按键本地功能。
2. 串口助手观察连续完整 `ENV`。
3. 本机网页显示并更新。
4. 手机连接同一 WLAN，访问 `http://10.205.227.119:8765`。
5. 点击校时，必须看到 `TIME,OK` 才记为成功。
6. 发送非法完整日期，确认 `TIME,ERR` 且原时钟不变。
7. 测试传感器失败、超过 7 秒无有效数据、USB 拔出/插回、服务停止。

详细逐项记录见 [实验报告](docs/实验报告.md) 和
[硬件验收记录](docs/硬件验收记录.md)。
