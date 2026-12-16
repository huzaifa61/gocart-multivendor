"""Vercel serverless entry: every /api/* request is handled by the shared app."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _app import Handler as _H, seed


class handler(_H):
    pass


seed()