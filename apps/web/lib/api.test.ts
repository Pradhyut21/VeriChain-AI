import { describe, expect, it } from "vitest";
import { filterGraph, type Graph } from "./api";
import { parseCents } from "./utils";

describe("graph filters", () => {
  it("keeps structural nodes and prunes disconnected edges", () => {
    const graph: Graph = {
      nodes: [
        { id: "r", kind: "claim", label: "Order" },
        { id: "a", kind: "source", status: "outdated", label: "Policy" },
        { id: "b", kind: "source", status: "supporting", label: "Quote" },
      ],
      edges: [
        { source: "a", target: "r", label: "outdated" },
        { source: "b", target: "r", label: "supporting" },
      ],
    };
    expect(filterGraph(graph, "outdated").nodes.map((n) => n.id)).toEqual([
      "r",
      "a",
    ]);
    expect(filterGraph(graph, "outdated").edges).toEqual([graph.edges[0]]);
  });
});

describe("purchase amount", () => {
  it("uses integer minor units and rejects ambiguous inputs", () => {
    expect(parseCents("12450.10")).toBe(1245010);
    for (const input of ["0", "-2", "2.001", "1e2", "1,000", "10000000000.01"])
      expect(() => parseCents(input)).toThrow();
  });
});
