"""Run portable checks, and require the real Linux tools in integration mode."""
import argparse
import contextlib
from datetime import datetime, timezone
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class ReportResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.rows.append((test.id(), "passed", ""))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.rows.append((test.id(), "failure", self._exc_info_to_string(err, test)))

    def addError(self, test, err):
        super().addError(test, err)
        self.rows.append((test.id(), "error", self._exc_info_to_string(err, test)))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.rows.append((test.id(), "skipped", reason))

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            status = "failure" if issubclass(err[0], test.failureException) else "error"
            self.rows.append((subtest.id(), status, self._exc_info_to_string(err, test)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--integration", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "portable")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.environ["THESIS_CHECK_OUTPUT"] = str(output)
    os.environ["THESIS_INTEGRATION"] = "1" if args.integration else "0"
    missing = [t for t in ("gcc", "clang", "valgrind") if not shutil.which(t)]
    evidence = {"recorded_at": datetime.now(timezone.utc).isoformat(),
                "platform": platform.platform(), "python": sys.version,
                "tools": {t: shutil.which(t) for t in ("gcc", "clang", "valgrind")}}
    if args.integration and sys.platform == "linux" and not missing:
        evidence["tool_versions"] = {
            t: subprocess.run([t, "--version"], capture_output=True, text=True,
                              timeout=10, check=True).stdout.splitlines()[0]
            for t in ("gcc", "clang", "valgrind")}
    (output / "environment.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    if args.integration and (sys.platform != "linux" or missing):
        message = f"Integration requires Linux and GCC/Clang/Valgrind. Missing: {missing}"
        (output / "preflight-error.txt").write_text(message, encoding="utf-8")
        (output / "summary.json").write_text(json.dumps({"mode": "integration", "status": "blocked", "reason": message}, indent=2), encoding="utf-8")
        print(message, file=sys.stderr)
        return 2
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    with (output / "tests.log").open("w", encoding="utf-8") as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            result = unittest.TextTestRunner(stream=log, verbosity=2, resultclass=ReportResult).run(suite)
    complete = result.wasSuccessful() and not (args.integration and result.skipped)
    summary = {"mode": "integration" if args.integration else "portable", "tests": result.testsRun,
               "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped),
               "status": "passed" if complete else "failed"}
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    xml = ET.Element("testsuite", name="thesis-toolchain", tests=str(result.testsRun),
                     failures=str(len(result.failures)), errors=str(len(result.errors)), skipped=str(len(result.skipped)))
    for name, status, detail in result.rows:
        case = ET.SubElement(xml, "testcase", name=name)
        if status != "passed":
            ET.SubElement(case, status).text = detail
    ET.ElementTree(xml).write(output / "junit.xml", encoding="utf-8", xml_declaration=True)
    print(json.dumps(summary))
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
