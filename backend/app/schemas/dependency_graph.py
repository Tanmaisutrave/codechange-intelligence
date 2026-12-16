"""Pydantic response schemas for repository file-to-file dependency graphs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

NodeKind = Literal["internal_file", "external_package", "unresolved_target"]
GraphStatus = Literal["ready", "empty", "unavailable", "failed"]
EdgeResolutionStatus = Literal["internal", "external", "unresolved"]


class DependencyGraphNode(BaseModel):
    """Canonical node representing a repository source file, external package, or unresolved target."""

    id: str
    node_kind: NodeKind
    file_path: str
    file_name: str
    language: str
    file_type: str
    dependency_count: int = Field(ge=0)
    incoming_count: int = Field(ge=0)
    outgoing_count: int = Field(ge=0)


class DependencyGraphEdge(BaseModel):
    """Directed dependency edge connecting a source file node to a target node."""

    id: str
    source: str
    target: str
    dependency_type: str
    resolution_status: EdgeResolutionStatus
    raw_specifier: str


class RepositoryDependencyGraphResponse(BaseModel):
    """Repository-scoped dependency graph response with metadata and bounded subsets."""

    repository_id: str
    head_sha: str | None = None
    generated_at_utc: str | None = None
    graph_status: GraphStatus
    message: str | None = None
    files_scanned: int = 0
    files_parsed: int = 0
    files_failed: int = 0
    internal_nodes_count: int = 0
    external_nodes_count: int = 0
    unresolved_nodes_count: int = 0
    total_nodes_count: int = 0
    total_edges_count: int = 0
    internal_edges_count: int = 0
    external_edges_count: int = 0
    unresolved_edges_count: int = 0
    truncated: bool = False
    language_counts: dict[str, int] = Field(default_factory=dict)
    circular_dependencies: list[list[str]] = Field(default_factory=list)
    nodes: list[DependencyGraphNode] = Field(default_factory=list)
    edges: list[DependencyGraphEdge] = Field(default_factory=list)
