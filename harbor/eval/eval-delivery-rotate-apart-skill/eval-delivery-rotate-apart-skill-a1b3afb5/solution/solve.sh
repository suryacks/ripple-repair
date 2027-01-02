#!/bin/bash
set -e
repair submit_repair '[{"day": "Tuesday", "route": "city", "driver": "Chen"}, {"day": "Tuesday", "route": "coast", "driver": "Enzo"}, {"day": "Tuesday", "route": "mountain", "driver": "Hilda"}, {"day": "Wednesday", "route": "mountain", "driver": "Remy"}]'
