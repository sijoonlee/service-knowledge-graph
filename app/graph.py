import networkx as nx
from collections import deque
from app.models import ServiceSpec


def build_graph(specs: list[ServiceSpec]) -> nx.DiGraph:
    g = nx.DiGraph()

    for spec in specs:
        svc_id = f"svc:{spec.name}"
        g.add_node(svc_id, type="service", name=spec.name, team=spec.team, language=spec.language, description=spec.description)

        for route in spec.inbound.http_routes:
            route_id = f"route:{spec.name}:{route.method}:{route.path}"
            g.add_node(route_id, type="http_route", method=route.method, path=route.path, auth=route.auth, description=route.description)
            g.add_edge(svc_id, route_id, edge_type="has_route")

        for listener in spec.inbound.kafka_listeners:
            topic_id = f"topic:{listener.topic}"
            g.add_node(topic_id, type="kafka_topic", name=listener.topic)
            g.add_edge(svc_id, topic_id, edge_type="listens", group=listener.group)
            g.add_edge(topic_id, svc_id, edge_type="consumed_by", group=listener.group)

        for job in spec.inbound.cron_jobs:
            job_id = f"job:{spec.name}:{job.name}"
            g.add_node(job_id, type="cron_job", name=job.name, schedule=job.schedule, description=job.description)
            g.add_edge(svc_id, job_id, edge_type="has_job")

        for publish in spec.outbound.kafka_publishes:
            topic_id = f"topic:{publish.topic}"
            g.add_node(topic_id, type="kafka_topic", name=publish.topic)
            consumers_str = ", ".join(publish.consumers) if publish.consumers else ""
            g.add_edge(svc_id, topic_id, edge_type="publishes", schema=publish.schema_file, consumers=consumers_str)

        for call in spec.outbound.rest_calls:
            target_id = f"svc:{call.target}"
            paths_str = ", ".join(call.paths)
            g.add_edge(svc_id, target_id, edge_type="calls", paths=paths_str, criticality=call.criticality, contract=call.contract)

    return g


def get_service_dependencies(g: nx.DiGraph, service_name: str) -> dict:
    svc_id = f"svc:{service_name}"
    if not g.has_node(svc_id):
        raise ValueError(f"Service '{service_name}' not found")

    calls = []
    listens_to = []
    publishes = []

    for src, dst, data in g.out_edges(svc_id, data=True):
        edge_type = data.get("edge_type")
        if edge_type == "calls":
            dst_name = dst.split(":", 1)[1]
            calls.append(dst_name)
        elif edge_type == "listens":
            topic_name = dst.split(":", 1)[1]
            listens_to.append(topic_name)
        elif edge_type == "publishes":
            topic_name = dst.split(":", 1)[1]
            publishes.append(topic_name)

    return {"calls": calls, "listens_to": listens_to, "publishes": publishes}


def get_topic_consumers(g: nx.DiGraph, topic_name: str) -> list[str]:
    topic_id = f"topic:{topic_name}"
    if not g.has_node(topic_id):
        raise ValueError(f"Topic '{topic_name}' not found")

    consumers = []
    for src, dst, data in g.out_edges(topic_id, data=True):
        if data.get("edge_type") == "consumed_by":
            svc_name = dst.split(":", 1)[1]
            consumers.append(svc_name)

    return consumers


def get_topic_producers(g: nx.DiGraph, topic_name: str) -> list[str]:
    topic_id = f"topic:{topic_name}"
    if not g.has_node(topic_id):
        raise ValueError(f"Topic '{topic_name}' not found")

    producers = []
    for src, dst, data in g.in_edges(topic_id, data=True):
        if data.get("edge_type") == "publishes":
            svc_name = src.split(":", 1)[1]
            producers.append(svc_name)

    return producers


def get_services_by_team(g: nx.DiGraph, team: str) -> list[str]:
    services = []
    for node, data in g.nodes(data=True):
        if data.get("type") == "service" and data.get("team") == team:
            services.append(data.get("name"))
    return sorted(services)


def find_path(g: nx.DiGraph, from_service: str, to_service: str) -> list[str]:
    from_id = f"svc:{from_service}"
    to_id = f"svc:{to_service}"

    if not g.has_node(from_id):
        raise ValueError(f"Service '{from_service}' not found")
    if not g.has_node(to_id):
        raise ValueError(f"Service '{to_service}' not found")

    try:
        path = nx.shortest_path(g, from_id, to_id)
        return [node.split(":", 1)[1] for node in path if node.startswith("svc:")]
    except nx.NetworkXNoPath:
        return []


