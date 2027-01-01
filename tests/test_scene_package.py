"""Isolated delivery-check regressions; all package and MOD data are synthetic.

[INPUT]: temporary package, synthetic resource bytes, readonly baseline MOD
[OUTPUT]: CLI JSON, dependency failures, baseline and path isolation assertions
[POS]: Python standard-library regression suite for tools/verify-scene-package.py
[PROTOCOL]: Changes require checking tests/AGENTS.md.
"""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "tools/verify-scene-package.py"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def table(records):
    return ("scene_propsfile version 1\n" + str(len(records)) + "\n"
            + "\n".join(records) + "\n").encode()


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.package = self.base / "package"
        self.module = self.base / "module"
        self.package.mkdir()
        self.module.mkdir()
        self.original = ["spr_a 0 0 a bo_a 1\n0.0 0", "spr_b 0 0 b bo_b 0"]
        self.baseline = table(self.original)
        self.props = table(self.original + ["spr_c 0 0 c bo_c 0"])
        (self.module / "scene_props.txt").write_bytes(self.baseline)
        self.manifest = {
            "schema_version": 1, "files": [],
            "dependencies": [
                {"source": "package", "target": "Resource/custom.brf"},
                {"source": "package", "target": "Textures/custom.dds"}],
            "scene": {"id": "scn_test", "sco": "SceneObj/scn_test.sco",
                      "record": {}, "terrain_code": "0x1234"},
            "props": {"target": "scene_props.txt",
                      "baselines": [{"sha256": sha(self.baseline), "count": 2}]},
            "module_ini": {}}
        self.add_file("payload/map.sco", "SceneObj/scn_test.sco", b"synthetic SCO")
        self.add_file("payload/props.txt", "scene_props.txt", self.props)
        self.add_file("payload/custom.brf", "Resource/custom.brf", b"synthetic BRF")
        self.add_file("payload/custom.dds", "Textures/custom.dds", b"synthetic DDS")
        record = b"scn_test test 256 none none 0 0 100 100 -3 0x1234\n0\n0\nouter_terrain_plain\n"
        self.manifest["scene"]["record"] = self.auxiliary("scene.txt", record)
        self.manifest["module_ini"] = self.auxiliary("module.ini.append", b"load_mod_resource = custom\n")

    def auxiliary(self, name, data):
        path = self.package / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"path": name, "sha256": sha(data)}

    def add_file(self, name, target, data):
        item = self.auxiliary(name, data)
        item["target"] = target
        self.manifest["files"].append(item)

    def replace_file(self, target, data):
        item = next(f for f in self.manifest["files"] if f["target"] == target)
        (self.package / item["path"]).write_bytes(data)
        item["sha256"] = sha(data)

    def invoke(self, status="PASS", module=True, raw=None):
        (self.package / "manifest.json").write_text(
            json.dumps(self.manifest) if raw is None else raw, encoding="utf-8")
        args = [sys.executable, str(SCRIPT), str(self.package), "--manifest", "manifest.json"]
        if module:
            args += ["--module", str(self.module)]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}[status],
                         result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        return report

    def test_valid_package_is_readonly(self):
        before = {p.relative_to(self.module): p.read_bytes() for p in self.module.rglob("*") if p.is_file()}
        report = self.invoke()
        self.assertEqual(report["scene_props_count"], 3)
        after = {p.relative_to(self.module): p.read_bytes() for p in self.module.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_no_baseline_is_incomplete(self):
        self.assertTrue(self.invoke("INCOMPLETE", module=False)["incomplete"])

    def test_already_installed_table_is_compatible(self):
        (self.module / "scene_props.txt").write_bytes(self.props)
        self.invoke()

    def test_crlf_baseline_preserves_records(self):
        data = self.baseline.replace(b"\n", b"\r\n")
        (self.module / "scene_props.txt").write_bytes(data)
        self.manifest["props"]["baselines"][0]["sha256"] = sha(data)
        self.invoke()

    def test_missing_declared_dds(self):
        self.manifest["files"] = [f for f in self.manifest["files"] if not f["target"].endswith(".dds")]
        self.assertIn("missing", self.invoke("FAIL")["error"])

    def test_file_hash_mismatch(self):
        (self.package / "payload/custom.dds").write_bytes(b"changed")
        self.assertIn("sha256 mismatch", self.invoke("FAIL")["error"])

    def test_original_prop_order_and_scripts_cannot_change(self):
        for records in [list(reversed(self.original)),
                        ["spr_a 0 0 a bo_a 1\n0.0 1", self.original[1]]]:
            with self.subTest(records=records):
                self.replace_file("scene_props.txt", table(records + ["spr_c 0 0 c bo_c 0"]))
                self.assertIn("record order or script", self.invoke("FAIL")["error"])

    def test_wrong_baseline_is_rejected(self):
        (self.module / "scene_props.txt").write_bytes(table(["spr_other 0 0 mesh bo 0"]))
        self.assertIn("incompatible", self.invoke("FAIL")["error"])

    def test_prop_count_is_checked(self):
        self.replace_file("scene_props.txt", self.props.replace(b"\n3\n", b"\n95\n", 1))
        self.assertIn("count differs", self.invoke("FAIL")["error"])

    def test_full_scene_record_required(self):
        self.manifest["scene"]["record"] = self.auxiliary("scene.txt", b"scn_test test 256 none none 0 0 100 100 -3 0x1234\n")
        self.assertIn("four", self.invoke("FAIL")["error"])

    def test_terrain_code_must_match(self):
        self.manifest["scene"]["terrain_code"] = "0x5678"
        self.assertIn("terrain code differs", self.invoke("FAIL")["error"])

    def test_invalid_scene_list_is_rejected(self):
        self.manifest["scene"]["record"] = self.auxiliary(
            "scene.txt", b"scn_test test 256 none none 0 0 100 100 -3 0x1234\n2 only_one\n0\nouter_terrain_plain\n")
        self.assertIn("list count", self.invoke("FAIL")["error"])

    def test_duplicates_are_case_insensitive(self):
        duplicate = dict(self.manifest["files"][0])
        duplicate["path"] = "another.sco"
        duplicate["target"] = "sceneobj/SCN_TEST.SCO"
        (self.package / "another.sco").write_bytes(b"synthetic SCO")
        self.manifest["files"].append(duplicate)
        self.assertIn("duplicate MOD target", self.invoke("FAIL")["error"])

    def test_duplicate_source_is_rejected(self):
        item = dict(self.manifest["files"][0])
        item["target"] = "SceneObj/scn_other.sco"
        self.manifest["files"].append(item)
        self.assertIn("duplicate package path", self.invoke("FAIL")["error"])

    def test_unsafe_paths_are_rejected(self):
        for unsafe in ["../outside.sco", "/tmp/outside.sco", "C:/outside.sco",
                       "SceneObj\\scn_test.sco", "SceneObj//scn_test.sco", "SceneObj/./x", "bad /x",
                       "Textures/CON.dds", "Textures/COM1.dds", "Textures/invalid*.dds"]:
            with self.subTest(path=unsafe):
                self.manifest["files"][0]["target"] = unsafe
                self.invoke("FAIL")

    def test_links_and_linked_ancestors_are_rejected(self):
        path = self.package / "payload/custom.dds"
        data = path.read_bytes()
        path.unlink()
        outside = self.base / "outside.dds"
        outside.write_bytes(data)
        path.symlink_to(outside)
        self.assertIn("symbolic", self.invoke("FAIL")["error"])
        path.unlink()
        path.write_bytes(data)
        (self.package / "alias").symlink_to(self.package / "payload", target_is_directory=True)
        self.manifest["files"][-1]["path"] = "alias/custom.dds"
        self.assertIn("symbolic", self.invoke("FAIL")["error"])

    def test_resource_loading_requires_dependency_and_file(self):
        self.manifest["dependencies"] = self.manifest["dependencies"][1:]
        self.assertIn("undeclared loaded", self.invoke("FAIL")["error"])

    def test_packaged_brf_requires_loading_directive(self):
        self.manifest["module_ini"] = self.auxiliary("module.ini.append", b"# none\n")
        self.assertIn("no append loading", self.invoke("FAIL")["error"])

    def test_external_dependency_needs_valid_module_file(self):
        dep = {"source": "module", "target": "Textures/native.dds", "sha256": sha(b"native")}
        self.manifest["dependencies"].append(dep)
        self.invoke("INCOMPLETE", module=False)
        self.invoke("FAIL")
        (self.module / "Textures").mkdir()
        (self.module / "Textures/native.dds").write_bytes(b"native")
        self.invoke()
        (self.module / "Textures/native.dds").write_bytes(b"other")
        self.invoke("FAIL")

    def test_unknown_schema_fields_and_duplicate_json_keys_are_rejected(self):
        for schema in [2, True, "1"]:
            self.manifest["schema_version"] = schema
            self.invoke("FAIL")
        self.manifest["schema_version"] = 1
        self.manifest["extra"] = True
        self.invoke("FAIL")
        del self.manifest["extra"]
        self.manifest["files"][0]["extra"] = True
        self.invoke("FAIL")
        del self.manifest["files"][0]["extra"]
        raw = json.dumps(self.manifest).replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1')
        self.assertIn("duplicate JSON key", self.invoke("FAIL", raw=raw)["error"])


if __name__ == "__main__":
    unittest.main()
