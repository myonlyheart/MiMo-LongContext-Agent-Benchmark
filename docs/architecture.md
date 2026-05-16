# MiMo-LongContext-Agent-Benchmark Architecture

## System Overview

```
CLI (run_benchmark.py)
       |
BenchmarkRunner (orchestrator)
       |
  +----+----+----+
  |    |    |    |
Long  Code Multi Concurrency
Context Base Agent Stress
  |    |    |    |
  +----+----+----+
       |
   MiMoClient (OpenAI-compatible HTTP)
       |
   MiMo API (Xiaomi)
```

## Components

### Core
- **MiMoClient** - Async HTTP client with retry and rate limiting
- **TaskScheduler** - Priority queue with concurrency control
- **TokenTracker** - 16B budget monitoring with alerts

### Test Modules
- **LongContextTester** - 50k-200k char documents, 4 test types
- **CodebaseAnalyzer** - Repository scanning, AI-powered analysis
- **MultiAgentOrchestrator** - 4 specialized agents in pipeline

### Benchmark
- **BenchmarkRunner** - Suite orchestrator
- **MetricsCollector** - Latency percentiles, throughput tracking
- **BenchmarkReporter** - JSON + Markdown output

## Data Flow

1. User invokes CLI with suite selection
2. Runner initializes MiMoClient from config
3. Selected suites execute sequentially
4. Metrics collected per-request
5. Token usage tracked cumulatively
6. Reports generated in JSON and Markdown