def get_downstream_impact(g: nx.DiGraph, service_name: str, depth: int = 2) -> list[str]:
    svc_id = f"svc:{service_name}"
    if not g.has_node(svc_id):
        raise ValueError(f"Service '{service_name}' not found")

    impacted = set()
    queue = deque([(svc_id, 0)])
    visited = {svc_id}

    while queue:
        current, level = queue.popleft()
        if level >= depth:
            continue

        for src, dst, data in g.out_edges(current, data=True):
            edge_type = data.get("edge_type")
            if edge_type in ("calls", "publishes"):
                if dst.startswith("svc:"):
                    svc_name = dst.split(":", 1)[1]
                    impacted.add(svc_name)
                    if dst not in visited:
                        visited.add(dst)
                        queue.append((dst, level + 1))
                elif dst.startswith("topic:"):
                    topic_id = dst
                    for t_src, t_dst, t_data in g.out_edges(topic_id, data=True):
                        if t_data.get("edge_type") == "consumed_by" and t_dst not in visited:
                            visited.add(t_dst)
                            queue.append((t_dst, level + 1))

    return sorted(impacted)


def build_mermaid_cycle(cycle: list[str]) -> str:
    mermaid_lines = ["graph LR"]

    for service in cycle:
        mermaid_lines.append(f"    {service}[\"{service}\"]")

    for i, service in enumerate(cycle):
        next_service = cycle[(i + 1) % len(cycle)]
        mermaid_lines.append(f"    {service} -->|calls| {next_service}")

    return "\n".join(mermaid_lines)


def find_cycles_around_service(g: nx.DiGraph, service_name: str, depth: int = 2) -> list[list[str]]:
    svc_id = f"svc:{service_name}"
    if not g.has_node(svc_id):
        raise ValueError(f"Service '{service_name}' not found")

    service_only_graph = nx.DiGraph()
    queue = deque([(svc_id, 0)])
    visited = {svc_id}

    while queue:
        current, level = queue.popleft()
        if level >= depth:
            continue

        service_only_graph.add_node(current)

        for src, dst, data in g.out_edges(current, data=True):
            edge_type = data.get("edge_type")

            if edge_type == "calls":
                if dst.startswith("svc:"):
                    service_only_graph.add_edge(src, dst)
                    if dst not in visited:
                        visited.add(dst)
                        queue.append((dst, level + 1))

            elif edge_type == "publishes":
                if dst.startswith("topic:"):
                    topic_id = dst
                    for t_src, t_dst, t_data in g.out_edges(topic_id, data=True):
                        if t_data.get("edge_type") == "consumed_by" and t_dst.startswith("svc:"):
                            if t_dst not in visited:
                                visited.add(t_dst)
                                queue.append((t_dst, level + 1))
                            service_only_graph.add_edge(src, t_dst)

    if not service_only_graph.nodes():
        return []

    try:
        cycles = list(nx.simple_cycles(service_only_graph))
        cycles_with_service = [cycle for cycle in cycles if svc_id in cycle]

        result = []
        for cycle in cycles_with_service:
            cycle_names = [node.split(":", 1)[1] for node in cycle]
            result.append(cycle_names)

        return sorted(result, key=lambda x: (len(x), x))
    except nx.NetworkXNoCycle:
        return []


