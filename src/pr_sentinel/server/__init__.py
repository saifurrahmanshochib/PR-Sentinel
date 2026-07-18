"""GitHub App / webhook layer (M2 — stubs).

These modules are intentionally not implemented yet. They define the shape of
the M2 milestone (webhook receiver, signature verification, GitHub auth, comment
upsert) so the architecture is legible from the repo. They avoid importing the
optional ``server`` dependencies at module load so the M1 package stays
installable without them.
"""
