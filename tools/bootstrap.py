"""Print handoff information in any Git checkout of PRE-MIX TOOLS."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
required = ("AGENTS.md", "CONSTITUTION.md", "PRODUCT_VISION.md", "ROADMAP.md",
            "PROJECT_STATE.yaml", "docs/runbooks/RECOVERY.md",
            "orchestration/policies/RESOURCE_MANAGEMENT.md")

for relative_path in required:
    if not (root / relative_path).is_file():
        raise SystemExit(f"Missing project file: {relative_path}")

subprocess.run(["git", "status", "--short", "--branch"], cwd=root, check=True)
subprocess.run(["git", "remote", "-v"], cwd=root, check=True)
print("Política de recuperación y presupuesto: orchestration/policies/RESOURCE_MANAGEMENT.md")
print((root / "PROJECT_STATE.yaml").read_text(encoding="utf-8"))
