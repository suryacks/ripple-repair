#!/bin/bash
set -u
mkdir -p /logs/verifier
cd /tests && python3 grade_answer.py
