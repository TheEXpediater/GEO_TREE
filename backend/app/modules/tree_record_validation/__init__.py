"""Tree record validation and duplicate detection (paper section 3.4.10).

The reusable rules live in :mod:`app.modules.tree_record_validation.service`; the tree
registration module (3.4.2) calls them before it writes a record.
"""
