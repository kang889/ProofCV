import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from proofcv.evidence.tools import EvidenceTools
from proofcv.storage import Storage


def main():
    args = sys.argv[1:]
    mode = "grade" if args and args[0] == "--grade" else "investigate"
    db_path, run_id = args[1:] if mode == "grade" else args
    evidence = EvidenceTools(Storage(Path(db_path)), run_id)
    server = FastMCP("ProofCV evidence")
    if mode == "grade":
        # R9: the grade model only ever sees read-only, resume-scoped tools — no repo, search,
        # measurement or arbitrary source access.
        tools = (evidence.get_resume_evidence, evidence.read_resume_spans)
    else:
        tools = (evidence.list_sources, evidence.search_evidence, evidence.read_span,
                 evidence.inspect_repo_file, evidence.get_contribution_evidence,
                 evidence.get_measurement_evidence)
    for tool in tools:
        server.add_tool(tool)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
