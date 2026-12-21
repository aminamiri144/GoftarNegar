"""Provider adapters.

A provider turns a 16 kHz mono 16-bit WAV (bytes) into text. Each adapter is
constructed from its entry in providers.json plus its API key (kept in Windows
Credential Manager, never in providers.json).
"""
