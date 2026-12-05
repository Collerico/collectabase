import unittest
from pathlib import Path

import yaml


class ContainerWorkflowTagTests(unittest.TestCase):
    def test_beta_alias_tracks_prereleases_while_latest_stays_on_default_branch(self):
        repo_root = Path(__file__).resolve().parents[2]
        workflow_path = repo_root / ".github" / "workflows" / "publish-container.yml"
        workflow = yaml.load(workflow_path.read_text(), Loader=yaml.BaseLoader)

        push = workflow["on"]["push"]
        self.assertIn("main", push["branches"])
        self.assertIn("*.*.*-beta.*", push["tags"])

        publish_job = workflow["jobs"]["publish"]
        metadata = next(step for step in publish_job["steps"] if step.get("id") == "metadata")
        tag_rules = metadata["with"]["tags"]

        self.assertIn("type=raw,value=latest,enable={{is_default_branch}}", tag_rules)
        self.assertIn(
            "type=raw,value=beta,enable=${{ contains(github.ref_name, '-beta.') }}",
            tag_rules,
        )
        self.assertIn("type=semver,pattern={{version}}", tag_rules)
        self.assertIn(
            "type=semver,pattern={{major}}.{{minor}},enable=${{ !contains(github.ref_name, '-beta.') }}",
            tag_rules,
        )


if __name__ == "__main__":
    unittest.main()
