#!/bin/bash
set -e
repair submit_repair '[{"week": "Week 1", "order": "fresh", "supplier": "Koa"}, {"week": "Week 1", "order": "frozen", "supplier": "Teak"}, {"week": "Week 3", "order": "fresh", "supplier": "Willow"}, {"week": "Week 3", "order": "frozen", "supplier": "Larch"}]'
