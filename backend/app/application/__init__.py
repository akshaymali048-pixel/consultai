"""
CONSULTAI Application Layer
===========================
Purpose: Use-case orchestration (business workflows).
Why it exists: HTTP handlers delegate to use cases; keeps routes thin.
Dependencies: domain, infrastructure repositories.
Future extension: Command/query handlers; transactional boundaries.
"""
