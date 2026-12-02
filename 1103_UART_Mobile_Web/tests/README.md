# Protocol tests

测试只编译协议模块，不链接 STM32 HAL。

## 已执行

`test_clock_protocol.c` 覆盖：

- 参考包 `1A 0B 1C 06 09 29 21`；
- 非法月份；
- 2026-02-30；
- 闰年 2 月 29 日；
- 非闰年 2 月 29 日；
- 星期 0 和 8；
- 24 时、60 分、60 秒；
- 2100 年越界；
- 每月天数。

当前验证环境中的该组测试返回 0，并输出
`all clock protocol tests passed`。

## 已编写但受本机策略限制

`test_uart_protocol.c` 覆盖队列 127 字节容量、溢出计数、环形回绕、
完整包发布、非法包拒绝、后续分组恢复、255 到 0 应答回绕和分组复位。
源代码可编译，但当前 Windows 应用程序控制策略阻止运行新生成的
本地测试 DLL，因此不把该组结果记为“已执行通过”。

普通 Windows 环境可用 MSYS2 GCC 运行：

```powershell
gcc -std=c11 -Wall -Wextra -Werror -DTEST_LIBRARY -shared `
  -ICore/Inc tests/test_uart_protocol.c `
  Core/Src/uart_protocol.c Core/Src/clock_protocol.c `
  -o tests/test_uart_protocol.dll
```

这部分逻辑同时已由 ARM Compiler 6 编译进最终固件。
