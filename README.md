# LLVM BOLT 热块顺序落入优化

在 x86-64 程序里，如果条件分支最常走的基本块正好排在下一块，CPU 就可以顺序执行过去，省去一次跳转。本项目给 LLVM BOLT 增加了 `--late-hot-fallthrough` 选项，在修复分支前根据执行计数调整局部块序。选项默认关闭。

[代码补丁](late-hot-fallthrough.patch) · [设计与实验报告（Word）](docs/LLVM%20BOLT%20热块顺序落入优化.docx?raw=true) · [下载完整作业包（含 Docker 镜像）](https://github.com/Ruyaaaaaa/llvm-bolt-hot-fallthrough-course/releases/download/course-v1/bolt-course-submission.zip)

## 实现

补丁基于 [LLVM 主线提交 `1b2cd806`](https://github.com/llvm/llvm-project/commit/1b2cd8063e7c837da78f2edd79de3c652bb489fb)，修改 BOLT 的 `FixupBranches` 阶段。当两个后继都没有紧跟当前块时，算法检查附近的热后继。热边至少执行 1,024 次，且计数至少是冷边的 8 倍。移动还需保留原先可以顺序执行的边。符合条件后，每个函数最多移动一个块，由 BOLT 按新的块序重建跳转。

## 实验结果

每个用例交替运行关闭和开启优化的版本，共测量 31 对。下表给出两个发生块移动的用例，加速率取逐对测量的中位数。

| 用例 | WSL2 原测 | Docker 复测 |
| --- | ---: | ---: |
| 普通热分支（`biased`） | +16.32% | +15.99% |
| 冷目标较远（`far-cold`） | +0.97% | +0.83% |

另外七个用例均未触发移动，包括已经用 ExtTSP 排序的微基准和 Lua 排序负载。开启和关闭选项生成的可执行代码段在这些用例中逐字节一致。九个用例共检查了 75 组输入，结果均与原程序一致。每个用例的逐对计时和 95% 置信区间见 [WSL2 数据](results/wsl2) 和 [Docker 数据](results/docker)。

## 快速复现

解压完整作业包，在镜像文件所在目录运行以下命令。镜像适用于 Linux x86-64，默认进行九个用例的快速验证。

```bash
docker load -i bolt-course-linux-amd64.tar.gz
docker run --rm --network none localhost/bolt-course:course-submission-1b2cd806
```

完整计时可在 Linux 或 WSL 的 Bash 中运行。逐对数据和汇总写入 `reproduced/run1`。

```bash
mkdir -p reproduced
docker run --rm --network none \
  -v "$PWD/reproduced:/results" localhost/bolt-course:course-submission-1b2cd806 \
  --output /results/run1 --pairs 31 --iterations 600000000 --lua-rounds 450
```

要查看实验怎样实现，可从[分支微基准](workloads/branch-kernel.S)、[Lua 排序负载](workloads/table-sort.lua)和[实验脚本](scripts/experiment.py)读起。[构建脚本](scripts/build-llvm.sh)会获取指定版本的 LLVM 源码、应用补丁并编译 BOLT。
