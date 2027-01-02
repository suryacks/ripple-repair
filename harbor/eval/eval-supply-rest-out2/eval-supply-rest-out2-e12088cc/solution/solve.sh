#!/bin/bash
set -e
repair submit_repair '[{"week": "Week 1", "order": "fresh", "supplier": "Pine"}, {"week": "Week 1", "order": "frozen", "supplier": "Hazel"}, {"week": "Week 2", "order": "fresh", "supplier": "Fir"}]'
