#!/usr/bin/env python3
import os
import sys

# Try to use PyYAML, fallback to custom lightweight parser if not installed
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

def parse_yaml_fallback(content):
    """
    A robust, zero-dependency YAML fallback parser designed to extract
    relations, mappings, and targets and their attributes from Flowman configs.
    """
    relations = {}
    mappings = {}
    targets = {}
    
    current_section = None
    current_key = None
    current_dict = {}
    last_attr_key = None
    
    lines = content.split('\n')
    for line in lines:
        # Strip comments
        clean_line = line.split('#')[0]
        if not clean_line.strip():
            continue
            
        indent = len(clean_line) - len(clean_line.lstrip())
        stripped = clean_line.strip()
        
        # Section headers (Relations, Mappings, Targets)
        if indent == 0:
            # Save previous entity
            if current_key and current_dict:
                if current_section == 'relations': relations[current_key] = current_dict
                elif current_section == 'mappings': mappings[current_key] = current_dict
                elif current_section == 'targets': targets[current_key] = current_dict
            
            if stripped.startswith('relations:'):
                current_section = 'relations'
            elif stripped.startswith('mappings:'):
                current_section = 'mappings'
            elif stripped.startswith('targets:'):
                current_section = 'targets'
            else:
                current_section = None
            current_key = None
            current_dict = {}
            last_attr_key = None
            
        # Top-level keys within sections
        elif indent == 2 and current_section:
            # Save previous entity
            if current_key and current_dict:
                if current_section == 'relations': relations[current_key] = current_dict
                elif current_section == 'mappings': mappings[current_key] = current_dict
                elif current_section == 'targets': targets[current_key] = current_dict
                
            if stripped.endswith(':'):
                current_key = stripped[:-1].strip()
                current_dict = {}
                last_attr_key = None
            else:
                current_key = None
                current_dict = {}
                last_attr_key = None
                
        # Attributes of entities
        elif indent == 4 and current_key:
            if ':' in stripped:
                k, v = stripped.split(':', 1)
                k = k.strip()
                v = v.strip()
                
                # Parse inline lists
                if v.startswith('[') and v.endswith(']'):
                    v = [item.strip().strip('"').strip("'") for item in v[1:-1].split(',') if item.strip()]
                else:
                    v = v.strip('"').strip("'")
                
                current_dict[k] = v
                last_attr_key = k
                
        # Bullet list parsing (e.g. for inputs list under 'inputs' attribute)
        elif indent >= 6 and current_key and stripped.startswith('-'):
            val = stripped[1:].strip().strip('"').strip("'")
            if last_attr_key == 'inputs':
                if 'inputs' not in current_dict:
                    current_dict['inputs'] = []
                if isinstance(current_dict['inputs'], list):
                    current_dict['inputs'].append(val)
                
    # Save the final entity
    if current_key and current_dict:
        if current_section == 'relations': relations[current_key] = current_dict
        elif current_section == 'mappings': mappings[current_key] = current_dict
        elif current_section == 'targets': targets[current_key] = current_dict

    return relations, mappings, targets

