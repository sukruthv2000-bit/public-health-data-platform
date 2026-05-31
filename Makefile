.PHONY: install pipeline test dashboard

install:
	python -m pip install -r requirements.txt

pipeline:
	PYTHONPATH=src python -m health_pipeline.run_pipeline

test:
	PYTHONPATH=src pytest

dashboard:
	PYTHONPATH=src streamlit run dashboard/streamlit_app.py
