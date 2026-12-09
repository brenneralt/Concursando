#!/usr/bin/env python3
"""Test runner for parser_lab test suite."""
import subprocess
import sys
from pathlib import Path


def run_pytest(args: list[str]) -> int:
    """Run pytest with given arguments."""
    cmd = [sys.executable, "-m", "pytest"] + args
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=Path(__file__).parent.parent.parent)
    return result.returncode


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Run parser_lab tests")
    parser.add_argument("--regression", action="store_true", help="Run regression tests on real PDFs")
    parser.add_argument("--synthetic", action="store_true", help="Run synthetic PDF tests")
    parser.add_argument("--all", action="store_true", help="Run all tests")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    parser.add_argument("-k", "--filter", help="Filter tests by keyword")
    args = parser.parse_args()
    
    test_args = []
    if args.verbose:
        test_args.append("-v")
    if args.filter:
        test_args.extend(["-k", args.filter])
    
    if args.all or args.regression:
        print("\n=== REGRESSION TESTS ===")
        rc = run_pytest(test_args + ["parser_lab/testes/test_regression.py"])
        if rc != 0:
            return rc
    
    if args.all or args.synthetic:
        print("\n=== SYNTHETIC TESTS ===")
        rc = run_pytest(test_args + ["parser_lab/testes/test_synthetic.py"])
        if rc != 0:
            return rc
    
    if not (args.all or args.regression or args.synthetic):
        # Default: run all
        print("\n=== ALL TESTS ===")
        rc = run_pytest(test_args + ["parser_lab/testes/"])
        return rc
    
    print("\n✓ All tests passed!")
    return 0


if __name__ == "__main__":
    sys.exit(main())