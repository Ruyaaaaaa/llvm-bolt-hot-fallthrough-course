# LLVM BOLT 热块顺序落入优化

系统优化课程项目（一） · 蔡景殊 · 51290713104

本项目为 LLVM BOLT 增加了一个基本块布局选项，让程序在常走的分支上可以顺序执行到下一个热块，减少跳转。

[下载课程项目提交包](https://github.com/Ruyaaaaaa/llvm-bolt-hot-fallthrough-course/raw/refs/heads/main/51290713104-%E8%94%A1%E6%99%AF%E6%AE%8A-BOLT%E8%AF%BE%E7%A8%8B%E9%A1%B9%E7%9B%AE.zip)。包内含代码补丁、设计报告和 Docker 镜像。镜像中已包含 `llvm-bolt`、测试负载和测试脚本。