def parse_flowman_file(filepath):
    """
    Parses a single Flowman YAML configuration file.
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"Error reading file {filepath}: {e}", file=sys.stderr)
        return {}, {}, {}

    if HAS_YAML:
        try:
            config = yaml.safe_load(content) or {}
            relations = config.get('relations', {}) or {}
            mappings = config.get('mappings', {}) or {}
            targets = config.get('targets', {}) or {}
            return relations, mappings, targets
        except Exception as e:
            print(f"PyYAML failed parsing {filepath}, falling back to custom parser. Error: {e}", file=sys.stderr)

    return parse_yaml_fallback(content)

def scan_directory(dirpath):
    """
    Recursively scans directory for YAML files and merges Flowman configs.
    """
    all_relations = {}
    all_mappings = {}
    all_targets = {}

    for root, _, files in os.walk(dirpath):
        for file in files:
            if file.endswith(('.yml', '.yaml')):
                fullpath = os.path.join(root, file)
                rel, mapp, tar = parse_flowman_file(fullpath)
                all_relations.update(rel)
                all_mappings.update(mapp)
                all_targets.update(tar)

    return all_relations, all_mappings, all_targets

def build_mermaid_graph(relations, mappings, targets):
    """
    Generates Mermaid state-diagram code representing Flowman pipeline relationships.
    """
    lines = ["flowchart TD"]
    
    # 1. Define nodes with shapes and styling
    # Relations: Cylinders
    if relations:
        lines.append("    subgraph Relations [Physical Data Relations]")
        for name in relations:
            lines.append(f'        rel_{name.replace("-", "_")}["[({name})]"]')
        lines.append("    end")

    # Mappings: Rounded Boxes
    if mappings:
        lines.append("    subgraph Mappings [Logical Transformations]")
        for name in mappings:
            lines.append(f'        map_{name.replace("-", "_")}("({name})")')
        lines.append("    end")

    # Targets: Hexagons
    if targets:
        lines.append("    subgraph Targets [Output Targets]")
        for name in targets:
            lines.append(f'        tar_{name.replace("-", "_")}("{{{{{name}}}}}")')
        lines.append("    end")

    lines.append("")

    # 2. Define edges (dependencies)
    # Mappings links
    for map_name, map_body in mappings.items():
        if not isinstance(map_body, dict):
            continue
        safe_map = map_name.replace("-", "_")

        # Resolve relation input mappings
        rel_input = map_body.get('relation')
        if rel_input:
            safe_rel = rel_input.replace("-", "_")
            lines.append(f"    rel_{safe_rel} --> map_{safe_map}")

        # Resolve explicit single input mappings
        single_input = map_body.get('input')
        if single_input and isinstance(single_input, str):
            safe_input = single_input.replace("-", "_")
            lines.append(f"    map_{safe_input} --> map_{safe_map}")

        # Resolve explicit multiple inputs
        multi_inputs = map_body.get('inputs', [])
        if isinstance(multi_inputs, list):
            for inp in multi_inputs:
                if isinstance(inp, str):
                    safe_inp = inp.replace("-", "_")
                    lines.append(f"    map_{safe_inp} --> map_{safe_map}")

    # Targets links
    for tar_name, tar_body in targets.items():
        if not isinstance(tar_body, dict):
            continue
        safe_tar = tar_name.replace("-", "_")

        # Link source mapping to target execution
        map_source = tar_body.get('mapping')
        if map_source:
            safe_source = map_source.replace("-", "_")
            lines.append(f"    map_{safe_source} --> tar_{safe_tar}")

        # Link target execution to output relation sink
        rel_sink = tar_body.get('relation')
        if rel_sink:
            safe_sink = rel_sink.replace("-", "_")
            lines.append(f"    tar_{safe_tar} --> rel_{safe_sink}")

    # 3. Add Custom CSS styling classes
    lines.append("")
    lines.append("    classDef relation fill:#059669,stroke:#10B981,color:#ffffff,stroke-width:2px,rx:10px,ry:10px;")
    lines.append("    classDef mapping fill:#2563EB,stroke:#3B82F6,color:#ffffff,stroke-width:2px,rx:10px,ry:10px;")
    lines.append("    classDef target fill:#D97706,stroke:#F59E0B,color:#ffffff,stroke-width:2px,rx:10px,ry:10px;")
    
    for name in relations:
        lines.append(f'    class rel_{name.replace("-", "_")} relation;')
    for name in mappings:
        lines.append(f'    class map_{name.replace("-", "_")} mapping;')
    for name in targets:
        lines.append(f'    class tar_{name.replace("-", "_")} target;')

    return "\n".join(lines)

def generate_html_page(mermaid_code):
    """
    Wraps Mermaid.js diagram in a premium dark-themed HTML interface.
    """
    html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Flowman DAG Pipeline Visualizer</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
    <style>
        :root {{
            --bg: #030712;
            --card-bg: rgba(17, 24, 39, 0.4);
            --border-glow: rgba(191, 0, 92, 0.3);
            --border: rgba(255, 255, 255, 0.05);
            --text: #F9FAFB;
            --text-muted: #9CA3AF;
            --primary: #BF005C; /* smartclip Brand Pink */
            --accent: #2563EB;
        }}

        body {{
            font-family: 'Outfit', sans-serif;
            background-color: var(--bg);
            background-image: 
                radial-gradient(at 0% 0%, rgba(191, 0, 92, 0.15) 0px, transparent 60%),
                radial-gradient(at 100% 100%, rgba(37, 99, 235, 0.1) 0px, transparent 60%);
            color: var(--text);
            margin: 0;
            padding: 0;
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            overflow-x: hidden;
        }}

        /* Premium Custom Scrollbars */
        ::-webkit-scrollbar {{
            width: 8px;
            height: 8px;
        }}
        ::-webkit-scrollbar-track {{
            background: rgba(0, 0, 0, 0.3);
        }}
        ::-webkit-scrollbar-thumb {{
            background: rgba(191, 0, 92, 0.3);
            border-radius: 4px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: rgba(191, 0, 92, 0.6);
        }}

        header {{
            background: rgba(3, 7, 18, 0.7);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-bottom: 1px solid var(--border);
            padding: 20px 40px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            position: sticky;
            top: 0;
            z-index: 100;
        }}

        .logo-section h1 {{
            font-size: 24px;
            font-weight: 700;
            margin: 0;
            background: linear-gradient(135deg, #BF005C, #3B82F6);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: -0.5px;
        }}

        .logo-section p {{
            font-size: 11px;
            color: var(--text-muted);
            margin: 4px 0 0 0;
            text-transform: uppercase;
            letter-spacing: 2px;
            font-weight: 600;
        }}

        .badge {{
            background: linear-gradient(135deg, rgba(191, 0, 92, 0.25), rgba(37, 99, 235, 0.1));
            border: 1px solid rgba(191, 0, 92, 0.4);
            color: #FF8BB7;
            padding: 6px 16px;
            border-radius: 30px;
            font-size: 13px;
            font-weight: 600;
            box-shadow: 0 4px 12px rgba(191, 0, 92, 0.2);
            transition: transform 0.2s ease;
        }}
        .badge:hover {{
            transform: scale(1.05);
        }}

        main {{
            flex-grow: 1;
            padding: 40px;
            display: flex;
            flex-direction: column;
            align-items: center;
            max-width: 1400px;
            width: 100%;
            margin: 0 auto;
            box-sizing: border-box;
        }}

        .control-panel {{
            width: 100%;
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 20px;
            padding: 24px;
            margin-bottom: 30px;
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.4), inset 0 1px 1px rgba(255, 255, 255, 0.05);
        }}

        .legend {{
            display: flex;
            gap: 24px;
            flex-wrap: wrap;
        }}

        .legend-item {{
            display: flex;
            align-items: center;
            font-size: 14px;
            font-weight: 500;
            background: rgba(255, 255, 255, 0.03);
            padding: 8px 16px;
            border-radius: 12px;
            border: 1px solid var(--border);
        }}

        .legend-color {{
            width: 12px;
            height: 12px;
            border-radius: 50%;
            margin-right: 10px;
            box-shadow: 0 0 8px currentColor;
        }}

        .color-rel {{ color: #10B981; background: #059669; }}
        .color-map {{ color: #3B82F6; background: #2563EB; }}
        .color-tar {{ color: #F59E0B; background: #D97706; }}

        .canvas {{
            width: 100%;
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 24px;
            padding: 50px 30px;
            box-sizing: border-box;
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            box-shadow: 0 30px 60px rgba(0, 0, 0, 0.6), inset 0 1px 1px rgba(255, 255, 255, 0.05);
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 600px;
            position: relative;
            transition: border-color 0.3s ease;
        }}
        
        .canvas:hover {{
            border-color: var(--border-glow);
        }}

        .mermaid {{
            width: 100%;
            display: flex;
            justify-content: center;
        }}

        /* Customizing Mermaid generated shapes */
        .node rect, .node circle, .node polygon, .node path {{
            filter: drop-shadow(0px 8px 16px rgba(0, 0, 0, 0.3)) !important;
            transition: transform 0.2s ease, filter 0.2s ease !important;
        }}

        .node:hover rect, .node:hover circle, .node:hover polygon, .node:hover path {{
            transform: scale(1.03);
            filter: drop-shadow(0px 12px 24px rgba(191, 0, 92, 0.4)) !important;
        }}

        .edgePath .path {{
            stroke: rgba(255, 255, 255, 0.15) !important;
            stroke-width: 2.5px !important;
            transition: stroke 0.3s ease, stroke-width 0.3s ease !important;
        }}

        .edgePath:hover .path {{
            stroke: var(--primary) !important;
            stroke-width: 3.5px !important;
        }}

        footer {{
            padding: 40px;
            text-align: center;
            font-size: 13px;
            color: var(--text-muted);
            border-top: 1px solid var(--border);
            background: rgba(3, 7, 18, 0.6);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            margin-top: auto;
        }}

        footer a {{
            color: var(--primary);
            text-decoration: none;
            font-weight: 600;
            transition: color 0.2s ease;
        }}

        footer a:hover {{
            color: #FF8BB7;
            text-decoration: none;
        }}
        
        .hint-text {{
            color: var(--text-muted);
            font-size: 13px;
            font-weight: 500;
            background: rgba(255, 255, 255, 0.02);
            padding: 8px 16px;
            border-radius: 12px;
        }}
    </style>
    <script>
        mermaid.initialize({{
            startOnLoad: true,
            theme: 'dark',
            flowchart: {{
                useMaxWidth: true,
                htmlLabels: true,
                curve: 'basis'
            }}
        }});
    </script>
</head>
<body>
    <header>
        <div class="logo-section">
            <h1>Flowman DAG Visualizer</h1>
            <p>Interactive Data Lineage Engine</p>
        </div>
        <div class="badge">v1.0.0-Beta</div>
    </header>

    <main>
        <div class="control-panel">
            <div class="legend">
                <div class="legend-item" style="color: #10B981;">
                    <div class="legend-color color-rel"></div>
                    <span>Relations (Sources/Sinks)</span>
                </div>
                <div class="legend-item" style="color: #3B82F6;">
                    <div class="legend-color color-map"></div>
                    <span>Mappings (Transformations)</span>
                </div>
                <div class="legend-item" style="color: #F59E0B;">
                    <div class="legend-color color-tar"></div>
                    <span>Targets (Write Actions)</span>
                </div>
            </div>
            <div class="hint-text">
                💡 Hover nodes & paths to trace data flows
            </div>
        </div>

        <div class="canvas">
            <div class="mermaid">
{mermaid_code}
            </div>
        </div>
    </main>

    <footer>
        <p>Flowman DAG Visualizer | Developed by <a href="https://github.com/ARAVINDPM" target="_blank">Aravind P. Menon</a></p>
    </footer>
</body>
</html>
"""
    return html_template

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 flowman_dag.py <path_to_config_file_or_directory> [output_html_file]", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    output_filepath = sys.argv[2] if len(sys.argv) > 2 else "flowman_dag.html"

    if os.path.isdir(path):
        print(f"Scanning directory: {path}")
        relations, mappings, targets = scan_directory(path)
    elif os.path.isfile(path):
        print(f"Parsing single file: {path}")
        relations, mappings, targets = parse_flowman_file(path)
    else:
        print(f"Error: Path {path} not found.", file=sys.stderr)
        sys.exit(1)

    print(f"Extracted: {len(relations)} relations, {len(mappings)} mappings, {len(targets)} targets.")
    
    mermaid_code = build_mermaid_graph(relations, mappings, targets)
    html_content = generate_html_page(mermaid_code)

    with open(output_filepath, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"Success! Interactive HTML DAG written to {output_filepath}")

if __name__ == "__main__":
    main()
