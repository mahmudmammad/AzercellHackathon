"""Load YAML regex rules and run them over decompiled files.

Adding a regex check only needs a new YAML entry in app/rules/*.yaml.
Optional keys beyond the basics:
  flags: [ignorecase]
  mask: true                      # evidence is a secret -> mask it
  confidence: high|medium|low
  require_in_file: '<regex>'      # only report if the file also matches this
  exclude_if_file_contains: '<regex>'
  max_matches: 30                 # cap per rule across the whole app
"""

import logging
import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ValidationError

from app.analyzers.base import ScanContext, finding_id, make_snippet, mask_secret
from app.models import Confidence, Finding, Severity

log = logging.getLogger(__name__)
RULES_DIR = Path(__file__).parent


class Rule(BaseModel):
    id: str
    title: str
    severity: Severity
    masvs: str
    mastg: str | None = None
    target: list[Literal["java", "xml", "assets", "native"]]
    pattern: str
    exclude_paths: list[str] = []
    description: str
    recommendation: str
    fix_kotlin: str | None = None
    flags: list[Literal["ignorecase", "multiline"]] = []
    mask: bool = False
    confidence: Confidence = "medium"
    require_in_file: str | None = None
    exclude_if_file_contains: str | None = None
    max_matches: int = 30

    def compiled(self) -> re.Pattern[str]:
        f = 0
        if "ignorecase" in self.flags:
            f |= re.IGNORECASE
        if "multiline" in self.flags:
            f |= re.MULTILINE
        return re.compile(self.pattern, f)


def load_rules(rules_dir: Path = RULES_DIR) -> list[Rule]:
    rules: list[Rule] = []
    for path in sorted(rules_dir.glob("*.yaml")):
        data = yaml.safe_load(path.read_text()) or []
        for raw in data:
            try:
                rule = Rule.model_validate(raw)
                rule.compiled()
                rules.append(rule)
            except (ValidationError, re.error) as e:
                log.error("Invalid rule in %s: %s", path.name, e)
    return rules


def match_rule_in_text(rule: Rule, text: str, rel_path: str) -> list[Finding]:
    """Run one rule against one file's text. Pure function -> easy to unit-test."""
    if rule.require_in_file and not re.search(rule.require_in_file, text):
        return []
    if rule.exclude_if_file_contains and re.search(rule.exclude_if_file_contains, text):
        return []
    lines = text.splitlines()
    out: list[Finding] = []
    for m in rule.compiled().finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        value = m.group(1) if m.groups() and m.group(1) else m.group(0)
        evidence = mask_secret(value) if rule.mask else value[:200]
        snippet = make_snippet(lines, line_no)
        if rule.mask and value in snippet:
            snippet = snippet.replace(value, mask_secret(value))
        out.append(
            Finding(
                id=finding_id(rule.id, rel_path, line_no),
                rule_id=rule.id,
                title=rule.title,
                severity=rule.severity,
                masvs=rule.masvs,
                mastg_ref=rule.mastg,
                file=rel_path,
                line=line_no,
                snippet=snippet,
                evidence=evidence,
                description=rule.description.strip(),
                recommendation=rule.recommendation.strip(),
                fix_kotlin=rule.fix_kotlin,
                confidence=rule.confidence,
            )
        )
    return out


class YamlRulesAnalyzer:
    name = "yaml_rules"

    def __init__(self, rules: list[Rule] | None = None) -> None:
        self.rules = rules if rules is not None else load_rules()
        self.checks = {r.id: r.masvs for r in self.rules}

    def run(self, ctx: ScanContext) -> list[Finding]:
        findings: list[Finding] = []
        texts: dict[str, str] = {}
        for rule in self.rules:
            count = 0
            for target in rule.target:
                for rel, abs_path in ctx.files(target):
                    if count >= rule.max_matches:
                        break
                    if any(ex in rel for ex in rule.exclude_paths):
                        continue
                    if rel not in texts:
                        texts[rel] = ctx.text(abs_path)
                    hits = match_rule_in_text(rule, texts[rel], rel)
                    hits = hits[: rule.max_matches - count]
                    count += len(hits)
                    findings.extend(hits)
        return findings
