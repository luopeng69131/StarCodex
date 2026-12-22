<div align="center">

# StarCodex

**面向 Starlink 测量分析自动维护的动态编码框架**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MIT License](https://img.shields.io/badge/License-MIT-2E8B57)](LICENSE)
[![Tests](https://github.com/luopeng69131/StarCodex/actions/workflows/tests.yml/badge.svg)](https://github.com/luopeng69131/StarCodex/actions/workflows/tests.yml)

[English](README.md) · 简体中文

[仿真器](docs/SIMULATOR.md) · [数据处理](docs/DATASET.md) · [方法核心](docs/ARCHITECTURE.md)

<img src="assets/measurement-to-report.png" width="100%" alt="StarCodex 修复漏报的吞吐高估区间，并在后续批次复用诊断程序">

<sub>修复让漏报的高估事件重新出现在报告中，同一诊断程序可以继续分析后续测量。</sub>

</div>

## 为什么需要 StarCodex？

Starlink 链路容量下降时，预测值可能仍然偏高，进而影响视频码率选择。如果报告程序在文件边界重置历史，就可能漏掉整个高估事件。随着新测量陆续到来，研究者需要维持现有报告的交付，核对新的分析结果，并复用已经验证的修复。

StarCodex 将这个过程建模为两条并行路径：报告由当前程序按计划生成；发现分析缺口时，另一条路径根据报告规则和测量证据构造编码任务。候选程序通过验收后接管对应分析，用于重新生成仍在时限内的报告，并在后续批次复用。

<p align="center">
  <img src="assets/framework.png" width="94%" alt="由验收和程序采纳相连的报告生成与缺口驱动维护路径">
  <br><sub>报告生成与程序维护共享当前分析状态。</sub>
</p>

## 快速运行仿真器

离散事件仿真器建模的是**测量分析工作负载**：批次到达、报告截止时间、候选尝试、验收和程序复用。输入是一秒粒度的吞吐 CSV 和 JSON 场景，输出包含报告交付时间线、采纳的程序版本及留出批次的正确性。模拟时钟直接跳到下一个事件。示例用 Python 3.10+ 即可在本地运行，候选程序和耗时都是确定的。

~~~bash
git clone https://github.com/luopeng69131/StarCodex.git
cd StarCodex
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .

starcodex simulate --scenario examples/simulator/scenario.json --output outputs/report.json
~~~

首个候选验收失败，第二个在**模拟第 8 秒**生效。新程序找回跨文件的高估事件，**9/9** 份报告按时正确交付，**1/1** 个留出批次校验通过。完整事件、版本记录和留出批次输出见 `outputs/report.json`。

| 可调整的参数 | 适合用来研究 |
| --- | --- |
| 批次到达时间、每批依赖修复的报告数 | 报告负载与维护窗口重叠 |
| 报告期限、生成耗时、修复预算 | 修复后哪些报告来得及重算 |
| 候选顺序与尝试耗时 | 验收失败、重试和复用 |
| 历史与预测窗口、持续时间、容量上限和比例阈值 | 哪些时段构成吞吐高估事件 |

可以把报告期限改成 6 秒：第一批报告会先于修复生效到期，按时正确交付数变为 **7/9**。详见[场景配置与 Python API](docs/SIMULATOR.md)，可接入自己的报告程序。

## 使用自己的测量

从 [StarNet 项目](https://github.com/ConnectedSystemsLab/StarNet) 获取吞吐和时延测量，或直接准备自己的一秒粒度吞吐 CSV。[数据处理指南](docs/DATASET.md)介绍如何将 StarNet 日志转成仿真输入、保留缺测位置，以及查看归档覆盖情况。随仓库提供的是合成示例。

## 阅读与扩展方法核心

[架构说明](docs/ARCHITECTURE.md)列出了缺口检测、结构化任务、编码后端、验收与 Artifact Memory 对应的模块。运行下面的命令，体验任务构造到验收的基本流程：

~~~bash
starcodex demo --workspace outputs/harness
~~~

可以实现自己的编码后端，也可以接入已认证的 [Codex CLI](https://github.com/openai/codex)。[架构说明](docs/ARCHITECTURE.md)包含产物接口和运行生成代码时的工作环境建议。

## 许可证

项目代码与文档采用 [MIT](LICENSE) 许可证。示意图是 StarCodex 项目的图件，上游测量数据由各项目维护者提供。
