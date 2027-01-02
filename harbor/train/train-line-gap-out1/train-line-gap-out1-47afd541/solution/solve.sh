#!/bin/bash
set -e
repair submit_repair '[{"day": "Monday", "run": "long", "machine": "Quartz"}, {"day": "Tuesday", "run": "long", "machine": "Gamma"}, {"day": "Wednesday", "run": "long", "machine": "Quartz"}, {"day": "Thursday", "run": "long", "machine": "Gamma"}]'
