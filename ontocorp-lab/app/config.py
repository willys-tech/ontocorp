import os
from pathlib import Path
BASE_DIR=Path(__file__).resolve().parent.parent
DATA_DIR=BASE_DIR/'data'
WORKSPACE=Path(os.getenv('LAB_WORKSPACE',BASE_DIR/'workspace'))
ONTO_DIR=WORKSPACE/'ontology';STAGING_DIR=WORKSPACE/'staging';DOC_DIR=WORKSPACE/'documents'
for p in (WORKSPACE,ONTO_DIR,STAGING_DIR,DOC_DIR):p.mkdir(parents=True,exist_ok=True)
ONTO_NS='https://example.org/ontocorp/schema#'
DATA_NS='https://example.org/ontocorp/'
