# Flowman Developer Utilities

A lightweight, zero-dependency suite of developer tools designed for [Flowman](https://github.com/dimajix/flowman)—the declarative Spark ETL framework. These utilities help teams validate, visualize, and audit complex data engineering pipelines.

## Tools Included

### 1. Flowman DAG Visualizer (`flowman_dag.py`)
Parses nested Flowman YAML configs and generates interactive, responsive HTML flowcharts using Mermaid.js.
- **Node-Type Shapes**: Distinguishes between Relations (cylinders), Mappings (rounded cards), and Targets (hexagons).
- **CSS Micro-Animations**: Smooth glows, hovering transforms, and dataflow trace paths.

### 2. Flowman Pipeline Auditor (`flowman_auditor.py`)
Performs a static quality and design analysis of data pipelines to catch errors before launching Spark cluster tests.
- **Anomalies Audited**:
  - `DISCONNECTED_SOURCE` (Critical): Ingest mappings reading from undefined data relations.
  - `CIRCULAR_DEPENDENCY` (Critical): Cyclic mapping inputs that cause infinite recursion loops.
  - `DANGLING_MAPPING` (Warning): Wasted compute transforms not linked to any output sink or target.
- **Output Metric**: Generates a **Pipeline Health Score (0 - 100)**.

### 3. Unit Test Suite (`test_flowman.py`)
Verifies the custom fallback YAML parser and the pipeline audit validation rules.

---

## Quick Start

### Requirements
- Python 3.x

### Generate a DAG Visualization
Run the script passing your config or directory path:
```bash
python3 flowman_dag.py example_flowman.yml output_dag.html
```

### Audit a Pipeline Config
Verify structural health and display quality anomalies:
```bash
python3 flowman_auditor.py example_flowman.yml
```

### Run the Unit Tests
Execute the native unit tests suite:
```bash
python3 test_flowman.py
```

---

## AI-Assisted Engineering (Orchestration & Scaffolding)
In alignment with modern engineering paradigms, these utilities were planned and developed utilizing **Claude** as an AI pairing assistant to scaffold unit parser rules, DFS cycle detection recursion, and CSS layout configurations. The overall architecture, DSL modeling, and validation logic were steered and verified by the author.
