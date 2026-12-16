#!/usr/bin/env python3
"""Local launcher: python3 server.py -> http://localhost:8000"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "api"))
import _app

if __name__ == "__main__":
    _app.main()