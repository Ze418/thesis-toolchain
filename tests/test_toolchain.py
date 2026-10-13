"""Checks of recovered artifact interfaces; Linux tests are never simulated."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "original"
OUTPUT = Path(os.environ.get("THESIS_CHECK_OUTPUT", str(ROOT / "results")))


def load_original(name):
    spec = importlib.util.spec_from_file_location(name, ORIGINAL / "utils" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DYNAMIC = load_original("dynamic_run")
COMPILATION = load_original("compilation")
CASE = ORIGINAL / "testsuites-demo/Arrays/array_init_var_plus_ind3/FUZ_SqDnh4pr1L42IQ33Ynrq_11.xml"


class PortableChecks(unittest.TestCase):
    def test_archive_checksum(self):
        archive = ROOT / "archives/toolchain-v1.1.zip"
        if archive.exists():
            self.assertEqual(hashlib.md5(archive.read_bytes()).hexdigest(), "45beb755047b4ef8e299b9c3192bfb13")
        manifest = json.loads((ROOT / "source-manifest.json").read_text(encoding="utf-8"))
        self.assertGreater(len(manifest), 100)
        for relative, expected in manifest.items():
            self.assertEqual(hashlib.sha256((ORIGINAL / relative).read_bytes()).hexdigest(), expected, relative)

    def test_recovered_xml_parser(self):
        self.assertEqual(DYNAMIC.extract_inputs(str(CASE)), ["16843009"])

    def test_valgrind_log_block_parser(self):
        stderr = "==42== Conditional jump or move depends on uninitialised value(s)\n==42==    at 0x123: main (sample.c:3)\n\n==42== ERROR SUMMARY: 1 errors\n"
        blocks = DYNAMIC.extract_blocks(stderr)
        self.assertEqual(len(blocks), 1)
        self.assertIn("sample.c:3", "\n".join(blocks[0]))

    def test_integration_cannot_pass_without_linux_tools(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
            env = dict(os.environ, PATH="")
            result = subprocess.run([sys.executable, str(ROOT / "scripts/run_checks.py"), "--integration", "--output", tmp], env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertTrue((Path(tmp) / "preflight-error.txt").is_file())


@unittest.skipUnless(os.environ.get("THESIS_INTEGRATION") == "1", "requires explicit Linux integration mode")
class LinuxIntegration(unittest.TestCase):
    def setUp(self):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=OUTPUT)
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def run_tool(self, args, expected=0, label="command", env=None):
        result = subprocess.run([str(a) for a in args], cwd=self.work, capture_output=True, text=True, timeout=30, env=env)
        OUTPUT.mkdir(parents=True, exist_ok=True)
        with (OUTPUT / "commands.log").open("a", encoding="utf-8") as log:
            log.write(f"\n[{self.id()} {label}] {args}\nexit={result.returncode}\n{result.stdout}\n{result.stderr}\n")
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def build(self, compiler, name, text, libraries=(), optimization="-O0"):
        source = self.work / f"{name}.c"
        source.write_text(text, encoding="utf-8")
        binary = self.work / f"{name}-{compiler}"
        self.run_tool([compiler, "-g", optimization, "-Wall", "-I", ORIGINAL / "toolchain", source, *libraries, "-o", binary], label="compile")
        return binary

    def test_original_compilation_and_demo_replay(self):
        source = ORIGINAL / "sv-bencmarks-demo/c/array-cav19/array_init_var_plus_ind3.c"
        (self.work / "input.txt").write_text("\n".join(DYNAMIC.extract_inputs(str(CASE))) + "\n", encoding="utf-8")
        for compiler in ("gcc", "clang"):
            with self.subTest(compiler=compiler):
                warnings = COMPILATION.compile_and_check(str(source.parent), compiler, str(self.work), str(source), str(ORIGINAL / "toolchain/verifier.c"))
                (OUTPUT / f"demo-{compiler}-warnings.log").write_text(warnings, encoding="utf-8")
                binary = self.work / (source.name + (".gcc" if compiler == "gcc" else ".clang"))
                self.assertTrue(binary.is_file(), warnings)
                self.run_tool(["valgrind", "--error-exitcode=99", "--track-origins=yes", binary])

    def test_original_verifier_input_and_failure(self):
        fixture = '#include <stdio.h>\nextern int __VERIFIER_nondet_int(void);\nint main(void) { printf("%d\\n", __VERIFIER_nondet_int()+1); return 0; }\n'
        for compiler in ("gcc", "clang"):
            with self.subTest(compiler=compiler):
                binary = self.build(compiler, "verifier_fixture", fixture, [ORIGINAL / "toolchain/verifier.c"])
                (self.work / "input.txt").write_text("41\n", encoding="utf-8")
                self.assertEqual(self.run_tool([binary]).stdout.strip(), "42")
                (self.work / "input.txt").write_text("", encoding="utf-8")
                self.assertIn("Not enough input values", self.run_tool([binary], expected=1).stderr)

    def test_original_randomizer_repeated_seed(self):
        fixture = '#include "randomizer.h"\n#include <stdio.h>\nint main(void) { for(int i=0;i<8;i++) printf("%d\\n", __Randomizer_nondet_int_range2(0,100000)); return 0; }\n'
        for compiler in ("gcc", "clang"):
            with self.subTest(compiler=compiler):
                binary = self.build(compiler, "randomizer_fixture", fixture, [ORIGINAL / "toolchain/randomizer.c"])
                env = dict(os.environ, NONDET_SEED="42")
                outputs = [self.run_tool([binary], env=env).stdout for _ in range(5)]
                self.assertEqual(len(set(outputs)), 1)
                self.assertTrue(all(0 <= int(x) <= 100000 for x in outputs[0].splitlines()))
                self.assertNotEqual(outputs[0], self.run_tool([binary], env=dict(env, NONDET_SEED="43")).stdout)

    def test_memcheck_detects_uninitialized_then_clean(self):
        # This controlled fixture tests the detector, not thesis benchmark repair.
        bad = '#include <stdlib.h>\n#include <stdio.h>\nint main(void) { int *p=malloc(sizeof(int)); if(!p) return 2; printf("%d\\n", *p); free(p); return 0; }\n'
        clean = bad.replace('printf("%d\\n", *p);', '*p=42; printf("%d\\n", *p);')
        for compiler in ("gcc", "clang"):
            with self.subTest(compiler=compiler):
                buggy = self.build(compiler, "uninitialized", bad)
                fixed = self.build(compiler, "initialized", clean)
                result = self.run_tool(["valgrind", "--track-origins=yes", "--error-exitcode=99", buggy], expected=99)
                self.assertTrue(DYNAMIC.extract_blocks(result.stderr))
                self.run_tool(["valgrind", "--track-origins=yes", "--error-exitcode=99", fixed])


if __name__ == "__main__":
    unittest.main()
