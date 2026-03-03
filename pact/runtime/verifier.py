"""Verifier — runs guarantee tests and translates failures to Pact-level diagnostics.

This is what makes Pact different from "just running pytest." When a test fails,
you don't see a Python traceback — you see which guarantee was violated, what
the actual value was, and a suggestion for how to fix your .pact file.
"""
import subprocess
import sys
import re
import json
from pathlib import Path
from dataclasses import dataclass


@dataclass
class GuaranteeResult:
    tag: str
    passed: bool
    test_name: str
    failure_message: str = ""
    suggestion: str = ""


@dataclass
class VerificationReport:
    intent_name: str
    pact_file: str
    total: int = 0
    passed: int = 0
    failed: int = 0
    results: list[GuaranteeResult] = None

    def __post_init__(self):
        if self.results is None:
            self.results = []

    @property
    def all_passed(self) -> bool:
        return self.failed == 0


def verify_intent(output_dir: str, intent_name: str, pact_file: str = "") -> VerificationReport:
    """Run the guarantee test suite and return a Pact-level verification report."""
    test_file = Path(output_dir) / f"{intent_name}_test.py"
    if not test_file.exists():
        raise FileNotFoundError(f"Test suite not found: {test_file}")

    # Run pytest with verbose output — use just the filename since we set cwd
    test_filename = f"{intent_name}_test.py"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", test_filename, "-v", "--tb=short", "--no-header"],
        capture_output=True,
        text=True,
        cwd=str(Path(output_dir).resolve()),
    )

    report = VerificationReport(
        intent_name=intent_name,
        pact_file=pact_file,
    )

    # Parse pytest output
    for line in result.stdout.split('\n'):
        line = line.strip()
        if not line:
            continue

        # Match test results like: dedup_records_test.py::TestGuarantee_no_growth::test_no_growth_normal PASSED [ 10%]
        m = re.match(r'.*::(\w+)::(\w+)\s+(PASSED|FAILED)', line)
        if m:
            class_name = m.group(1)
            test_name = m.group(2)
            status = m.group(3)

            # Extract tag from class name (TestGuarantee_xyz → xyz)
            tag = class_name.replace("TestGuarantee_", "")

            gr = GuaranteeResult(
                tag=tag,
                passed=(status == "PASSED"),
                test_name=test_name,
            )

            if not gr.passed:
                # Extract failure details from stderr/stdout
                gr.failure_message = _extract_failure_message(result.stdout + result.stderr, test_name)
                gr.suggestion = _suggest_fix(tag, gr.failure_message)

            report.results.append(gr)

    report.total = len(report.results)
    report.passed = sum(1 for r in report.results if r.passed)
    report.failed = sum(1 for r in report.results if not r.passed)

    return report


def _extract_failure_message(output: str, test_name: str) -> str:
    """Extract the assertion failure message for a specific test."""
    lines = output.split('\n')
    in_failure = False
    message_lines = []

    for line in lines:
        if test_name in line and 'FAILED' in line:
            in_failure = True
            continue
        if in_failure:
            if line.strip().startswith('GUARANTEE FAILED:'):
                message_lines.append(line.strip())
            elif 'AssertionError' in line or 'assert' in line.lower():
                message_lines.append(line.strip())
            elif line.strip().startswith('E '):
                message_lines.append(line.strip()[2:])  # Remove 'E ' prefix
            elif line.strip() == '' and message_lines:
                break

    return '\n'.join(message_lines) if message_lines else "Test failed (see full output for details)"


def _suggest_fix(tag: str, failure_message: str) -> str:
    """Suggest a .pact file fix based on the failure."""
    suggestions = {
        "no_growth": "Check that your implementation doesn't duplicate records. "
                     "Add a constraint: 'require: output uses set-based deduplication'",
        "unique_keys": "The deduplication logic is producing duplicate keys. "
                       "Add feedback: 'Ensure dict-based dedup keyed on the id field'",
        "no_fabrication": "The implementation is creating records not in the input. "
                         "Add constraint: 'forbid: constructing new record dicts'",
        "kept_latest": "The wrong record is being kept for some ids. "
                       "Add to context knowledge: 'timestamps sort lexicographically for ISO 8601'",
        "stable_ordering": "Output order doesn't match first-seen input order. "
                          "Add to context knowledge: 'use an ordered dict or preserve insertion order'",
    }
    return suggestions.get(tag, "Review the guarantee expression and add more specific constraints to the .pact file.")


def format_report(report: VerificationReport) -> str:
    """Format a verification report as human-readable Pact-level output."""
    lines = []

    if report.all_passed:
        lines.append(f"\n  PACT VERIFIED: {report.intent_name}")
        lines.append(f"  All {report.total} guarantee checks passed.\n")
    else:
        lines.append(f"\n  PACT VERIFICATION FAILED: {report.intent_name}")
        lines.append(f"  {report.passed}/{report.total} guarantee checks passed.\n")

    # Group by tag
    tags_seen = set()
    for r in report.results:
        if r.tag in tags_seen:
            continue

        tag_results = [x for x in report.results if x.tag == r.tag]
        all_tag_passed = all(x.passed for x in tag_results)
        status_icon = "PASS" if all_tag_passed else "FAIL"

        lines.append(f"  [{status_icon}] Guarantee: {r.tag}")

        if not all_tag_passed:
            for tr in tag_results:
                if not tr.passed:
                    lines.append(f"         Test: {tr.test_name}")
                    if tr.failure_message:
                        for fl in tr.failure_message.split('\n'):
                            lines.append(f"         {fl}")
                    if tr.suggestion:
                        lines.append(f"         Fix: {tr.suggestion}")
            lines.append("")

        tags_seen.add(r.tag)

    if not report.all_passed:
        lines.append(f"  To fix: edit {report.pact_file} and run 'pact compile' again.")
        lines.append(f"  The human never touches generated code — fix the spec, not the implementation.\n")

    return '\n'.join(lines)
