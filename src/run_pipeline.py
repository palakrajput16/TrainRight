"""Run the full TrainRight pipeline: generate -> clean -> validate -> analyse -> report."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import data_generation, cleaning, analysis, reporting
from validation import assert_valid

if __name__ == "__main__":
    data_generation.main()
    cleaning.main()
    cleaned, _, _ = cleaning.clean_all()
    assert_valid(cleaned)
    analysis.main()
    print(reporting.build_report())
