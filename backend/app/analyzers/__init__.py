"""Analyzer registry. Add new analyzers to get_analyzers()."""

from app.analyzers.base import Analyzer
from app.analyzers.entropy import EntropyAnalyzer
from app.analyzers.manifest import ManifestAnalyzer
from app.analyzers.resilience import ResilienceAnalyzer


def get_analyzers() -> list[Analyzer]:
    # Imported here: rules.loader imports analyzers.base, so a top-level import is circular
    from app.rules.loader import YamlRulesAnalyzer

    return [ManifestAnalyzer(), YamlRulesAnalyzer(), EntropyAnalyzer(), ResilienceAnalyzer()]
