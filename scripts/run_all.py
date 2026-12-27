"""Runs the whole analysis. Steps that do not depend on each other run side by side.

Usage: python scripts/run_all.py
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
# stages run one after another; inside a stage each chain runs in parallel, and a chain's steps run in order
STAGES = [
    [["00_fix_category_typo"]],
    [["01_candidate_sites", "01b_ground_check", "02_mclp_siting", "02b_ground_check_sheet"], ["03_robustness_shap"], ["04_temporal_2sfca"]],
    [["05_verify baseline"], ["05_verify siting"], ["05_verify robust"], ["05_verify temporal"]],
    [["05_verify merge"]],
    [["06_report"], ["07_figures"]],
]
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS", "4")}


def run_chain(chain):
    for step in chain:
        name, *args = step.split()
        t = time.time()
        p = subprocess.run([sys.executable, os.path.join(HERE, name + ".py"), *args], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        if p.returncode:
            raise RuntimeError(f"{step} failed:\n{p.stdout}")
        print(f"{time.time() - t:5.0f} s  {step}" + (f"  ({p.stdout.strip().splitlines()[-1]})" if name.startswith("05") else ""), flush=True)


if __name__ == "__main__":
    t0 = time.time()
    for stage in STAGES:
        with ThreadPoolExecutor(len(stage)) as ex:
            list(ex.map(run_chain, stage))
    print(f"finished in {time.time() - t0:.0f} s")
