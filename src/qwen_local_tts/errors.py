"""Application error types."""


class QwenLocalTTSError(Exception):
    """Base application error."""


class ConfigError(QwenLocalTTSError):
    """Raised when configuration loading or saving fails."""


class ValidationError(QwenLocalTTSError):
    """Raised for user input validation failures."""


class DependencyError(QwenLocalTTSError):
    """Raised when an optional or required dependency is unavailable."""


class RuntimeSelectionError(QwenLocalTTSError):
    """Raised when a runtime backend cannot be selected."""


class ModelError(QwenLocalTTSError):
    """Raised when model resolution or downloading fails."""


class VoiceProfileError(QwenLocalTTSError):
    """Raised when voice profile actions fail."""


class ASRError(QwenLocalTTSError):
    """Raised for ASR-specific failures."""


class SynthesisError(QwenLocalTTSError):
    """Raised when speech generation fails."""
