#!/bin/bash
set -e
repair submit_repair '[{"day": "Tuesday", "shift": "day", "person": "Mina"}, {"day": "Wednesday", "shift": "night", "person": "Pia"}, {"day": "Thursday", "shift": "day", "person": "Mina"}]'
