import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from proofcv.evidence.tools import EvidenceTools
from proofcv.storage import Storage


def main():
    args = sys.argv[1:]
    mode = "investigate"
    if args and args[0] == "--grade":
        mode = "grade"
    elif args and args[0] == "--improve":
        mode = "improve"
    elif args and args[0] == "--research":
        mode = "research"
    db_path, run_id = args[1:] if mode in {"grade", "improve", "research"} else args
    server = FastMCP("ProofCV evidence")
    if mode == "research":
        # D3: a mutually-exclusive research purpose. No candidate resume/source/repo/contribution
        # tools — only scoped public-resource discovery over a vetted term allowlist.
        from proofcv.evidence.tools import ResearchTools
        research = ResearchTools(Storage(Path(db_path)), run_id)
        tools = (research.search_project_repositories, research.search_learning_resources,
                 research.read_public_resource)
    else:
        evidence = EvidenceTools(Storage(Path(db_path)), run_id)
        if mode == "grade":
            # R9: the grade model only ever sees read-only, resume-scoped tools — no repo, search,
            # measurement or arbitrary source access.
            tools = (evidence.get_resume_evidence, evidence.read_resume_spans)
        elif mode == "improve":
            # R11 P3: improvement offers scoped read-only investigation tools over the pinned evidence
            # selection only. No resume bulk-read and no legacy unrestricted discovery.
            tools = (evidence.list_sources, evidence.search_evidence, evidence.read_span,
                     evidence.inspect_repo_file, evidence.get_contribution_evidence,
                     evidence.get_measurement_evidence)
        else:
            tools = (evidence.list_sources, evidence.search_evidence, evidence.read_span,
                     evidence.inspect_repo_file, evidence.get_contribution_evidence,
                     evidence.get_measurement_evidence)
    for tool in tools:
        server.add_tool(tool)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
