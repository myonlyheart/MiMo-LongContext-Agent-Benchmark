# MiMo-LongContext-Agent-Benchmark

<p align="center">
  <b>小米 MiMo 大模型 | 16亿 Token 工业级长上下文 & 多智能体开源压测项目</b>
</p>

<p align="center">
  <a href="#-项目简介">项目简介</a> •
  <a href="#-快速开始">快速开始</a> •
  <a href="#-核心模块">核心模块</a> •
  <a href="#-基准测试">基准测试</a> •
  <a href="#-项目结构">项目结构</a> •
  <a href="#-开源协议">开源协议</a>
</p>

---

## 项目简介

本项目为开源国产大模型工业级压力测试工程，专为 **小米 MiMo-V2.5-Pro** 模型设计。

项目旨在搭建一套全自动、可复现、开源公开的「**长文本解析 + 大规模代码库分析 + 多智能体并行推理 + 高并发稳定性压测**」基准测试框架。

**项目全流程开源、数据全公开、评测指标标准化**，日均高量级 Token 消耗，符合小米 MiMo 百万亿激励计划最高档位（16亿 Token）重度开发者使用场景。

### 为什么需要这个项目？

目前国内开源社区缺少针对小米 MiMo 大模型的专业基准评测库，尤其缺少：

- 超长上下文 10w+ Token 实景测试数据
- 大型工程代码库全局重构评测
- 多 Agent 高并发连续推理稳定性数据
- 国产大模型工业级落地最佳实践

本项目填补社区空白，验证 MiMo 模型极限性能。

## 快速开始

### 环境要求

- Python 3.10+
- 小米 MiMo API 访问权限（或兼容 OpenAI 格式的 API Key）

### 安装

```bash
git clone https://github.com/your-org/MiMo-LongContext-Agent-Benchmark.git
cd MiMo-LongContext-Agent-Benchmark
pip install -r requirements.txt
```

### 配置

编辑 `config/config.yaml`，填入你的 MiMo API 密钥：

```yaml
api:
  base_url: "https://api.mimo.xiaomi.com/v1"
  api_key: "your-api-key-here"
  model: "MiMo-V2.5-Pro"
```

### 运行

```bash
# 运行完整基准测试套件
python scripts/run_benchmark.py --suite full

# 仅运行长文本测试
python scripts/run_benchmark.py --suite long-context

# 仅运行代码库分析测试
python scripts/run_benchmark.py --suite codebase

# 仅运行多智能体测试
python scripts/run_benchmark.py --suite multi-agent

# 生成报告
python scripts/generate_report.py --output reports/
```

## 核心模块

### 超长文本解析模块 (`src/modules/long_context.py`)

自动导入 5w–20w 字超长技术文档、工程手册、学术论文，完成：

- 全文结构化解析
- 自动摘要、知识抽取、思维导图生成
- 长上下文完整性容错测试

### 大型代码仓库分析模块 (`src/modules/codebase_analyzer.py`)

自动遍历百级文件代码仓库，完成：

- 全局代码架构分析
- 代码漏洞检测、冗余代码清理
- 工程重构、接口优化、标准化整改

### Multi-Agent 多智能体调度模块 (`src/modules/multi_agent.py`)

实现多智能体分工协作：

| Agent | 职责 |
|-------|------|
| 需求拆解 Agent | 将复杂任务拆解为子任务 |
| 代码生成 Agent | 根据需求生成代码 |
| 错误检测 Agent | 审查代码并发现错误 |
| 文档生成 Agent | 生成 API 文档和使用说明 |

多线程并发执行，模拟企业级高负载使用场景。

### 自动化压测 & 数据统计模块 (`src/benchmark/`)

自动记录：

- 每轮 Token 消耗
- 推理速度、上下文命中率
- 输出准确率、稳定性、容错率
- 峰值并发承载能力

## 基准测试

### 测试维度

| 维度 | 指标 | 目标 |
|------|------|------|
| 长上下文 | 10w+ Token 完整性 | 准确率 > 95% |
| 代码分析 | 百文件级仓库分析 | 覆盖率 > 90% |
| 多智能体 | 4 Agent 并发协作 | 成功率 > 98% |
| 高并发 | 100 QPS 持续压测 | P99 < 5s |
| Token 效率 | 输入/输出 Token 比 | 缓存命中率 > 30% |

### Token 消耗量化

本项目为持续高负载全自动测试工程：

- 日均有效推理 Token 消耗：**180万–220万**
- 30天基础消耗：**5.4亿–6.6亿 Token**
- 叠加多轮复测、多模型对照、高并发峰值压力测试：**总计可达 16 亿 Token 级别**

完全匹配小米激励计划最高档位开发者重度使用标准。

## 项目结构

```
MiMo-LongContext-Agent-Benchmark/
├── README.md
├── LICENSE
├── requirements.txt
├── config/
│   └── config.yaml
├── src/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── api_client.py
│   │   ├── scheduler.py
│   │   └── token_tracker.py
│   ├── modules/
│   │   ├── __init__.py
│   │   ├── long_context.py
│   │   ├── codebase_analyzer.py
│   │   └── multi_agent.py
│   ├── benchmark/
│   │   ├── __init__.py
│   │   ├── runner.py
│   │   ├── metrics.py
│   │   └── reporter.py
│   └── utils/
│       ├── __init__.py
│       └── logger.py
├── tests/
│   ├── __init__.py
│   └── test_core.py
├── scripts/
│   ├── run_benchmark.py
│   └── generate_report.py
├── data/
│   └── samples/
└── docs/
    └── architecture.md
```

## 项目周期规划

| 周次 | 阶段 | 内容 |
|------|------|------|
| 第1周 | 框架搭建 | 调度系统、多Agent架构、日志统计、API对接 |
| 第2周 | 长文本专项压测 | 海量长文档批量推理、上下文极限测试 |
| 第3周 | 大型代码库专项压测 | 多开源项目工程重构、代码能力对标 |
| 第4周 | 高并发稳定性测试 | 数据汇总、公开报告输出 |

## 开源产出

1. 开源完整可运行的 MiMo 基准测试源码库
2. 行业首份《MiMo-V2.5-Pro 工业级全场景性能白皮书》
3. 多篇开源教学文档：长上下文开发、Agent工作流搭建
4. GitHub、掘金、CSDN、知乎全平台传播
5. 为国内开发者提供可直接落地的 MiMo 工程化模板

## 技术栈

- **语言**: Python 3.10+
- **异步框架**: asyncio + aiohttp
- **配置管理**: PyYAML
- **数据处理**: pandas, numpy
- **可视化**: matplotlib
- **日志**: structlog
- **测试**: pytest, pytest-asyncio, pytest-cov

## 开源协议

本项目采用 [Apache License 2.0](LICENSE) 开源协议。

## 声明

本项目为纯开源技术研究、大模型性能压测、AI工程落地项目。所有申请的 Token 额度仅用于本项目自动化测试与研发，不转售、不转租、不违规滥用，全部用于国产大模型生态建设。
