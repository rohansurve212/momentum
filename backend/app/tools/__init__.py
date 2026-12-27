"""Typed functions for database access. The only package that imports app.db.

Transactions: only the outermost tool function a route (or route dependency) calls
commits. Helpers flush but never commit, so a failed call saves nothing.
"""
