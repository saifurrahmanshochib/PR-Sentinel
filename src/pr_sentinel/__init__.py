"""PR Sentinel — automated pull-request risk reviewer.

The M1 analysis engine (diff parsing, analyzers, scoring, reporting) is fully
usable standalone through the ``pr-sentinel`` CLI. The GitHub App / webhook
layer lives under :mod:`pr_sentinel.server` and is introduced in M2.
"""

__version__ = "0.1.0"
