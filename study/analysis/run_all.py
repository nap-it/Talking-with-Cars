"""Reproduce all study outputs from the bundled anonymized CSV inputs."""
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    log_dir = ROOT / "generated/run_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    environment["MPLBACKEND"] = "Agg"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    steps = ["generate_study_results.py", "audit_corrected_study.py",
             "generate_manuscript_figures_5_6.py", "reanalyse.py",
             "analyze_behavioral_metrics.py", "behavioral_sensitivity.py",
             "timing_sensitivity.py", "generate_behavioral_manuscript_panels.py",
             "summarize_demographics.py", "make_output_catalog.py", "verify.py"]
    for name in steps:
        print(f"Running {name}", flush=True)
        with (log_dir / (Path(name).stem + ".log")).open("w", encoding="utf-8") as stream:
            subprocess.run([sys.executable, str(ROOT / "analysis" / name)], cwd=ROOT,
                           env=environment, stdout=stream, stderr=subprocess.STDOUT, check=True)
    (ROOT / "generated/environment.json").write_text(json.dumps({
        "python": platform.python_version(),
        "packages": {name: version(name) for name in ["numpy", "pandas", "scipy", "statsmodels", "matplotlib", "pillow"]}
    }, indent=2) + "\n", encoding="utf-8")
    print("All analyses and numerical verification completed.")


if __name__ == "__main__":
    main()
