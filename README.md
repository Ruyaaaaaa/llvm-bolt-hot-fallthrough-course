# LLVM BOLT 热块顺序落入优化

系统优化课程项目。在 BOLT 修复分支前，根据训练时得到的分支计数，将满足条件的热基本块移到条件分支之后，使最常执行的路径可以顺序进入热块。选项 `--late-hot-fallthrough` 默认关闭。

## 下载作业

[下载正式提交包](https://github.com/Ruyaaaaaa/llvm-bolt-hot-fallthrough-course/releases/download/course-v1/bolt-course-submission.zip) · [查看发布页](https://github.com/Ruyaaaaaa/llvm-bolt-hot-fallthrough-course/releases/tag/course-v1)

解压后包含三项材料。

| 文件 | 内容 |
| --- | --- |
| LLVM BOLT 热块顺序落入优化.docx | 设计与实验报告，含反汇编对照、运行时间和适用范围 |
| late-hot-fallthrough.patch | 基于 LLVM 主线提交 `1b2cd8063e7c837da78f2edd79de3c652bb489fb` 的实现 |
| bolt-course-linux-amd64.tar.gz | Linux x86-64 Docker 镜像，含修改后的 llvm-bolt、测试负载和实验脚本 |

## 快速复现

解压作业包，在包含镜像文件的目录执行以下两行。第一行导入镜像，第二行运行九组用例的快速验证。

```bash
docker load -i bolt-course-linux-amd64.tar.gz
docker run --rm --network none localhost/bolt-course:course-submission-1b2cd806
```

完整计时使用 31 对交替测量。在 Linux 或 WSL 的 Bash 中运行以下命令，结果会写入当前目录下的 `reproduced/run1`。

```bash
mkdir -p reproduced
docker run --rm --network none -v "$PWD/reproduced:/results" localhost/bolt-course:course-submission-1b2cd806 --output /results/run1 --pairs 31 --iterations 600000000 --lua-rounds 450
```
