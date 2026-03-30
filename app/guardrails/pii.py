# app/guardrails/pii.py
"""Presidio-based PII detection and anonymization for LGPD/GDPR compliance."""
from __future__ import annotations

from app.guardrails.base import GuardrailResult


class PIIGuardrail:
    """Detects and anonymizes PII entities using Microsoft Presidio."""

    name = "pii_presidio"

    PII_ENTITIES = [
        "PERSON",
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
        "LOCATION",
        "DATE_TIME",
        "NRP",          # DNI/CPF-like national IDs
        "CRYPTO",
        "MEDICAL_LICENSE",
        "URL",
    ]

    def __init__(self, language: str = "pt") -> None:
        self.language = language
        self._analyzer = None
        self._anonymizer = None

    def _get_engines(self):
        """Lazy-load Presidio engines (heavy import)."""
        if self._analyzer is None:
            from presidio_analyzer import AnalyzerEngine
            from presidio_anonymizer import AnonymizerEngine
            self._analyzer = AnalyzerEngine()
            self._anonymizer = AnonymizerEngine()
        return self._analyzer, self._anonymizer

    async def check(self, text: str, context: dict) -> GuardrailResult:
        try:
            analyzer, anonymizer = self._get_engines()
            results = analyzer.analyze(
                text=text,
                entities=self.PII_ENTITIES,
                language=self.language,
            )
        except Exception:
            # If Presidio fails, pass — don't block legitimate traffic
            return GuardrailResult(passed=True, action="allow", step_name=self.name)

        if not results:
            return GuardrailResult(passed=True, action="allow", step_name=self.name)

        anonymized = anonymizer.anonymize(text=text, analyzer_results=results)
        return GuardrailResult(
            passed=False,
            action="anonymize",
            step_name=self.name,
            reason=f"{len(results)} PII entity(ies) detected",
            modified_text=anonymized.text,
            metadata={"entities": [r.entity_type for r in results]},
        )
