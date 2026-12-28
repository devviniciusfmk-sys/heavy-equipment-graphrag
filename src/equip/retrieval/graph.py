"""Build a path step from one edge, including its model and serial range."""

from equip.schemas import PathStep


def serial_bounds(serials: str) -> tuple[int, int | None]:
    """Read a Postgres int4range. Lower bound becomes inclusive. Upper stays exclusive."""
    text = serials.strip()
    if len(text) < 3 or text[0] not in "[(" or text[-1] not in "])" or "," not in text:
        raise ValueError(f"not an int4range: {serials}")
    lower_text, upper_text = text[1:-1].split(",", 1)
    if lower_text == "":
        raise ValueError(f"serial range needs a start: {serials}")
    lower = int(lower_text)
    serial_from = lower if text[0] == "[" else lower + 1
    if upper_text == "":
        return serial_from, None
    upper = int(upper_text)
    serial_to = upper if text[-1] == ")" else upper + 1
    if serial_to <= serial_from:
        raise ValueError(f"empty or reversed serial range: {serials}")
    return serial_from, serial_to


def path_step_from_edge(
    *,
    edge_id: int,
    src: str,
    rel: str,
    dst: str,
    section_id: str,
    model: str,
    serials: str,
) -> PathStep:
    if not section_id.strip():
        raise ValueError("edge needs a section_id")
    serial_from, serial_to = serial_bounds(serials)
    return PathStep(
        edge_id=edge_id,
        src=src,
        rel=rel,
        dst=dst,
        section_id=section_id,
        model=model,
        serial_from=serial_from,
        serial_to=serial_to,
    )


def walk(seeds: list[str], edges: list[PathStep], budget: int) -> tuple[list[list[PathStep]], bool]:
    """Breadth-first traversal, counting seed rows in the same budget as expand_graph."""
    from collections import defaultdict, deque

    neighbors: dict[str, list[PathStep]] = defaultdict(list)
    for edge in edges:
        neighbors[edge.src].append(edge)
    queue: deque[tuple[str, list[PathStep], set[str]]] = deque()
    for seed in seeds:
        queue.append((seed, [], {seed}))
        if len(queue) > budget:
            break
    paths = []
    seen = 0
    while queue and seen < budget:
        node, path, trail = queue.popleft()
        seen += 1
        if path:
            paths.append(path)
        if len(path) < 6:
            for edge in neighbors[node]:
                if seen + len(queue) > budget:
                    break
                if edge.dst not in trail:
                    queue.append((edge.dst, [*path, edge], trail | {edge.dst}))
    return paths, bool(queue)
