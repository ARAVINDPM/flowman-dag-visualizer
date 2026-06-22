#!/usr/bin/env python3
import sys
from flowman_dag import parse_flowman_file

def audit_pipeline(relations, mappings, targets):
    """
    Audits a Flowman pipeline for design and validation anomalies:
    1. Disconnected Sources (Mappings referencing undefined relations)
    2. Dangling Mappings (Transformations not leading to any Target/Sink)
    3. Basic Cycle/Loop Detection in data dependency flows
    """
    report = {
        "stats": {
            "total_relations": len(relations),
            "total_mappings": len(mappings),
            "total_targets": len(targets)
        },
        "anomalies": [],
        "score": 100
    }

    # 1. Disconnected Sources Audit
    defined_relations = set(relations.keys())
    for map_name, map_body in mappings.items():
        if not isinstance(map_body, dict):
            continue
        
        # Check relation property if mapping is of kind 'relation'
        rel_ref = map_body.get("relation")
        if rel_ref and rel_ref not in defined_relations:
            report["anomalies"].append({
                "type": "DISCONNECTED_SOURCE",
                "severity": "CRITICAL",
                "message": f"Mapping '{map_name}' reads from relation '{rel_ref}', which is undefined in the relations block."
            })
            report["score"] -= 25

    # 2. Dangling Mappings Audit (dead-end transformations)
    # Trace mapping usage: find which mappings are read by other mappings or targets
    mapping_users = set()
    
    # Check mappings that depend on other mappings
    for map_name, map_body in mappings.items():
        if not isinstance(map_body, dict):
            continue
        
        single_input = map_body.get("input")
        if single_input:
            mapping_users.add(single_input)
            
        multi_inputs = map_body.get("inputs", [])
        if isinstance(multi_inputs, list):
            for inp in multi_inputs:
                mapping_users.add(inp)
                
    # Check targets that depend on mappings
    for tar_name, tar_body in targets.items():
        if not isinstance(tar_body, dict):
            continue
        map_source = tar_body.get("mapping")
        if map_source:
            mapping_users.add(map_source)

    for map_name in mappings:
        if map_name not in mapping_users:
            report["anomalies"].append({
                "type": "DANGLING_MAPPING",
                "severity": "WARNING",
                "message": f"Mapping '{map_name}' is a dead-end transformation. It is not consumed by any other mapping or output target."
            })
            report["score"] -= 10

    # 3. Simple Cycle Detection
    # Build adjacency list
    graph = {}
    for map_name, map_body in mappings.items():
        graph[map_name] = []
        if not isinstance(map_body, dict):
            continue
        
        single_input = map_body.get("input")
        if single_input and single_input in mappings:
            graph[map_name].append(single_input)
            
        multi_inputs = map_body.get("inputs", [])
        if isinstance(multi_inputs, list):
            for inp in multi_inputs:
                if inp in mappings:
                    graph[map_name].append(inp)

    # DFS Cycle Check
    visited = {}
    def has_cycle(node):
        visited[node] = 1 # visiting
        for neighbor in graph.get(node, []):
            if visited.get(neighbor) == 1:
                return True
            if visited.get(neighbor) == 0:
                if has_cycle(neighbor):
                    return True
        visited[node] = 2 # visited
        return False

    for node in graph:
        visited[node] = 0
        
    for node in graph:
        if visited[node] == 0:
            if has_cycle(node):
                report["anomalies"].append({
                    "type": "CIRCULAR_DEPENDENCY",
                    "severity": "CRITICAL",
                    "message": "Circular dependency detected in mapping flows. Infinite recursion loop will crash Spark."
                })
                report["score"] -= 50
                break # Report once for graph simplicity

    # Clamp score to minimum 0
    report["score"] = max(0, report["score"])
    
    return report

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 flowman_auditor.py <path_to_config_file>", file=sys.stderr)
        sys.exit(1)

    filepath = sys.argv[1]
    relations, mappings, targets = parse_flowman_file(filepath)
    
    report = audit_pipeline(relations, mappings, targets)
    
    # Tangible Output Presentation
    print("=" * 60)
    print("FLOWMAN PIPELINE QUALITY AUDIT")
    print("=" * 60)
    print(f"File: {filepath}")
    print(f"Total Relations: {report['stats']['total_relations']}")
    print(f"Total Mappings:  {report['stats']['total_mappings']}")
    print(f"Total Targets:   {report['stats']['total_targets']}")
    print("-" * 60)
    print(f"Pipeline Health Score: {report['score']}/100")
    print("-" * 60)
    
    if not report["anomalies"]:
        print("✅ SUCCESS: No pipeline design anomalies detected.")
    else:
        print(f"❌ FOUND {len(report['anomalies'])} ANOMALIES:")
        for anomaly in report["anomalies"]:
            print(f"  [{anomaly['severity']}] {anomaly['type']}: {anomaly['message']}")
    print("=" * 60)

if __name__ == "__main__":
    main()
