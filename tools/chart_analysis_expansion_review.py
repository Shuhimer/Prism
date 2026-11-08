"""Run reproducible real-API/Chromium checks for chart/analysis extensions.

Build the frontend first. Optional --baseline-dist captures the previous UI;
without it the review checks the current build only. Fixtures and logs are
disposable and no production database or running service is used.
"""
from chart_analysis_review.runner import main

if __name__ == '__main__':
    main()
