# V5.0 verification

Run python test_pipeline.py after installation. Five offline tests cover a 6-shot fixture and rejection of duplicates, missing BD coverage, wrong CTA keyword and path traversal. This fixture is for integration testing only.

The Windows production run used Python 3.13, OpenCV 4.13, NumPy 2.4.4, SciPy 1.17.1, Pillow 12.1 and local FFmpeg. 55 shots, 61.5 s narration plus 8 s card. Video decode, 30 fps, 1080 × 1920, audio length and black interval checks passed. The requirements target Python 3.12 for portability. Clean 3.12 install, Docker, macOS and Linux have not been run. MCP and REST paid synthesis are not exercised by the test suite. Actual school claims, voice likeness and visual relevance still need editorial review.

The full sample is examples/zstu/job.json. references/plan.json and references/example.json are editing references only and include placeholders. Do not render them directly.
