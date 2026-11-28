# 运行步骤

1. [下载提交包](https://github.com/Ruyaaaaaa/llvm-bolt-hot-fallthrough-course/raw/refs/heads/main/51290713104-%E8%94%A1%E6%99%AF%E6%AE%8A-BOLT%E8%AF%BE%E7%A8%8B%E9%A1%B9%E7%9B%AE.zip) 并解压。启动 Docker，在解压后的目录打开终端。
2. 导入镜像，运行快速验证。

   ```bash
   docker load -i bolt-course-linux-amd64.tar.gz
   docker run --rm --network none localhost/bolt-course:course-submission-1b2cd806
   ```

3. 如需复现报告中的计时实验，在 Linux 或 WSL 的 Bash 中运行以下命令。结果保存在 `reproduced/run1`。

   ```bash
   mkdir -p reproduced
   docker run --rm --network none -v "$PWD/reproduced:/results" \
     localhost/bolt-course:course-submission-1b2cd806 \
     --output /results/run1 --pairs 31 --iterations 600000000 --lua-rounds 450
   ```
