#!/usr/bin/env python3
"""Regression checks for the select-bundle step of pipelines/integration-test/model-validation-operator-e2e.yaml.

The step script is read from the pipeline file and run with bash against made-up snapshots.
Run from the repository root (needs python3 with PyYAML, bash and jq):

    python3 pipelines/integration-test/tests/model-validation-operator-e2e-select-bundle.py
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import yaml

PIPELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model-validation-operator-e2e.yaml")
RESULTS = ["container-image", "git-url", "git-revision"]
URL = "https://github.com/securesign/model-validation-operator"
REV, OTHER_REV = "a" * 40, "b" * 40
BUNDLE = "model-validation-operator-bundle"


def component(name, revision=REV, image=None, url=URL):
    digest = hashlib.sha256(name.encode()).hexdigest()
    return {"name": name, "containerImage": image or "quay.io/securesign/%s@sha256:%s" % (name, digest),
            "source": {"git": {"url": url, "revision": revision}}}


MAIN = [component("model-validation-operator-agent"), component("model-validation-operator"), component(BUNDLE)]
TECH_PREVIEW = [component("model-validation-operator-tech-preview"), component(BUNDLE + "-tech-preview")]
VERSIONS = MAIN + [component(BUNDLE + "-v1-0", OTHER_REV), component(BUNDLE + "-tech-preview", OTHER_REV)]

# name, snapshot components (or a raw SNAPSHOT string), BUNDLE_COMPONENT, component label of the run,
# component that must be selected (None: the step must fail), text the output must contain
CASES = [
    ("group run with manager label", MAIN, BUNDLE, "model-validation-operator", BUNDLE, None),
    ("group run with agent label", MAIN, BUNDLE, "model-validation-operator-agent", BUNDLE, None),
    ("group run without label", MAIN, BUNDLE, "", BUNDLE, None),
    ("tech-preview stream", TECH_PREVIEW, BUNDLE + "-tech-preview", "", BUNDLE + "-tech-preview", None),
    ("main bundle name in a tech-preview snapshot", TECH_PREVIEW, BUNDLE, "", None, "expected exactly one component"),
    ("several bundle versions, main name", VERSIONS, BUNDLE, "", BUNDLE, None),
    ("several bundle versions, v1-0 name", VERSIONS, BUNDLE + "-v1-0", "", BUNDLE + "-v1-0", None),
    ("missing bundle", MAIN[:2], BUNDLE, "", None, "expected exactly one component"),
    ("duplicate bundle", MAIN + [component(BUNDLE, OTHER_REV)], BUNDLE, "", None, "expected exactly one component"),
    ("bundle image by tag", MAIN[:2] + [component(BUNDLE, image="quay.io/securesign/%s:on-pr-1" % BUNDLE)],
     BUNDLE, "", None, "not pinned by digest"),
    ("digest without image name", [component(BUNDLE, image="@sha256:" + "a" * 64)],
     BUNDLE, "", None, "not pinned by digest"),
    ("multiple image references", [component(BUNDLE, image=MAIN[2]["containerImage"] + " " + MAIN[2]["containerImage"])],
     BUNDLE, "", None, "not pinned by digest"),
    ("branch instead of commit", MAIN[:2] + [component(BUNDLE, revision="main")], BUNDLE, "", None, "full commit SHA"),
    ("short commit", MAIN[:2] + [component(BUNDLE, revision=REV[:12])], BUNDLE, "", None, "full commit SHA"),
    ("missing git url", MAIN[:2] + [component(BUNDLE, url="")], BUNDLE, "", None, "full commit SHA"),
    ("manager built from another commit", [MAIN[0], component("model-validation-operator", OTHER_REV), MAIN[2]],
     BUNDLE, "", BUNDLE, "WARNING: built from a different revision than the bundle: model-validation-operator"),
    ("not a snapshot", "not json", BUNDLE, "", None, "not a JSON object"),
]


def snapshot(components):
    if isinstance(components, str):
        return components
    return json.dumps({"application": "model-validation-operator", "components": components})


def expected_results(components, selected):
    if selected is None:
        return {}
    c = next(c for c in components if c["name"] == selected)
    return {"container-image": c["containerImage"], "git-url": c["source"]["git"]["url"],
            "git-revision": c["source"]["git"]["revision"]}


def select_bundle_task():
    with open(PIPELINE) as f:
        pipeline = yaml.safe_load(f)
    return next(t for t in pipeline["spec"]["pipelineSpec"]["tasks"] if t["name"] == "select-bundle")["taskSpec"]


def run(script, env):
    with tempfile.TemporaryDirectory() as tmp:
        for r in RESULTS:
            script = script.replace("$(results.%s.path)" % r, os.path.join(tmp, r))
        proc = subprocess.run(["bash", "-c", script], env={**os.environ, **env}, capture_output=True, text=True)
        results = {}
        for r in RESULTS:
            if os.path.exists(os.path.join(tmp, r)):
                with open(os.path.join(tmp, r)) as f:
                    results[r] = f.read()
    return proc.returncode == 0, results, proc.stdout + proc.stderr


def check(case, ok, results, output):
    _, components, _, _, selected, text = case
    problems = []
    if ok != (selected is not None):
        problems.append("step %s" % ("succeeded" if ok else "failed"))
    if results != expected_results(components, selected):
        problems.append("results %s" % results)
    if text and text not in output:
        problems.append("output lacks %r" % text)
    return problems


def main(runner=None):
    script = select_bundle_task()["steps"][0]["script"]
    runner = runner or (lambda case: run(script, {"SNAPSHOT": snapshot(case[1]), "BUNDLE_COMPONENT": case[2],
                                                  "COMPONENT_LABEL": case[3]}))
    failed = 0
    for case in CASES:
        ok, results, output = runner(case)
        problems = check(case, ok, results, output)
        print("%-4s %s%s" % ("FAIL" if problems else "ok", case[0], (": " + "; ".join(problems)) if problems else ""))
        if problems:
            failed += 1
            print(output)
    print("%d of %d cases passed" % (len(CASES) - failed, len(CASES)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
