"""Bounded, metadata-only in-process operational metrics collector.

Tracks aggregate latency, error counts, export latency, and GAPPA call metrics
without storing request bodies, query strings, or user/survey PII.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from threading import Lock


@dataclass
class _LatencyWindow:
    max_samples: int = 256
    samples: deque[float] = field(default_factory=lambda: deque(maxlen=256))
    total_count: int = 0
    error_count: int = 0

    def record(self, latency_ms: float, is_error: bool) -> None:
        self.total_count += 1
        if is_error:
            self.error_count += 1
        self.samples.append(latency_ms)

    def summary(self) -> dict[str, int | float]:
        if not self.samples:
            return {
                "count": self.total_count,
                "errors": self.error_count,
                "avg_latency_ms": 0.0,
                "max_latency_ms": 0.0,
            }
        return {
            "count": self.total_count,
            "errors": self.error_count,
            "avg_latency_ms": round(sum(self.samples) / len(self.samples), 2),
            "max_latency_ms": round(max(self.samples), 2),
        }


class OperationalMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._http = _LatencyWindow()
        self._gappa = _LatencyWindow()
        self._xlsx_export = _LatencyWindow()
        self._rag_retrieval = _LatencyWindow()

    def record_http(self, path: str, status_code: int, latency_ms: float) -> None:
        is_error = status_code >= 500
        with self._lock:
            self._http.record(latency_ms, is_error)
            if path.startswith("/api/v1/gappa/chat"):
                self._gappa.record(latency_ms, status_code >= 500 or status_code == 503)
            elif path.startswith("/api/v1/reports/export"):
                self._xlsx_export.record(latency_ms, is_error)

    def record_rag(self, latency_ms: float, is_error: bool = False) -> None:
        with self._lock:
            self._rag_retrieval.record(latency_ms, is_error)

    def snapshot(self) -> dict[str, dict[str, int | float]]:
        with self._lock:
            return {
                "http": self._http.summary(),
                "gappa": self._gappa.summary(),
                "xlsx_export": self._xlsx_export.summary(),
                "rag_retrieval": self._rag_retrieval.summary(),
            }


ops_metrics = OperationalMetrics()
