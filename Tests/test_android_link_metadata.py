import json
from pathlib import Path
import subprocess
import tempfile
import unittest


class AndroidLinkMetadataTests(unittest.TestCase):
    def test_linker_options_are_not_runtime_library_paths(self):
        project = Path(__file__).resolve().parents[1] / "Build/libHttpClient.Android"
        with tempfile.TemporaryDirectory(prefix="lhc link metadata ") as temporary:
            for shared in (False, True):
                for configuration in ("Debug", "Release"):
                    with self.subTest(shared=shared, configuration=configuration):
                        build = Path(temporary) / f"{shared}-{configuration}"
                        query = build / ".cmake/api/v1/query/codemodel-v2"
                        query.parent.mkdir(parents=True)
                        query.touch()
                        result = subprocess.run(
                            [
                                "cmake", "-S", str(project), "-B", str(build),
                                "-G", "Ninja",
                                f"-DCMAKE_BUILD_TYPE={configuration}",
                                f"-DBUILD_SHARED_LIBS={'ON' if shared else 'OFF'}",
                                "-DHC_SKIP_VCPKG_RESTORE=ON",
                                "-DHC_NOZLIB=ON",
                            ],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True,
                        )
                        self.assertEqual(result.returncode, 0, result.stdout)
                        targets = list(
                            (build / ".cmake/api/v1/reply").glob(
                                "target-libHttpClient.Android-*.json"
                            )
                        )
                        self.assertEqual(len(targets), 1)
                        target = json.loads(targets[0].read_text(encoding="utf-8"))
                        if not shared:
                            self.assertEqual(target["type"], "STATIC_LIBRARY")
                            self.assertNotIn("link", target)
                            continue

                        fragments = target["link"]["commandFragments"]
                        version_script = [
                            fragment for fragment in fragments
                            if "--version-script" in fragment["fragment"]
                        ]
                        self.assertEqual(len(version_script), 1)
                        self.assertEqual(version_script[0]["role"], "flags")
                        self.assertIn(
                            "libHttpClient.Android.map.txt",
                            version_script[0]["fragment"],
                        )
                        self.assertTrue(any(
                            fragment["role"] == "flags"
                            and "--no-undefined-version" in fragment["fragment"]
                            for fragment in fragments
                        ))
                        self.assertFalse(any(
                            fragment["role"] == "libraries"
                            and "-Wl," in fragment["fragment"]
                            for fragment in fragments
                        ))


if __name__ == "__main__":
    unittest.main()
