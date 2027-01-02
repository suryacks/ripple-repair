#!/bin/bash
set -e
repair submit_repair '[{"day": "Tuesday", "run": "short", "machine": "Jet"}, {"day": "Tuesday", "run": "long", "machine": "Lynx"}, {"day": "Wednesday", "run": "short", "machine": "Nova"}, {"day": "Wednesday", "run": "long", "machine": "Jet"}]'
