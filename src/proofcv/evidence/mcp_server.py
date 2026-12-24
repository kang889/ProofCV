import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from proofcv.evidence.tools import EvidenceTools
from proofcv.storage import Storage


def main():
    db_path, run_id = sys.argv[1:]
    evidence = EvidenceTools(Storage(Path(db_path)), run_id)
    server = FastMCP("ProofCV evidence")
    for tool in (evidence.list_sources, evidence.search_evidence, evidence.read_span,
                 evidence.inspect_repo_file, evidence.get_contribution_evidence,
                 evidence.get_measurement_evidence):
        server.add_tool(tool)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
