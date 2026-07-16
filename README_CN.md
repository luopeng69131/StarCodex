<div align="center">

# StarCodex

### 面向 Starlink 测量分析与实验自动化的动态编程框架

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-2E8B57.svg)](LICENSE)
[![Dataset](https://img.shields.io/badge/Data-StarNet-0B7285)](https://github.com/ConnectedSystemsLab/StarNet)

[English](README.md) | [简体中文](README_CN.md)

</div>

## 研究背景

Starlink 测量数据持续来自不同应用、地区、时间和链路状态。为了将这些数据转化为
可靠的数据审计、profile 描述、hard-case benchmark、风险窗口、实验图表和案例，
分析程序需要随观测数据持续更新，并让输出结果与测量证据保持关联。

<p align="center">
  <img src="assets/starcodex_background.jpg" width="96%" alt="Starlink 测量分析问题">
</p>

## 项目简介

StarCodex 将持续到来的 Starlink 测量数据转化为可执行、可检查的分析产物。
系统根据当前分析状态发现缺失的数据、profile、特征、失败或实验分析，将缺口
组织为结构化 coding task，再由 Codex 生成或修复分析程序。程序通过代码、数据、
测量语义和输出检查后，产物才会写入 Artifact Memory 并更新分析状态。

核心能力包括：

- analysis-gap detection 与任务构造；
- Codex CLI 代码生成和基于反馈的修复；
- 分层 artifact validation；
- Artifact Memory 与跨批次状态更新；
- 面向 StarNet ZIP 数据的流式固定时长切分。

<p align="center">
  <img src="assets/starcodex_concept.png" width="92%" alt="StarCodex 概念图">
</p>

## 快速开始

```bash
git clone https://github.com/luopeng69131/StarCodex.git
cd StarCodex
python -m pip install -e .
starcodex demo --workspace outputs/demo
```

使用已安装并登录的 Codex CLI：

```bash
starcodex run \
  --batch examples/demo_batch.json \
  --workspace outputs/codex \
  --backend codex \
  --reasoning-effort high
```

## StarNet 数据处理

请根据
[ConnectedSystemsLab/StarNet](https://github.com/ConnectedSystemsLab/StarNet)
的说明获取官方数据压缩包，然后执行：

```bash
starcodex prepare-starnet \
  --data-root /path/to/starnet-archives \
  --output outputs/starnet
```

默认协议从压缩包流式生成 10 分钟有效测量片段，并输出
`valid_segments.csv` 与 `processing_audit.json`。详细逻辑见
[数据协议](docs/DATASET.md)。

## 致谢

本项目使用 [StarNet](https://github.com/ConnectedSystemsLab/StarNet) 公开测量数据。
使用该数据集时，请同时引用 StarNet 原始工作。
