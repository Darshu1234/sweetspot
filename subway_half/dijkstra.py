"""Dijkstra's shortest path"""
import heapq
from itertools import count


def shortest_path(graph, starts, goals):
    """Return (cost, [(from node, edge), ...]) for the cheapest path from any
    start to any goal, or None if there is no path."""
    goals = set(goals)
    best = {node: 0 for node in starts}
    came_from = {}  # node -> (previous node, edge used)
    done = set()
    tie = count()  # breaks ties so the heap never compares nodes
    heap = [(0, next(tie), node) for node in best]
    heapq.heapify(heap)

    while heap:
        cost, _, node = heapq.heappop(heap)
        if node in done:
            continue  # an old, more expensive entry
        done.add(node)

        if node in goals:
            path = []
            while node in came_from:
                node, edge = came_from[node]
                path.append((node, edge))
            return cost, path[::-1]

        for edge in graph.get(node, ()):
            new_cost = cost + edge.cost
            if new_cost < best.get(edge.to, float("inf")):
                best[edge.to] = new_cost
                came_from[edge.to] = (node, edge)
                heapq.heappush(heap, (new_cost, next(tie), edge.to))
    return None