def build_mermaid_graph(g: nx.DiGraph, service_name: str, depth: int = 2) -> str:
    svc_id = f"svc:{service_name}"
    if not g.has_node(svc_id):
        raise ValueError(f"Service '{service_name}' not found")

    nodes = set()
    edges = []
    queue = deque([(svc_id, 0)])
    visited = {svc_id}

    nodes.add(svc_id)

    while queue:
        current, level = queue.popleft()
        if level >= depth:
            continue

        for src, dst, data in g.out_edges(current, data=True):
            edge_type = data.get("edge_type")

            if edge_type == "calls":
                if dst.startswith("svc:"):
                    nodes.add(dst)
                    dst_name = dst.split(":", 1)[1]
                    src_name = src.split(":", 1)[1]
                    edges.append((src_name, dst_name, "calls"))
                    if dst not in visited:
                        visited.add(dst)
                        queue.append((dst, level + 1))

            elif edge_type == "publishes":
                if dst.startswith("topic:"):
                    topic_name = dst.split(":", 1)[1]
                    src_name = src.split(":", 1)[1]
                    edges.append((src_name, topic_name, "publishes"))

                    for t_src, t_dst, t_data in g.out_edges(dst, data=True):
                        if t_data.get("edge_type") == "consumed_by" and t_dst.startswith("svc:"):
                            nodes.add(t_dst)
                            dst_name = t_dst.split(":", 1)[1]
                            edges.append((topic_name, dst_name, "consumes"))
                            if t_dst not in visited:
                                visited.add(t_dst)
                                queue.append((t_dst, level + 1))

    mermaid_lines = ["graph TD"]

    node_map = {}
    for i, node_id in enumerate(sorted(nodes)):
        node_name = node_id.split(":", 1)[1]
        clean_id = f"svc{i}"
        node_map[node_name] = clean_id
        mermaid_lines.append(f"    {clean_id}[\"{node_name}\"]")

    for topic in {e[1] for e in edges if e[2] in ("publishes", "consumes")}:
        if "." in topic and topic not in {n.split(":", 1)[1] for n in nodes}:
            clean_id = f"topic_{len(node_map)}"
            node_map[topic] = clean_id
            mermaid_lines.append(f"    {clean_id}[\"📨 {topic}\"]")

    for src, dst, edge_type in sorted(edges):
        src_id = node_map.get(src)
        dst_id = node_map.get(dst)
        if src_id and dst_id:
            if edge_type == "calls":
                mermaid_lines.append(f"    {src_id} -->|REST| {dst_id}")
            elif edge_type == "publishes":
                mermaid_lines.append(f"    {src_id} -->|publishes| {dst_id}")
            elif edge_type == "consumes":
                mermaid_lines.append(f"    {dst_id} -->|consumes| {src_id}")

    return "\n".join(mermaid_lines)


NODE_COLORS = {
    "service": "#4C9BE8",
    "kafka_topic": "#F4A942",
    "http_route": "#6BCB77",
    "cron_job": "#C77DFF",
}


def build_pyvis_graph(g: nx.DiGraph, service_name: str = None, depth: int = None):
    from pyvis.network import Network

    net = Network(directed=True, height="800px", width="100%", bgcolor="#1a1a2e", font_color="white")
    net.barnes_hut(spring_length=150, spring_strength=0.05, damping=0.09)

    if service_name and depth is not None:
        svc_id = f"svc:{service_name}"
        if not g.has_node(svc_id):
            raise ValueError(f"Service '{service_name}' not found")
        queue = deque([(svc_id, 0)])
        visited = {svc_id}
        while queue:
            current, level = queue.popleft()
            if level >= depth:
                continue
            for _, dst in g.out_edges(current):
                if dst not in visited:
                    visited.add(dst)
                    queue.append((dst, level + 1))
        subgraph = g.subgraph(visited)
    else:
        subgraph = g

    for node_id, data in subgraph.nodes(data=True):
        node_type = data.get("type", "service")
        color = NODE_COLORS.get(node_type, "#888888")
        label = data.get("name") or node_id.split(":", 1)[1]
        size = 25 if node_type == "service" else 15
        shape = "dot" if node_type == "service" else "diamond" if node_type == "kafka_topic" else "square"
        title = f"<b>{label}</b><br>Type: {node_type}"
        if node_type == "service":
            title += f"<br>Team: {data.get('team', '')}<br>{data.get('description', '')}"
        elif node_type == "http_route":
            title += f"<br>{data.get('method', '')} {data.get('path', '')}"
        net.add_node(node_id, label=label, color=color, size=size, shape=shape, title=title)

    edge_colors = {
        "calls": "#FF6B6B",
        "publishes": "#F4A942",
        "consumed_by": "#F4A942",
        "has_route": "#6BCB77",
        "has_job": "#C77DFF",
        "listens": "#AAB7B8",
    }
    for src, dst, data in subgraph.edges(data=True):
        edge_type = data.get("edge_type", "")
        color = edge_colors.get(edge_type, "#888888")
        net.add_edge(src, dst, label=edge_type, color=color, arrows="to")

    return net
